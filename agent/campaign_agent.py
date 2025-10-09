import asyncio
from typing import Dict, List, Any, Optional
from datetime import datetime
import json
from client.mcp_client import MCPClient
from agent.individual_groups_manager import IndividualGroupsManager
from utils.logger import setup_logger

logger = setup_logger("campaign_agent")

class CampaignAgent:
    """Agente coordinador principal del sistema"""

    def __init__(self, mcp_client: MCPClient):
        self.mcp = mcp_client
        self.is_running = False

    async def initialize(self):
        """Inicializar el agente y realizar sincronización inicial"""
        logger.info("Inicializando Campaign Agent...")

        try:
            # Sincronización inicial completa
            await self.initial_sync()

            logger.info("Campaign Agent inicializado correctamente")

        except Exception as e:
            logger.error(f"Error inicializando Campaign Agent: {str(e)}")
            raise
    
    # ------------------
    # Sincronización inicial
    # ------------------    
    async def initial_sync(self):
        """Sincronización inicial: cargar todos los suscriptores activos de Mailrelay"""
        logger.info("Iniciando sincronización inicial de suscriptores...")

        start_time = datetime.now()

        try:
            # 1. Obtener todos los grupos de Mailrelay
            groups_response = await self.mcp.mailrelay_get_groups(per_page=1000)

            if not groups_response.get('success'):
                raise Exception(f"Error obteniendo grupos: {groups_response.get('error')}")

            groups_data = groups_response.get('data', [])
            if isinstance(groups_data, dict):
                groups_data = groups_data.get('data', [])

            logger.info(f"Encontrados {len(groups_data)} grupos en Mailrelay")

            total_synced = 0
            total_added_to_strategies = 0

            # 2. Para cada grupo, sincronizar suscriptores
            for group in groups_data:
                group_id = group['id']
                group_name = group['name']

                logger.info(f"🔄 Procesando grupo: {group_name} (ID: {group_id})")

                # Verificar si el grupo existe en BD interna
                grupo_bd = await self._get_or_create_grupo_mailrelay(group)

                if not grupo_bd:
                    logger.warning(f"Grupo {group_name} no tiene producto asignado, omitiendo")
                    continue

                # Obtener suscriptores del grupo (solo activos)
                page = 1
                while True:
                    subs_response = await self.mcp.mailrelay_get_subscribers(
                        page=page,
                        per_page=100,
                        q_by_status='active',
                        q_groups_id_eq_any=[group_id]
                    )

                    if not subs_response.get('success'):
                        break

                    subscribers = subs_response.get('data', [])
                    if not subscribers:
                        break

                    # Sincronizar cada suscriptor
                    for sub in subscribers:
                        synced = await self._sync_subscriber(sub, grupo_bd['id'])
                        if synced:
                            total_synced += 1

                    # Verificar si hay más páginas
                    pagination = subs_response.get('pagination', {})
                    if page >= pagination.get('total_pages', 1):
                        break

                    page += 1

                # Asignar suscriptores del grupo a estrategias
                assigned = await self._assign_group_to_strategies(grupo_bd['id'])
                total_added_to_strategies += assigned

            duration = (datetime.now() - start_time).total_seconds()

            # Log de sincronización
            await self._log_action(
                accion="sincronizacion_inicial",
                nivel="info",
                tipo="sync",
                detalles=f"Sincronizados {total_synced} suscriptores, {total_added_to_strategies} añadidos a estrategias",
                exitoso=True,
                duracion_ms=int(duration * 1000)
            )

            logger.info(f"Sincronización inicial completada en {duration:.2f}s")
            logger.info(f"   - Suscriptores sincronizados: {total_synced}")
            logger.info(f"   - Añadidos a estrategias: {total_added_to_strategies}")

        except Exception as e:
            logger.error(f"Error en sincronización inicial: {str(e)}")
            await self._log_action(
                accion="sincronizacion_inicial",
                nivel="error",
                tipo="sync",
                detalles=str(e),
                exitoso=False,
                error_mensaje=str(e)
            )
            raise

    # ------------------
    # Obtener o crear grupo en BD interna
    # ------------------
    async def _get_or_create_grupo_mailrelay(self, group_data: Dict) -> Optional[Dict]:
        """Obtener o crear grupo en BD interna"""
        try:
            # Verificar si existe
            query = f"""
                SELECT * FROM grupos_mailrelay
                WHERE mailrelay_group_id = {group_data['id']}
            """
            result = await self.mcp.execute_sql(query)

            if result:
                return result[0] if isinstance(result, list) else result

            # Si no existe, necesitamos crear pero requiere producto_id
            # Por ahora, retornar None si no existe
            # En producción, aquí se crearía automáticamente o se buscaría el producto
            logger.warning(f"Grupo {group_data['name']} no existe en BD interna")
            return None

        except Exception as e:
            logger.error(f"Error obteniendo grupo: {str(e)}")
            return None

    # ------------------
    # Sincronizar un suscriptor
    # ------------------
    async def _sync_subscriber(self, subscriber_data: Dict, grupo_id: int) -> bool:
        """Sincronizar un suscriptor en la BD interna"""
        try:
            email = subscriber_data['email']
            mailrelay_id = subscriber_data['id']
            
            # Manejar nombre que puede ser None
            nombre_raw = subscriber_data.get('name') or ''
            nombre = nombre_raw.replace("'", "''")
            
            # Manejar whatsapp que puede ser None
            whatsapp = subscriber_data.get('whatsapp_phone') or ''
            
            # Mapear estado de Mailrelay (inglés) a BD (español)
            status_map = {
                'active': 'activo',
                'inactive': 'inactivo',
                'unconfirmed': 'no_confirmado',
                'unsubscribed': 'desuscrito'
            }
            mailrelay_status = subscriber_data.get('status', 'active')
            status = status_map.get(mailrelay_status, 'inactivo')

            # Verificar si ya existe (por mailrelay_id es más confiable)
            check_query = f"""
                SELECT id FROM subscribers WHERE mailrelay_subscriber_id = {mailrelay_id}
            """
            existing = await self.mcp.execute_sql(check_query)

            subscriber_id = None

            if existing:
                # Ya existe, actualizar
                subscriber_id = existing[0]['id'] if isinstance(existing, list) else existing['id']
                logger.info(f"Suscriptor existente encontrado: {email} (ID: {subscriber_id})")

                update_query = f"""
                    UPDATE subscribers
                    SET email = '{email}',
                        nombre = '{nombre}',
                        whatsapp_phone = '{whatsapp}',
                        estado_mailrelay = '{status}',
                        updated_at = NOW()
                    WHERE id = {subscriber_id}
                """
                await self.mcp.execute_sql(update_query)
            else:
                # Crear nuevo
                insert_query = f"""
                    INSERT INTO subscribers
                    (mailrelay_subscriber_id, email, nombre, whatsapp_phone, estado_mailrelay, fecha_suscripcion)
                    VALUES (
                        {mailrelay_id},
                        '{email}',
                        '{nombre}',
                        '{whatsapp}',
                        '{status}',
                        NOW()
                    )
                """
                insert_result = await self.mcp.execute_sql(insert_query)
                logger.info(f"INSERT ejecutado para {email}, resultado: {insert_result}")

                # Obtener ID del nuevo suscriptor usando mailrelay_id
                new_sub = await self.mcp.execute_sql(f"SELECT id FROM subscribers WHERE mailrelay_subscriber_id = {mailrelay_id}")
                logger.info(f"Resultado SELECT id para suscriptor {email}: {new_sub}")
                
                if new_sub and len(new_sub) > 0:
                    subscriber_id = new_sub[0]['id'] if isinstance(new_sub, list) else new_sub['id']
                    logger.info(f"Suscriptor creado: {email} (ID: {subscriber_id})")
                else:
                    logger.error(f"No se pudo obtener el ID del suscriptor recién insertado: {email}")
                    return False
                
            # Agregar relación con el grupo (si no existe)
            if subscriber_id:
                relation_check = f"""
                    SELECT * FROM subscriber_grupos
                    WHERE subscriber_id = {subscriber_id} AND grupo_id = {grupo_id}
                """
                if not await self.mcp.execute_sql(relation_check):
                    relation_insert = f"""
                        INSERT INTO subscriber_grupos (subscriber_id, grupo_id)
                        VALUES ({subscriber_id}, {grupo_id})
                    """
                    await self.mcp.execute_sql(relation_insert)
                    logger.info(f"Relación grupo creada: subscriber_id={subscriber_id}, grupo_id={grupo_id}")

                return True
            else:
                logger.error(f"No se pudo crear relación de grupo para {email} (subscriber_id es None)")
                return False

        except Exception as e:
            logger.error(f"Error sincronizando suscriptor {subscriber_data.get('email')}: {str(e)}")
            import traceback
            logger.error(f"Traceback: {traceback.format_exc()}")
            return False

    # ------------------
    # Asignar suscriptores de un grupo a sus estrategias activas
    # ------------------
    async def _assign_group_to_strategies(self, grupo_id: int) -> int:
        """Asignar suscriptores de un grupo a sus estrategias activas"""
        try:
            # Obtener estrategias activas para este grupo
            query = f"""
                SELECT ge.estrategia_id, e.nombre
                FROM grupo_estrategias ge
                JOIN estrategias e ON ge.estrategia_id = e.id
                WHERE ge.grupo_id = {grupo_id}
                  AND ge.activo = TRUE
                  AND e.activa = TRUE
            """
            # estrategias = await self.mcp.execute_sql(query)

            # if not estrategias:
            #     return 0

            estrategias = await self.mcp.execute_sql(query)

            if not estrategias or not isinstance(estrategias, list):
                logger.error(f"Formato inesperado en estrategias: {estrategias}")
                return 0

            # Obtener suscriptores activos del grupo
            subs_query = f"""
                SELECT DISTINCT s.id, s.email
                FROM subscribers s
                JOIN subscriber_grupos sg ON s.id = sg.subscriber_id
                WHERE sg.grupo_id = {grupo_id}
                  AND s.estado_mailrelay = 'activo'
            """
            subscribers = await self.mcp.execute_sql(subs_query)

            if not subscribers:
                return 0

            total_assigned = 0

            # Para cada estrategia, asignar suscriptores
            for estrategia in estrategias:
                estrategia_id = estrategia['estrategia_id']

                # Obtener estado 'nuevo'
                estado_query = "SELECT id FROM estados_estrategias WHERE nombre = 'nuevo'"
                estado = await self.mcp.execute_sql(estado_query)
                estado_id = estado[0]['id'] if isinstance(estado, list) else estado['id']

                for sub in subscribers:
                    subscriber_id = sub['id']

                    # Verificar si ya está en la estrategia
                    check_query = f"""
                        SELECT id FROM subscriber_estrategias
                        WHERE subscriber_id = {subscriber_id}
                          AND estrategia_id = {estrategia_id}
                    """
                    if not await self.mcp.execute_sql(check_query):
                        # Agregar a la estrategia
                        insert_query = f"""
                            INSERT INTO subscriber_estrategias
                            (subscriber_id, estrategia_id, estado_estrategia_id, paso_actual)
                            VALUES ({subscriber_id}, {estrategia_id}, {estado_id}, 0)
                        """
                        await self.mcp.execute_sql(insert_query)
                        total_assigned += 1

                        logger.info(f"✅ Suscriptor {sub['email']} agregado a estrategia {estrategia['nombre']}")

            return total_assigned

        except Exception as e:
            logger.error(f"Error asignando grupo a estrategias: {str(e)}")
            return 0
        
    # ------------------    
    # sincronizar nuevos suscriptores
    # ------------------
    async def sync_new_subscribers(self):
        """Sincronizar nuevos suscriptores (ejecución periódica)"""
        logger.info("Sincronizando nuevos suscriptores...")

        try:
            # Obtener el último ID sincronizado
            query = """
                SELECT MAX(mailrelay_subscriber_id) as max_id
                FROM subscribers
            """
            result = await self.mcp.execute_sql(query)
            last_id = result[0]['max_id'] if result and result[0]['max_id'] else 0

            # Obtener suscriptores nuevos de Mailrelay
            new_subs_response = await self.mcp.mailrelay_get_subscribers(
                per_page=100,
                q_by_status='active',
                q_id_gteq=last_id + 1
            )

            if not new_subs_response.get('success'):
                return

            new_subscribers = new_subs_response.get('data', [])

            if not new_subscribers:
                logger.info("No hay nuevos suscriptores")
                return

            logger.info(f"Encontrados {len(new_subscribers)} nuevos suscriptores")

            for sub in new_subscribers:
                # Obtener grupos del suscriptor
                sub_detail = await self.mcp.mailrelay_get_subscriber_by_id(sub['id'])

                if sub_detail.get('success') and 'groups' in sub_detail.get('data', {}):
                    groups = sub_detail['data']['groups']

                    for group in groups:
                        # Obtener grupo en BD interna
                        grupo_bd_query = f"""
                            SELECT id FROM grupos_mailrelay
                            WHERE mailrelay_group_id = {group['id']}
                        """
                        grupo_bd = await self.mcp.execute_sql(grupo_bd_query)

                        if grupo_bd:
                            grupo_id = grupo_bd[0]['id'] if isinstance(grupo_bd, list) else grupo_bd['id']

                            # Sincronizar suscriptor
                            await self._sync_subscriber(sub, grupo_id)

                            # Asignar a estrategias del grupo
                            await self._assign_group_to_strategies(grupo_id)

            await self._log_action(
                accion="sync_nuevos_suscriptores",
                nivel="info",
                tipo="sync",
                detalles=f"Sincronizados {len(new_subscribers)} nuevos suscriptores",
                exitoso=True
            )

        except Exception as e:
            logger.error(f"Error sincronizando nuevos suscriptores: {str(e)}")
            await self._log_action(
                accion="sync_nuevos_suscriptores",
                nivel="error",
                tipo="sync",
                detalles=str(e),
                exitoso=False,
                error_mensaje=str(e)
            )

    # ------------------
    # verificar desuscripciones
    # ------------------

    async def check_unsubscribes(self):
        """Verificar desuscripciones en Mailrelay y actualizar BD"""
        logger.info("Verificando desuscripciones...")

        try:
            # Obtener campañas enviadas recientes
            sent_campaigns = await self.mcp.execute_sql("""
                SELECT DISTINCT mailrelay_sent_campaign_id
                FROM interacciones_boletines
                WHERE mailrelay_sent_campaign_id IS NOT NULL
                  AND enviado_at >= DATE_SUB(NOW(), INTERVAL 7 DAY)
            """)

            if not sent_campaigns:
                return

            unsubscribed_count = 0

            for campaign in sent_campaigns:
                campaign_id = campaign['mailrelay_sent_campaign_id']

                # Obtener eventos de desuscripción
                unsub_events = await self.mcp.mailrelay_get_sent_campaign_unsubscribe_events(
                    campaign_id=campaign_id,
                    per_page=100
                )

                if unsub_events.get('success') and unsub_events.get('data'):
                    events = unsub_events['data']

                    for event in events:
                        email = event.get('email')
                        if email:
                            # Actualizar estado del suscriptor
                            update_query = f"""
                                UPDATE subscribers
                                SET estado_mailrelay = 'desuscrito',
                                    desuscrito_at = NOW()
                                WHERE email = '{email}'
                            """
                            await self.mcp.execute_sql(update_query)

                            # Marcar estrategias como inactivas
                            estado_inactivo = await self.mcp.execute_sql(
                                "SELECT id FROM estados_estrategias WHERE nombre = 'inactivo'"
                            )
                            estado_id = estado_inactivo[0]['id']

                            await self.mcp.execute_sql(f"""
                                UPDATE subscriber_estrategias se
                                JOIN subscribers s ON se.subscriber_id = s.id
                                SET se.estado_estrategia_id = {estado_id}
                                WHERE s.email = '{email}'
                                  AND se.estado_estrategia_id IN (
                                      SELECT id FROM estados_estrategias
                                      WHERE nombre IN ('nuevo', 'activo')
                                  )
                            """)

                            unsubscribed_count += 1
                            logger.info(f"Suscriptor desuscrito: {email}")

            if unsubscribed_count > 0:
                await self._log_action(
                    accion="procesar_desuscripciones",
                    nivel="info",
                    tipo="update",
                    detalles=f"Procesadas {unsubscribed_count} desuscripciones",
                    exitoso=True
                )

        except Exception as e:
            logger.error(f"Error verificando desuscripciones: {str(e)}")

    # ------------------
    # Registro de acciones en la tabla agente_logs
    # ------------------
    async def _log_action(
        self,
        accion: str,
        nivel: str,
        tipo: str,
        detalles: str,
        exitoso: bool = True,
        estrategia_id: int = None,
        subscriber_id: int = None,
        error_mensaje: str = None,
        duracion_ms: int = None
    ):
        """Registrar acción en la tabla agente_logs"""
        try:
            query = f"""
                INSERT INTO agente_logs
                (accion, nivel, tipo, estrategia_id, subscriber_id, detalles,
                 exitoso, error_mensaje, duracion_ms)
                VALUES (
                    '{accion}',
                    '{nivel}',
                    '{tipo}',
                    {estrategia_id if estrategia_id else 'NULL'},
                    {subscriber_id if subscriber_id else 'NULL'},
                    '{detalles.replace("'", "''")}',
                    {1 if exitoso else 0},
                    {f"'{error_mensaje.replace("'", "''")}'" if error_mensaje else 'NULL'},
                    {duracion_ms if duracion_ms else 'NULL'}
                )
            """
            await self.mcp.execute_sql(query)
        except Exception as e:
            logger.error(f"Error registrando log: {str(e)}")

    # ------------------
    # Funciones expuestas para LLM
    # - crear estrategia con LLM
    # ------------------

    async def create_strategy_with_llm(
        self,
        producto_id: int,
        nombre: str,
        descripcion: str = None,
        grupo_ids: List[int] = None
    ) -> int:
        """Crear estrategia (llamado desde LLM)"""
        try:
            query = f"""
                INSERT INTO estrategias (producto_id, nombre, descripcion, activa)
                VALUES ({producto_id}, '{nombre}',
                        {f"'{descripcion}'" if descripcion else 'NULL'}, TRUE)
            """
            await self.mcp.execute_sql(query)

            result = await self.mcp.execute_sql("SELECT LAST_INSERT_ID() as id")
            estrategia_id = result[0]['id']

            if grupo_ids:
                for grupo_id in grupo_ids:
                    await self.mcp.execute_sql(f"""
                        INSERT INTO grupo_estrategias (grupo_id, estrategia_id, activa)
                        VALUES ({grupo_id}, {estrategia_id}, TRUE)
                    """)

            await self._log_action(
                accion="crear_estrategia_llm",
                nivel="info",
                tipo="strategy",
                estrategia_id=estrategia_id,
                detalles=f"Estrategia '{nombre}' creada via LLM",
                exitoso=True
            )

            return estrategia_id

        except Exception as e:
            logger.error(f"Error creando estrategia: {str(e)}")
            raise

    # ------------------
    # Procesar grupos individuales
    # ------------------
    
    async def process_individual_groups(self):
        """Procesar grupos de masterclass y crear grupos individuales"""
        logger.info("Procesando grupos individuales...")
        
        try:
            # Crear gestor de grupos individuales
            individual_manager = IndividualGroupsManager(self.mcp)
            
            # Procesar todos los grupos de masterclass
            stats = await individual_manager.process_all_masterclass_groups()
            
            # Registrar en logs
            await self._log_action(
                accion="procesar_grupos_individuales",
                nivel="info",
                tipo="sync",
                detalles=f"Procesados {stats['grupos_procesados']} grupos, "
                        f"creados {stats['grupos_individuales_creados']} grupos individuales, "
                        f"configurados {stats['suscriptores_movidos']} suscriptores",
                exitoso=stats['errores'] == 0
            )
            
            logger.info(
                f"✅ Proceso completado: {stats['suscriptores_movidos']} suscriptores configurados"
            )
            
        except Exception as e:
            logger.error(f"Error procesando grupos individuales: {str(e)}")
            await self._log_action(
                accion="procesar_grupos_individuales",
                nivel="error",
                tipo="sync",
                detalles=str(e),
                exitoso=False,
                error_mensaje=str(e)
            )

