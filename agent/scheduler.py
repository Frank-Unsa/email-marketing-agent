import asyncio
from typing import Dict, List
from datetime import datetime, timedelta
import os
import pytz
from client.mcp_client import MCPClient
from agent.strategy_manager import StrategyManager
from utils.logger import setup_logger

logger = setup_logger("scheduler")

class Scheduler:
    """Programador de tareas periódicas del sistema"""
    
    def __init__(self, mcp_client: MCPClient, strategy_manager: StrategyManager, campaign_agent):
        self.mcp = mcp_client
        self.strategy_manager = strategy_manager
        self.campaign_agent = campaign_agent
        self.is_running = False
        self.tasks = []
        
        # Configuración desde variables de entorno
        self.sync_interval = int(os.getenv('SYNC_NEW_SUBSCRIBERS_INTERVAL', 300))
        self.send_interval = int(os.getenv('PROCESS_SENDS_INTERVAL', 60))
        self.update_interval = int(os.getenv('UPDATE_INTERACTIONS_INTERVAL', 600))
        self.expired_interval = int(os.getenv('CHECK_EXPIRED_INTERVAL', 1800))
        self.individual_groups_interval = int(os.getenv('PROCESS_INDIVIDUAL_GROUPS_INTERVAL', 600))
        self.default_send_hour = int(os.getenv('DEFAULT_SEND_HOUR', 8))
        self.timezone = pytz.timezone(os.getenv('TIMEZONE', 'America/Mexico_City'))
    
    async def start(self):
        """Iniciar todas las tareas periódicas"""
        logger.info("Iniciando Scheduler...")
        
        self.is_running = True
        
        # Crear tareas asíncronas
        self.tasks = [
            asyncio.create_task(self._run_periodic_task(
                self.check_new_subscribers,
                self.sync_interval,
                "Sincronizar nuevos suscriptores"
            )),
            asyncio.create_task(self._run_periodic_task(
                self.process_pending_sends,
                self.send_interval,
                "Procesar envíos pendientes"
            )),
            asyncio.create_task(self._run_periodic_task(
                self.update_interaction_states,
                self.update_interval,
                "Actualizar estados de interacción"
            )),
            asyncio.create_task(self._run_periodic_task(
                self.check_expired_newsletters,
                self.expired_interval,
                "Verificar boletines expirados"
            )),
            asyncio.create_task(self._run_periodic_task(
                self.process_individual_groups,
                self.individual_groups_interval,
                "Procesar grupos individuales"
            ))
        ]
        
        logger.info(f"Scheduler iniciado con {len(self.tasks)} tareas")
    
    async def stop(self):
        """Detener todas las tareas"""
        logger.info("Deteniendo Scheduler...")
        
        self.is_running = False
        
        for task in self.tasks:
            task.cancel()
        
        await asyncio.gather(*self.tasks, return_exceptions=True)
        logger.info("Scheduler detenido")
    
    async def _run_periodic_task(self, task_func, interval: int, task_name: str):
        """Ejecutar tarea periódicamente"""
        logger.info(f"Tarea '{task_name}' programada cada {interval}s")
        
        while self.is_running:
            try:
                start_time = datetime.now()
                
                await task_func()
                
                duration = (datetime.now() - start_time).total_seconds()
                logger.debug(f"'{task_name}' completada en {duration:.2f}s")
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error en '{task_name}': {str(e)}")
            
            await asyncio.sleep(interval)
    
    async def check_new_subscribers(self):
        """Verificar y sincronizar nuevos suscriptores"""
        logger.debug("Verificando nuevos suscriptores...")
        await self.campaign_agent.sync_new_subscribers()
        await self.campaign_agent.check_unsubscribes()
    
    async def process_individual_groups(self):
        """Procesar grupos de masterclass y crear grupos individuales"""
        logger.debug("Procesando grupos individuales...")
        await self.campaign_agent.process_individual_groups()
    
    async def process_pending_sends(self):
        """Procesar envíos de boletines pendientes"""
        logger.debug("Procesando envíos pendientes...")
        
        try:
            # Obtener estrategias con suscriptores activos
            pending_strategies = await self.strategy_manager.get_pending_strategies()
            
            if not pending_strategies:
                return
            
            logger.info(f"{len(pending_strategies)} estrategias activas")
            
            for strategy in pending_strategies:
                await self._process_strategy_send(strategy)
        
        except Exception as e:
            logger.error(f"Error procesando envíos: {str(e)}")
    
    # ------------------
    # Procesar envío para una estrategia específica
    # ------------------
    async def _process_strategy_send(self, strategy: Dict):
        """Procesar envío para una estrategia específica"""
        try:
            subscriber_estrategia_id = strategy['subscriber_estrategia_id']
            email = strategy['email']
            
            # Verificar si ya tiene interacciones previas CON MÁS INFORMACIÓN
            pending_query = f"""
                SELECT ib.id, ib.proximo_envio_programado_at, ib.estado_interaccion_id,
                       ei.nombre as estado_nombre, ib.abierto_at, ib.primer_clic_at,
                       b.condicion_avance
                FROM interacciones_boletines ib
                JOIN estados_interacciones ei ON ib.estado_interaccion_id = ei.id
                JOIN boletines b ON ib.boletin_id = b.id
                WHERE ib.subscriber_estrategia_id = {subscriber_estrategia_id}
                ORDER BY ib.created_at DESC
                LIMIT 1
            """
            pending = await self.mcp.execute_sql(pending_query)
            
            # Si tiene interacción previa, verificar si debe avanzar
            if pending:
                interaccion = pending[0] if isinstance(pending, list) else pending
                interaccion_id = interaccion['id']
                estado_nombre = interaccion.get('estado_nombre')
                condicion_avance = interaccion.get('condicion_avance')
                abierto_at = interaccion.get('abierto_at')
                primer_clic_at = interaccion.get('primer_clic_at')
                proximo_envio = interaccion.get('proximo_envio_programado_at')
                
                # LOGS MEJORADOS para debugging
                logger.info(f"🔍 Interacción {interaccion_id} | Estado: {estado_nombre} | Condición: {condicion_avance}")
                logger.info(f"🔍 Abierto: {abierto_at} | Clic: {primer_clic_at} | Próx envío: {proximo_envio}")
                
                # Usar should_advance para determinar si puede avanzar
                should_advance, next_send_date, motivo = await self.strategy_manager.should_advance(interaccion_id)
                
                logger.info(f"🔍 should_advance retornó: {should_advance} | Fecha: {next_send_date} | Motivo: {motivo}")
                
                # Si NO debe avanzar, salir
                if not should_advance:
                    logger.debug(f"Esperando condición para {email}: {motivo}")
                    return
                
                # CUMPLIÓ LA CONDICIÓN - Verificar si ya es hora de enviar
                if next_send_date:
                    # Convertir fecha si es string
                    if isinstance(next_send_date, str):
                        from agent.strategy_manager import parse_datetime
                        next_send_date = parse_datetime(next_send_date)
                    
                    now = datetime.now()
                    
                    # Si aún no es hora, actualizar proximo_envio y esperar
                    if next_send_date and now < next_send_date:
                        tiempo_restante = next_send_date - now
                        logger.info(f"⏰ Envío programado para {email} en {tiempo_restante.total_seconds()/3600:.1f}h ({next_send_date})")
                        
                        # Actualizar proximo_envio_programado_at
                        await self.mcp.execute_sql(f"""
                            UPDATE interacciones_boletines
                            SET proximo_envio_programado_at = '{next_send_date.strftime('%Y-%m-%d %H:%M:%S')}'
                            WHERE id = {interaccion_id}
                        """)
                        return
                
                # Ya es hora o no hay delay, enviar siguiente boletín
                logger.info(f"Enviando siguiente boletín para {email} | Motivo: {motivo}")
                await self._send_next_newsletter(strategy)
                return
            
            # Si no tiene envíos previos, enviar el primero
            logger.info(f"Enviando primer boletín para {email}")
            await self._send_first_newsletter(strategy)
        
        except Exception as e:
            logger.error(f"Error procesando estrategia {strategy.get('subscriber_estrategia_id')}: {str(e)}")
    # ------------------
    # Enviar el primer boletín de una estrategia
    # ------------------

    async def _send_first_newsletter(self, strategy: Dict):
        """Enviar el primer boletín de una estrategia"""
        try:
            subscriber_estrategia_id = strategy['subscriber_estrategia_id']
            email = strategy['email']
            
            # Obtener primer boletín
            next_newsletter = await self.strategy_manager.get_next_newsletter(subscriber_estrategia_id)
            
            if not next_newsletter:
                # No hay más boletines, marcar estrategia completa
                await self.strategy_manager.mark_strategy_complete(subscriber_estrategia_id)
                return
            
            # Validar tipo de campaña
            valid = await self.strategy_manager.validate_campaign_type(
                next_newsletter['mailrelay_campaign_id'],
                next_newsletter['tipo']
            )
            
            if not valid:
                logger.warning(f"Campaña {next_newsletter['mailrelay_campaign_id']} no válida")
                return
            
            # Obtener grupos del suscriptor QUE ESTÉN EN LA ESTRATEGIA
            subscriber_id = strategy['subscriber_id']
            estrategia_id = strategy['estrategia_id']
            groups_query = f"""
                SELECT DISTINCT gm.mailrelay_group_id
                FROM subscriber_grupos sg
                JOIN grupos_mailrelay gm ON sg.grupo_id = gm.id
                JOIN grupo_estrategias ge ON gm.id = ge.grupo_id
                WHERE sg.subscriber_id = {subscriber_id}
                  AND ge.estrategia_id = {estrategia_id}
                  AND ge.activo = TRUE
            """
            groups = await self.mcp.execute_sql(groups_query)
            
            if not groups:
                logger.warning(f"Suscriptor {email} no tiene grupos")
                return
            
            group_ids = [g['mailrelay_group_id'] for g in groups]
            
            # Enviar campaña via Mailrelay
            send_result = await self.mcp.mailrelay_send_campaign(
                campaign_id=next_newsletter['mailrelay_campaign_id'],
                target='groups',
                group_ids=group_ids
            )
            
            if not send_result.get('success'):
                logger.error(f"Error enviando campaña: {send_result.get('error')}")
                return
            
            # Calcular fecha de expiración
            expira_at = datetime.now() + timedelta(hours=next_newsletter['tiempo_vida_horas'])
            
            # CRÍTICO: Calcular próximo envío basado en la condición
            condicion = next_newsletter['condicion_avance']
            proximo_envio_at = None
            
            if condicion == 'tiempo':
                # Envío basado solo en tiempo
                proximo_envio_at = datetime.now() + timedelta(hours=next_newsletter['delay_default_horas'])
            
            elif condicion == 'tiempo_o_apertura':
                # Programar para delay_default, se adelantará si abre antes
                proximo_envio_at = datetime.now() + timedelta(hours=next_newsletter['delay_default_horas'])
            
            elif condicion == 'apertura':
                # NO programar envío automático, solo avanza si abre o expira
                # El sistema recalculará cuando detecte apertura o expiración
                proximo_envio_at = None
            
            elif condicion == 'click':
                # NO programar envío automático, solo avanza si hace clic o expira
                proximo_envio_at = None
            
            # Crear registro de interacción CON proximo_envio_at
            interaccion_id = await self.strategy_manager.create_interaction_record(
                subscriber_estrategia_id,
                next_newsletter['id'],
                expira_at,
                proximo_envio_at  # <-- AHORA SÍ lo pasamos
            )
            logger.info(f"Interacción creada: {interaccion_id} para {email}")

            if interaccion_id:
                # Actualizar con datos de Mailrelay
                logger.info(f"DEBUG - Respuesta completa de Mailrelay: {send_result}")
                sent_campaign_id = send_result.get('data', {}).get('id')
                logger.info(f"DEBUG - sent_campaign_id extraído: {sent_campaign_id}")
                
                if sent_campaign_id:
                    await self.mcp.execute_sql(f"""
                        UPDATE interacciones_boletines
                        SET mailrelay_sent_campaign_id = {sent_campaign_id}
                        WHERE id = {interaccion_id}
                    """)
                    logger.info(f"Guardado mailrelay_sent_campaign_id: {sent_campaign_id}")
                else:
                    logger.warning(f"No se pudo extraer sent_campaign_id de la respuesta. Respuesta: {send_result}")
            else:
                logger.info(f"DEBUG - Respuesta completa de Mailrelay: {send_result}")
                logger.warning("No se pudo crear el registro de interacción")
            
            
            # Avanzar paso en estrategia
            await self.strategy_manager.advance_to_next_step(
                subscriber_estrategia_id,
                next_newsletter['id']
            )
            
            # Actualizar estado a 'activo'
            estado_query = "SELECT id FROM estados_estrategias WHERE nombre = 'activo'"
            estado = await self.mcp.execute_sql(estado_query)
            estado_id = estado[0]['id']
            
            await self.mcp.execute_sql(f"""
                UPDATE subscriber_estrategias
                SET estado_estrategia_id = {estado_id}
                WHERE id = {subscriber_estrategia_id}
            """)
            
            logger.info(f"Boletín enviado a {email} - {next_newsletter['titulo']} | Próximo envío: {proximo_envio_at or 'Espera condición'}")
            
            # Registrar en logs
            await self.campaign_agent._log_action(
                accion="enviar_boletin",
                nivel="info",
                tipo="send",
                estrategia_id=strategy['estrategia_id'],
                subscriber_id=subscriber_id,
                detalles=f"Enviado boletín '{next_newsletter['titulo']}' a {email}",
                exitoso=True
            )
        
        except Exception as e:
            logger.error(f"Error enviando primer boletín: {str(e)}")
    
    # ------------------
    # Enviar el siguiente boletín de una estrategia
    # ------------------

    async def _send_next_newsletter(self, strategy: Dict):
        """Enviar el siguiente boletín de una estrategia"""
        try:
            # Similar a _send_first_newsletter pero verifica condiciones de avance
            subscriber_estrategia_id = strategy['subscriber_estrategia_id']
            
            # Obtener última interacción
            last_interaction_query = f"""
                SELECT id FROM interacciones_boletines
                WHERE subscriber_estrategia_id = {subscriber_estrategia_id}
                ORDER BY created_at DESC
                LIMIT 1
            """
            last_interaction = await self.mcp.execute_sql(last_interaction_query)
            
            if not last_interaction:
                return
            
            interaccion_id = last_interaction[0]['id']
            
            # Verificar si debe avanzar (retorna: bool, datetime, str)
            should_advance, proximo_envio, motivo = await self.strategy_manager.should_advance(interaccion_id)
            
            if not should_advance:
                # Actualizar proximo_envio_programado_at si hay fecha
                if proximo_envio:
                    await self.mcp.execute_sql(f"""
                        UPDATE interacciones_boletines
                        SET proximo_envio_programado_at = '{proximo_envio.strftime('%Y-%m-%d %H:%M:%S')}'
                        WHERE id = {interaccion_id}
                    """)
                return
            
            # Obtener siguiente boletín
            next_newsletter = await self.strategy_manager.get_next_newsletter(subscriber_estrategia_id)
            
            if not next_newsletter:
                # No hay más boletines, completar estrategia
                await self.strategy_manager.mark_strategy_complete(subscriber_estrategia_id)
                logger.info(f"Estrategia completada para {strategy['email']}")
                return
            
            # Validar tipo de campaña
            valid = await self.strategy_manager.validate_campaign_type(
                next_newsletter['mailrelay_campaign_id'],
                next_newsletter['tipo']
            )
            
            if not valid:
                logger.warning(f"Campaña {next_newsletter['mailrelay_campaign_id']} no válida")
                return
            
            # Obtener grupos del suscriptor QUE ESTÉN EN LA ESTRATEGIA
            subscriber_id = strategy['subscriber_id']
            estrategia_id = strategy['estrategia_id']
            groups_query = f"""
                SELECT DISTINCT gm.mailrelay_group_id
                FROM subscriber_grupos sg
                JOIN grupos_mailrelay gm ON sg.grupo_id = gm.id
                JOIN grupo_estrategias ge ON gm.id = ge.grupo_id
                WHERE sg.subscriber_id = {subscriber_id}
                  AND ge.estrategia_id = {estrategia_id}
                  AND ge.activo = TRUE
            """
            groups = await self.mcp.execute_sql(groups_query)
            group_ids = [g['mailrelay_group_id'] for g in groups]
            
            # Enviar campaña
            send_result = await self.mcp.mailrelay_send_campaign(
                campaign_id=next_newsletter['mailrelay_campaign_id'],
                target='groups',
                group_ids=group_ids
            )
            
            if send_result.get('success'):
                # Calcular expiración
                expira_at = datetime.now() + timedelta(hours=next_newsletter['tiempo_vida_horas'])
                
                # Calcular próximo envío basado en condición
                condicion = next_newsletter['condicion_avance']
                proximo_envio_at = None
                
                if condicion == 'tiempo':
                    proximo_envio_at = datetime.now() + timedelta(hours=next_newsletter['delay_default_horas'])
                elif condicion == 'tiempo_o_apertura':
                    proximo_envio_at = datetime.now() + timedelta(hours=next_newsletter['delay_default_horas'])
                # Para 'apertura' y 'click', proximo_envio_at queda en None
                
                # Crear nueva interacción con proximo_envio_at
                new_interaccion_id = await self.strategy_manager.create_interaction_record(
                    subscriber_estrategia_id,
                    next_newsletter['id'],
                    expira_at,
                    proximo_envio_at,
                    motivo  # Usar el motivo del avance
                )
                
                # Actualizar sent_campaign_id
                if new_interaccion_id:
                    logger.info(f"DEBUG - Respuesta completa de Mailrelay (siguiente): {send_result}")
                    sent_campaign_id = send_result.get('data', {}).get('id')
                    logger.info(f"DEBUG - sent_campaign_id extraído (siguiente): {sent_campaign_id}")
                    
                    if sent_campaign_id:
                        await self.mcp.execute_sql(f"""
                            UPDATE interacciones_boletines
                            SET mailrelay_sent_campaign_id = {sent_campaign_id}
                            WHERE id = {new_interaccion_id}
                        """)
                        logger.info(f"Guardado mailrelay_sent_campaign_id: {sent_campaign_id} para siguiente boletín")
                    else:
                        logger.warning(f"⚠️ No se pudo extraer sent_campaign_id (siguiente). Respuesta: {send_result}")
                
                # Avanzar paso
                await self.strategy_manager.advance_to_next_step(
                    subscriber_estrategia_id,
                    next_newsletter['id']
                )
                
                logger.info(f"Siguiente boletín enviado a {strategy['email']} - {next_newsletter['titulo']}")
                
                # Log
                await self.campaign_agent._log_action(
                    accion="enviar_boletin",
                    nivel="info",
                    tipo="send",
                    estrategia_id=strategy['estrategia_id'],
                    subscriber_id=subscriber_id,
                    detalles=f"Enviado '{next_newsletter['titulo']}'",
                    exitoso=True
                )
        
        except Exception as e:
            logger.error(f"Error enviando siguiente boletín: {str(e)}")
    
    async def update_interaction_states(self):
        """Actualizar estados de interacciones consultando Mailrelay"""
        logger.info("Actualizando estados de interacciones...")
        
        try:
            # Obtener interacciones recientes pendientes de actualizar
            query = """
                SELECT DISTINCT
                    ib.id,
                    ib.mailrelay_sent_campaign_id,
                    ib.estado_interaccion_id,
                    ei.nombre as estado_nombre
                FROM interacciones_boletines ib
                JOIN estados_interacciones ei ON ib.estado_interaccion_id = ei.id
                WHERE ib.mailrelay_sent_campaign_id IS NOT NULL
                  AND ei.nombre NOT IN ('completado', 'expirado')
                  AND ib.enviado_at >= DATE_SUB(NOW(), INTERVAL 7 DAY)
                LIMIT 50
            """
            interactions = await self.mcp.execute_sql(query)
            
            if not interactions:
                return
            
            logger.info(f"Actualizando {len(interactions)} interacciones")
            
            for interaction in interactions:
                await self._update_single_interaction(interaction)
        
        except Exception as e:
            logger.error(f"Error actualizando interacciones: {str(e)}")
    
    async def _update_single_interaction(self, interaction: Dict):
        """Actualizar una interacción individual"""
        try:
            interaccion_id = interaction['id']
            sent_campaign_id = interaction['mailrelay_sent_campaign_id']
            
            # Obtener detalles de la campaña enviada
            campaign_data = await self.mcp.mailrelay_get_sent_campaign_by_id(sent_campaign_id)
            
            if not campaign_data.get('success'):
                return
            
            # Obtener emails enviados
            emails_data = await self.mcp.mailrelay_get_sent_campaign_emails(
                campaign_id=sent_campaign_id,
                per_page=100
            )
            
            if emails_data.get('success'):
                emails = emails_data.get('data', [])
                
                for email in emails:
                    # Buscar el email específico del suscriptor
                    await self._process_email_status(interaccion_id, email)
            
            # Obtener clics
            clicks_data = await self.mcp.mailrelay_get_sent_campaign_clicks(
                campaign_id=sent_campaign_id,
                per_page=100
            )
            
            if clicks_data.get('success'):
                await self._process_clicks(interaccion_id, clicks_data.get('data', []))
            
            # Obtener impresiones (aperturas)
            impressions_data = await self.mcp.mailrelay_get_sent_campaign_impressions(
                campaign_id=sent_campaign_id,
                per_page=100
            )
            
            if impressions_data.get('success'):
                await self._process_impressions(interaccion_id, impressions_data.get('data', []))
        
        except Exception as e:
            logger.error(f"Error actualizando interacción {interaction.get('id')}: {str(e)}")
    
    async def _process_email_status(self, interaccion_id: int, email_data: Dict):
        """Procesar estado de un email enviado"""
        try:
            status = email_data.get('status', '').lower()
            
            # Obtener estado correspondiente
            estado_map = {
                'delivered': 'entregado',
                'opened': 'abierto',
                'clicked': 'clic',
                'bounced': 'rebote',
                'spam': 'spam'
            }
            
            nuevo_estado = estado_map.get(status)
            
            if nuevo_estado:
                # Obtener ID del estado
                estado_query = f"SELECT id FROM estados_interacciones WHERE nombre = '{nuevo_estado}'"
                estado = await self.mcp.execute_sql(estado_query)
                
                if estado:
                    estado_id = estado[0]['id']
                    
                    # Actualizar interacción
                    update_fields = [f"estado_interaccion_id = {estado_id}"]
                    
                    if email_data.get('delivered_at'):
                        update_fields.append(f"entregado_at = '{email_data['delivered_at']}'")
                    
                    if email_data.get('opened_at'):
                        update_fields.append(f"abierto_at = '{email_data['opened_at']}'")
                    
                    update_query = f"""
                        UPDATE interacciones_boletines
                        SET {', '.join(update_fields)},
                            mailrelay_sent_email_id = {email_data.get('id', 'NULL')},
                            ultimo_evento_at = NOW()
                        WHERE id = {interaccion_id}
                    """
                    await self.mcp.execute_sql(update_query)
        
        except Exception as e:
            logger.error(f"Error procesando estado de email: {str(e)}")
    
    async def _process_clicks(self, interaccion_id: int, clicks_data: List[Dict]):
        """Procesar clics de una campaña"""
        try:
            if not clicks_data:
                return
            
            # Contar clics totales
            total_clicks = len(clicks_data)
            logger.info(f"🖱️ Procesando {total_clicks} clic(s) para interacción {interaccion_id}")
            
            # Obtener primer clic
            first_click = min(clicks_data, key=lambda x: x.get('clicked_at', datetime.now()))
            clicked_at_raw = first_click.get('clicked_at')
            
            # Convertir fecha del clic a formato MySQL
            if isinstance(clicked_at_raw, str):
                clicked_at_raw = clicked_at_raw.replace('Z', '+00:00')
                try:
                    from agent.strategy_manager import parse_datetime
                    clicked_dt = parse_datetime(clicked_at_raw)
                    clicked_at_mysql = clicked_dt.strftime('%Y-%m-%d %H:%M:%S') if clicked_dt else datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                except:
                    clicked_at_mysql = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            elif isinstance(clicked_at_raw, datetime):
                clicked_at_mysql = clicked_at_raw.strftime('%Y-%m-%d %H:%M:%S')
            else:
                clicked_at_mysql = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            
            # Actualizar contador Y fecha del primer clic usando COALESCE
            await self.mcp.execute_sql(f"""
                UPDATE interacciones_boletines
                SET total_clicks = {total_clicks},
                    primer_clic_at = COALESCE(primer_clic_at, '{clicked_at_mysql}'),
                    ultimo_evento_at = NOW()
                WHERE id = {interaccion_id}
            """)
            logger.info(f"Actualizado total_clicks = {total_clicks}, primer_clic_at = {clicked_at_mysql}")

            
            # Insertar registros de clicks con conversión de fechas
            for click in clicks_data:
                click_time_raw = click.get('clicked_at')
                if isinstance(click_time_raw, str):
                    click_time_raw = click_time_raw.replace('Z', '+00:00')
                    try:
                        from agent.strategy_manager import parse_datetime
                        click_dt = parse_datetime(click_time_raw)
                        click_time_mysql = click_dt.strftime('%Y-%m-%d %H:%M:%S') if click_dt else datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                    except:
                        click_time_mysql = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                elif isinstance(click_time_raw, datetime):
                    click_time_mysql = click_time_raw.strftime('%Y-%m-%d %H:%M:%S')
                else:
                    click_time_mysql = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                
                await self.mcp.execute_sql(f"""
                    INSERT INTO clicks 
                    (interaccion_id, url, browser, os, device, ip, city, region, 
                     country, clicked_at)
                    VALUES (
                        {interaccion_id},
                        '{click.get('url', '')}',
                        '{click.get('browser', '')}',
                        '{click.get('os', '')}',
                        '{click.get('device', '')}',
                        '{click.get('ip', '')}',
                        '{click.get('city', '')}',
                        '{click.get('region', '')}',
                        '{click.get('country', '')}',
                        '{click_time_mysql}'
                    )
                    ON DUPLICATE KEY UPDATE id=id
                """)
            
            logger.info(f"Insertados {len(clicks_data)} registro(s) en tabla clicks")
            
            # Actualizar estado a 'clic' si hay clics
            if total_clicks > 0:
                estado_query = "SELECT id FROM estados_interacciones WHERE nombre = 'clic'"
                estado = await self.mcp.execute_sql(estado_query)
                if estado:
                    await self.mcp.execute_sql(f"""
                        UPDATE interacciones_boletines
                        SET estado_interaccion_id = {estado[0]['id']}
                        WHERE id = {interaccion_id}
                          AND estado_interaccion_id IN (
                              SELECT id FROM estados_interacciones 
                              WHERE nombre IN ('programado', 'enviado', 'entregado', 'abierto')
                          )
                    """)
                    logger.info(f"Estado actualizado a 'clic' para interacción {interaccion_id}")
        
        except Exception as e:
            logger.error(f"Error procesando clics: {str(e)}")
    
    async def _process_impressions(self, interaccion_id: int, impressions_data: List[Dict]):
        """Procesar impresiones (aperturas) de una campaña"""
        try:
            if not impressions_data:
                logger.debug(f"No hay impresiones para interacción {interaccion_id}")
                return
            
            total_aperturas = len(impressions_data)
            logger.info(f"Procesando {total_aperturas} apertura(s) para interacción {interaccion_id}")
            
            # Registrar primera apertura con manejo robusto de fechas
            first_open = min(impressions_data, key=lambda x: x.get('opened_at', datetime.now()))
            opened_at_raw = first_open.get('opened_at')
            
            logger.info(f"DEBUG - opened_at raw de Mailrelay: {opened_at_raw} (tipo: {type(opened_at_raw)})")
            
            # Convertir fecha a formato MySQL seguro
            if opened_at_raw:
                if isinstance(opened_at_raw, str):
                    # Parsear fecha ISO y convertir a formato MySQL
                    try:
                        # Manejar formato ISO con Z
                        opened_at_raw = opened_at_raw.replace('Z', '+00:00')
                        from agent.strategy_manager import parse_datetime
                        opened_dt = parse_datetime(opened_at_raw)
                        if opened_dt:
                            opened_at_mysql = opened_dt.strftime('%Y-%m-%d %H:%M:%S')
                        else:
                            # Fallback: usar el string tal cual si parse_datetime falla
                            opened_at_mysql = opened_at_raw[:19]  # Tomar solo YYYY-MM-DD HH:MM:SS
                    except Exception as e:
                        logger.warning(f"Error parseando fecha, usando NOW(): {e}")
                        opened_at_mysql = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                elif isinstance(opened_at_raw, datetime):
                    opened_at_mysql = opened_at_raw.strftime('%Y-%m-%d %H:%M:%S')
                else:
                    logger.warning(f"Formato de fecha desconocido: {type(opened_at_raw)}")
                    opened_at_mysql = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                
                logger.info(f"DEBUG - opened_at convertido a MySQL: {opened_at_mysql}")
            else:
                opened_at_mysql = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                logger.warning(f"No se pudo obtener opened_at de los datos, usando NOW()")
            
            # Actualizar contador Y fecha de apertura usando COALESCE
            update_result = await self.mcp.execute_sql(f"""
                UPDATE interacciones_boletines
                SET total_aperturas = {total_aperturas},
                    abierto_at = COALESCE(abierto_at, '{opened_at_mysql}'),
                    ultimo_evento_at = NOW()
                WHERE id = {interaccion_id}
            """)
            
            logger.info(f"Actualizado total_aperturas = {total_aperturas}, abierto_at = {opened_at_mysql}")
            logger.info(f"DEBUG - Resultado UPDATE: {update_result}")
            
            # Insertar registros de impresiones
            for impression in impressions_data:
                # Convertir fecha de impresión también
                imp_opened_at = impression.get('opened_at')
                if isinstance(imp_opened_at, str):
                    imp_opened_at = imp_opened_at.replace('Z', '+00:00')
                    try:
                        from agent.strategy_manager import parse_datetime
                        imp_dt = parse_datetime(imp_opened_at)
                        imp_opened_mysql = imp_dt.strftime('%Y-%m-%d %H:%M:%S') if imp_dt else imp_opened_at[:19]
                    except:
                        imp_opened_mysql = imp_opened_at[:19] if len(imp_opened_at) >= 19 else datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                elif isinstance(imp_opened_at, datetime):
                    imp_opened_mysql = imp_opened_at.strftime('%Y-%m-%d %H:%M:%S')
                else:
                    imp_opened_mysql = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                
                await self.mcp.execute_sql(f"""
                    INSERT INTO impresiones
                    (interaccion_id, browser, os, device, ip, city, region, 
                     country, opened_at)
                    VALUES (
                        {interaccion_id},
                        '{impression.get('browser', '')}',
                        '{impression.get('os', '')}',
                        '{impression.get('device', '')}',
                        '{impression.get('ip', '')}',
                        '{impression.get('city', '')}',
                        '{impression.get('region', '')}',
                        '{impression.get('country', '')}',
                        '{imp_opened_mysql}'
                    )
                    ON DUPLICATE KEY UPDATE id=id
                """)
            
            logger.info(f"Insertados {len(impressions_data)} registro(s) en tabla impresiones")
            
            # Actualizar estado a 'abierto'
            if total_aperturas > 0:
                estado_query = "SELECT id FROM estados_interacciones WHERE nombre = 'abierto'"
                estado = await self.mcp.execute_sql(estado_query)
                if estado:
                    await self.mcp.execute_sql(f"""
                        UPDATE interacciones_boletines
                        SET estado_interaccion_id = {estado[0]['id']}
                        WHERE id = {interaccion_id}
                          AND estado_interaccion_id IN (
                              SELECT id FROM estados_interacciones 
                              WHERE nombre IN ('programado', 'enviado', 'entregado')
                          )
                    """)
                    logger.info(f"Estado actualizado a 'abierto' para interacción {interaccion_id}")
        
        except Exception as e:
            import traceback
            logger.error(f"Error procesando impresiones: {str(e)}")
            logger.error(f"Traceback: {traceback.format_exc()}")
    
    async def check_expired_newsletters(self):
        """Verificar boletines expirados y avanzar al siguiente"""
        logger.info("Verificando boletines expirados...")
        
        try:
            # Obtener interacciones expiradas
            query = """
                SELECT 
                    ib.id,
                    ib.subscriber_estrategia_id,
                    ib.boletin_id,
                    se.estrategia_id,
                    s.email
                FROM interacciones_boletines ib
                JOIN subscriber_estrategias se ON ib.subscriber_estrategia_id = se.id
                JOIN subscribers s ON se.subscriber_id = s.id
                JOIN estados_interacciones ei ON ib.estado_interaccion_id = ei.id
                WHERE ib.expira_at <= NOW()
                  AND ei.nombre NOT IN ('abierto', 'clic', 'expirado', 'completado')
                  AND ib.abierto_at IS NULL
            """
            expired = await self.mcp.execute_sql(query)
            
            if not expired:
                return
            
            logger.info(f"{len(expired)} boletines expirados sin abrir")
            
            for item in expired:
                # Marcar como expirado
                estado_query = "SELECT id FROM estados_interacciones WHERE nombre = 'expirado'"
                estado = await self.mcp.execute_sql(estado_query)
                estado_id = estado[0]['id']
                
                await self.mcp.execute_sql(f"""
                    UPDATE interacciones_boletines
                    SET estado_interaccion_id = {estado_id}
                    WHERE id = {item['id']}
                """)
                
                # Programar siguiente envío
                strategy_info = {
                    'subscriber_estrategia_id': item['subscriber_estrategia_id'],
                    'estrategia_id': item['estrategia_id'],
                    'subscriber_id': item['subscriber_estrategia_id'],  # Necesitarías obtener el ID real
                    'email': item['email']
                }
                
                # Verificar si debe avanzar y programar próximo envío (retorna: bool, datetime, str)
                should_advance, proximo_envio, motivo = await self.strategy_manager.should_advance(item['id'])
                
                if should_advance and proximo_envio:
                    await self.mcp.execute_sql(f"""
                        UPDATE interacciones_boletines
                        SET proximo_envio_programado_at = '{proximo_envio.strftime('%Y-%m-%d %H:%M:%S')}'
                        WHERE id = {item['id']}
                    """)
                    
                    logger.info(f"Próximo envío programado para {item['email']} a las {proximo_envio}")
        
        except Exception as e:
            logger.error(f"Error verificando boletines expirados: {str(e)}")