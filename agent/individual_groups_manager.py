import re
import asyncio
from typing import Dict, List, Optional
from datetime import datetime
from client.mcp_client import MCPClient
from utils.logger import setup_logger

logger = setup_logger("individual_groups")

class IndividualGroupsManager:
    """
    Gestor de grupos individuales para estrategias personalizadas
    
    Este módulo detecta grupos de Masterclass con patrón específico y crea
    grupos individuales para cada suscriptor, vinculándolos con sus estrategias.
    """
    
    # Patrón para detectar grupos: grupo-Masterclass-id13-S1
    # grupo-{nombre}-id{grupo_mailrelay}-S{estrategia_id}
    GROUP_PATTERN = r"grupo-(?P<nombre>\w+)-id(?P<grupo_id>\d+)-S(?P<estrategia>\d+)"
    
    def __init__(self, mcp_client: MCPClient):
        self.mcp = mcp_client
        self.stats = {
            "grupos_procesados": 0,
            "grupos_individuales_creados": 0,
            "suscriptores_movidos": 0,
            "relaciones_bd_creadas": 0,
            "suscriptores_iniciados_estrategia": 0,
            "errores": 0
        }
    
    def parse_group_name(self, group_name: str) -> Optional[Dict]:
        """
        Parsear nombre del grupo para extraer información
        
        Args:
            group_name: Nombre del grupo (ej: "grupo-Masterclass-id13-S1")
            
        Returns:
            Dict con: nombre, grupo_id_mailrelay, estrategia_id
            None si no coincide con el patrón
        """
        match = re.match(self.GROUP_PATTERN, group_name, re.IGNORECASE)
        if match:
            return {
                "nombre": match.group("nombre"),
                "grupo_id_mailrelay": int(match.group("grupo_id")),
                "estrategia_id": int(match.group("estrategia"))
            }
        return None
    
    async def get_estado_id(self, estado_nombre: str) -> Optional[int]:
        """Obtener ID de un estado de estrategia"""
        try:
            query = f"SELECT id FROM estados_estrategias WHERE nombre = '{estado_nombre}'"
            result = await self.mcp.execute_sql(query)
            if result:
                return result[0]['id'] if isinstance(result, list) else result['id']
            return None
        except Exception as e:
            logger.error(f"Error obteniendo estado '{estado_nombre}': {str(e)}")
            return None
    
    async def register_group_in_bd(
        self,
        mailrelay_group_id: int,
        group_name: str,
        description: str,
        estrategia_id: int
    ) -> Optional[int]:
        """
        Registrar grupo en BD interna y crear relación con estrategia
        
        Returns:
            ID del grupo en grupos_mailrelay, o None si falla
        """
        try:
            # 1. Verificar si el grupo ya existe en BD
            check_query = f"""
                SELECT id FROM grupos_mailrelay 
                WHERE mailrelay_group_id = {mailrelay_group_id}
            """
            existing = await self.mcp.execute_sql(check_query)
            
            if existing:
                grupo_bd_id = existing[0]['id'] if isinstance(existing, list) else existing['id']
                logger.debug(f"Grupo ya existe en BD con ID: {grupo_bd_id}")
            else:
                # 2. Insertar grupo en grupos_mailrelay
                nombre_escaped = group_name.replace("'", "''")
                desc_escaped = description.replace("'", "''") if description else ""
                
                insert_group_query = f"""
                    INSERT INTO grupos_mailrelay 
                    (mailrelay_group_id, tipo, nombre, descripcion)
                    VALUES (
                        {mailrelay_group_id},
                        'individual',
                        '{nombre_escaped}',
                        '{desc_escaped}'
                    )
                """
                await self.mcp.execute_sql(insert_group_query)
                
                # Obtener ID insertado
                get_id_query = f"""
                    SELECT id FROM grupos_mailrelay 
                    WHERE mailrelay_group_id = {mailrelay_group_id}
                """
                result = await self.mcp.execute_sql(get_id_query)
                
                if not result:
                    logger.error(f"No se pudo obtener ID del grupo recién insertado")
                    return None
                
                grupo_bd_id = result[0]['id'] if isinstance(result, list) else result['id']
                logger.info(f" Grupo registrado en BD con ID: {grupo_bd_id}")
            
            # 3. Verificar si ya existe la relación grupo-estrategia
            check_relation_query = f"""
                SELECT id FROM grupo_estrategias
                WHERE grupo_id = {grupo_bd_id} AND estrategia_id = {estrategia_id}
            """
            existing_relation = await self.mcp.execute_sql(check_relation_query)
            
            if not existing_relation:
                # 4. Crear relación grupo-estrategia
                insert_relation_query = f"""
                    INSERT INTO grupo_estrategias 
                    (grupo_id, estrategia_id, activo)
                    VALUES ({grupo_bd_id}, {estrategia_id}, 1)
                """
                await self.mcp.execute_sql(insert_relation_query)
                logger.info(f" Relación grupo-estrategia creada (grupo_id={grupo_bd_id}, estrategia_id={estrategia_id})")
                self.stats["relaciones_bd_creadas"] += 1
            else:
                logger.debug(f"Relación grupo-estrategia ya existe")
            
            return grupo_bd_id
            
        except Exception as e:
            logger.error(f"Error registrando grupo en BD: {str(e)}")
            import traceback
            logger.error(traceback.format_exc())
            return None
    
    async def create_subscriber_grupo_relation(
        self,
        subscriber_id: int,
        grupo_bd_id: int
    ) -> bool:
        """Crear relación subscriber-grupo en BD interna"""
        try:
            # Verificar si ya existe la relación
            check_query = f"""
                SELECT id FROM subscriber_grupos
                WHERE subscriber_id = {subscriber_id} AND grupo_id = {grupo_bd_id}
            """
            existing = await self.mcp.execute_sql(check_query)
            
            if existing:
                logger.debug(f"Relación subscriber-grupo ya existe")
                return True
            
            # Crear relación
            insert_query = f"""
                INSERT INTO subscriber_grupos (subscriber_id, grupo_id)
                VALUES ({subscriber_id}, {grupo_bd_id})
            """
            await self.mcp.execute_sql(insert_query)
            logger.info(f" Relación subscriber-grupo creada (subscriber_id={subscriber_id}, grupo_id={grupo_bd_id})")
            return True
            
        except Exception as e:
            logger.error(f"Error creando relación subscriber-grupo: {str(e)}")
            return False
    
    async def initialize_subscriber_in_strategy(
        self,
        subscriber_id: int,
        estrategia_id: int
    ) -> bool:
        """
        Inicializar suscriptor en la estrategia si no existe
        
        Returns:
            True si se creó o ya existía la relación
        """
        try:
            # Verificar si el suscriptor ya está en la estrategia
            check_query = f"""
                SELECT id, estado_estrategia_id, paso_actual
                FROM subscriber_estrategias
                WHERE subscriber_id = {subscriber_id} 
                  AND estrategia_id = {estrategia_id}
            """
            existing = await self.mcp.execute_sql(check_query)
            
            if existing:
                logger.debug(
                    f"Suscriptor {subscriber_id} ya está en estrategia {estrategia_id}"
                )
                return True
            
            # Obtener estado 'nuevo'
            estado_nuevo_id = await self.get_estado_id('nuevo')
            if not estado_nuevo_id:
                logger.error("No se pudo obtener el estado 'nuevo'")
                return False
            
            # Crear relación subscriber-estrategia
            insert_query = f"""
                INSERT INTO subscriber_estrategias
                (subscriber_id, estrategia_id, estado_estrategia_id, paso_actual)
                VALUES ({subscriber_id}, {estrategia_id}, {estado_nuevo_id}, 0)
            """
            await self.mcp.execute_sql(insert_query)
            
            logger.info(
                f" Suscriptor {subscriber_id} inicializado en estrategia {estrategia_id}"
            )
            self.stats["suscriptores_iniciados_estrategia"] += 1
            return True
            
        except Exception as e:
            logger.error(f"Error inicializando suscriptor en estrategia: {str(e)}")
            return False
    
    async def create_individual_group(
        self, 
        subscriber_id: int, 
        subscriber_email: str,
        original_group_info: Dict
    ) -> Optional[Dict]:
        """
        Crear un grupo individual para un suscriptor
        
        Returns:
            Dict con 'mailrelay_id' y 'bd_id' del nuevo grupo, o None si falla
        """
        try:
            # Nombre del grupo individual
            group_name = f"User_{subscriber_id}_Individual"
            
            # Verificar si ya existe en Mailrelay
            check_mailrelay = await self.mcp.mailrelay_get_groups(
                per_page=1000,
                q_name_eq=group_name
            )
            
            if check_mailrelay.get("success") and check_mailrelay.get("data"):
                existing_group = check_mailrelay["data"][0]
                mailrelay_group_id = existing_group["id"]
                logger.info(f"Grupo individual ya existe en Mailrelay: {group_name} (ID: {mailrelay_group_id})")
                
                # Registrar en BD si no está
                bd_group_id = await self.register_group_in_bd(
                    mailrelay_group_id=mailrelay_group_id,
                    group_name=group_name,
                    description=existing_group.get("description", ""),
                    estrategia_id=original_group_info['estrategia_id']
                )
                
                if bd_group_id:
                    return {
                        "mailrelay_id": mailrelay_group_id,
                        "bd_id": bd_group_id
                    }
                return None
            
            # Descripción con contexto
            description = (
                f"Grupo individual para {subscriber_email}. "
                f"Origen: {original_group_info['nombre']}, "
                f"Estrategia: S{original_group_info['estrategia_id']}"
            )
            
            # Crear grupo en Mailrelay
            result = await self.mcp.mailrelay_create_group(
                name=group_name,
                description=description
            )
            
            if not result.get("success"):
                logger.error(f"Error creando grupo en Mailrelay: {result.get('error')}")
                return None
            
            mailrelay_group_id = result["data"]["id"]
            logger.info(
                f" Grupo creado en Mailrelay: {group_name} (ID: {mailrelay_group_id})"
            )
            
            # Registrar en BD interna y crear relación con estrategia
            bd_group_id = await self.register_group_in_bd(
                mailrelay_group_id=mailrelay_group_id,
                group_name=group_name,
                description=description,
                estrategia_id=original_group_info['estrategia_id']
            )
            
            if not bd_group_id:
                logger.error(f"Error registrando grupo en BD")
                return None
            
            return {
                "mailrelay_id": mailrelay_group_id,
                "bd_id": bd_group_id
            }
                
        except Exception as e:
            logger.error(f"Excepción creando grupo individual: {str(e)}")
            return None
    
    async def move_subscriber_to_individual_group(
        self, 
        subscriber_id: int,
        subscriber_mailrelay_id: int,
        new_group_ids: Dict,
        estrategia_id: int,
        keep_original_groups: bool = True
    ) -> bool:
        """
        Mover suscriptor a su grupo individual y configurar en BD
        
        Args:
            new_group_ids: Dict con 'mailrelay_id' y 'bd_id'
            keep_original_groups: Si True, mantiene los grupos originales
        """
        try:
            # 1. Obtener grupos actuales del suscriptor en Mailrelay
            subscriber_data = await self.mcp.mailrelay_get_subscriber_by_id(
                subscriber_mailrelay_id
            )
            
            if not subscriber_data.get("success"):
                logger.error(f"No se pudo obtener suscriptor {subscriber_mailrelay_id}")
                return False
            
            current_groups = subscriber_data.get("data", {}).get("groups", [])
            current_group_ids = [g["id"] for g in current_groups]
            
            # Verificar si ya está en el grupo individual
            if new_group_ids['mailrelay_id'] in current_group_ids:
                logger.debug(f"Suscriptor ya está en grupo individual")
            else:
                # 2. Nuevos grupos en Mailrelay
                if keep_original_groups:
                    mailrelay_group_ids = current_group_ids + [new_group_ids['mailrelay_id']]
                else:
                    mailrelay_group_ids = [new_group_ids['mailrelay_id']]
                
                # 3. Actualizar suscriptor en Mailrelay
                update_result = await self.mcp.mailrelay_update_subscriber(
                    subscriber_mailrelay_id,
                    group_ids=mailrelay_group_ids
                )
                
                if not update_result.get("success"):
                    logger.error(f"Error actualizando suscriptor en Mailrelay: {update_result.get('error')}")
                    return False
                
                logger.info(f" Suscriptor agregado a grupo individual en Mailrelay")
            
            # 4. Crear relación subscriber-grupo en BD interna
            if not await self.create_subscriber_grupo_relation(
                subscriber_id=subscriber_id,
                grupo_bd_id=new_group_ids['bd_id']
            ):
                return False
            
            # 5. Inicializar suscriptor en la estrategia
            if not await self.initialize_subscriber_in_strategy(
                subscriber_id=subscriber_id,
                estrategia_id=estrategia_id
            ):
                return False
            
            logger.info(f" Suscriptor {subscriber_id} configurado completamente")
            return True
                
        except Exception as e:
            logger.error(f"Excepción moviendo suscriptor: {str(e)}")
            return False
    
    async def process_masterclass_group(self, group: Dict) -> int:
        """
        Procesar un grupo de masterclass
        
        Returns:
            Número de suscriptores procesados exitosamente
        """
        group_name = group["name"]
        group_id = group["id"]
        
        # Parsear nombre del grupo
        group_info = self.parse_group_name(group_name)
        if not group_info:
            return 0
        
        logger.info(f"\n{'='*60}")
        logger.info(f" Procesando: {group_name}")
        logger.info(f" Mailrelay ID: {group_id}")
        logger.info(f" Estrategia: S{group_info['estrategia_id']}")
        logger.info(f"{'='*60}")
        
        try:
            # Verificar que la estrategia existe
            estrategia_check = await self.mcp.execute_sql(
                f"SELECT id, nombre FROM estrategias WHERE id = {group_info['estrategia_id']}"
            )
            
            if not estrategia_check:
                logger.error(f" Estrategia {group_info['estrategia_id']} no existe en BD")
                return 0
            
            # Obtener suscriptores del grupo
            subscribers_response = await self.mcp.mailrelay_get_subscribers(
                page=1,
                per_page=1000,
                q_by_status="active",
                q_groups_id_eq_any=[group_id]
            )
            
            if not subscribers_response.get("success"):
                logger.error(f"Error obteniendo suscriptores del grupo")
                return 0
            
            subscribers = subscribers_response.get("data", [])
            
            if not subscribers:
                logger.info(f"No hay suscriptores activos en el grupo")
                return 0
            
            logger.info(f"👥 {len(subscribers)} suscriptores activos encontrados")
            
            # Procesar cada suscriptor
            success_count = 0
            for idx, sub in enumerate(subscribers, 1):
                subscriber_email = sub["email"]
                subscriber_mailrelay_id = sub["id"]
                
                logger.info(f"\n--- [{idx}/{len(subscribers)}] {subscriber_email} ---")
                
                # Obtener subscriber_id interno
                query = f"SELECT id FROM subscribers WHERE mailrelay_subscriber_id = {subscriber_mailrelay_id}"
                internal_sub = await self.mcp.execute_sql(query)
                
                if not internal_sub:
                    logger.warning(f" No encontrado en BD interna, omitiendo")
                    self.stats["errores"] += 1
                    continue
                
                subscriber_id = internal_sub[0]["id"] if isinstance(internal_sub, list) else internal_sub["id"]
                
                # Crear grupo individual
                new_group_ids = await self.create_individual_group(
                    subscriber_id=subscriber_id,
                    subscriber_email=subscriber_email,
                    original_group_info=group_info
                )
                
                if new_group_ids:
                    # Configurar suscriptor completamente
                    success = await self.move_subscriber_to_individual_group(
                        subscriber_id=subscriber_id,
                        subscriber_mailrelay_id=subscriber_mailrelay_id,
                        new_group_ids=new_group_ids,
                        estrategia_id=group_info['estrategia_id'],
                        keep_original_groups=True
                    )
                    
                    if success:
                        self.stats["suscriptores_movidos"] += 1
                        self.stats["grupos_individuales_creados"] += 1
                        success_count += 1
                    else:
                        self.stats["errores"] += 1
                else:
                    self.stats["errores"] += 1
            
            self.stats["grupos_procesados"] += 1
            return success_count
            
        except Exception as e:
            logger.error(f"Error procesando grupo {group_name}: {str(e)}")
            self.stats["errores"] += 1
            return 0
    
    async def process_all_masterclass_groups(self) -> Dict:
        """
        Procesar todos los grupos de masterclass
        
        Returns:
            Dict con estadísticas del proceso
        """
        logger.info("="*60)
        logger.info(" PROCESANDO GRUPOS INDIVIDUALES")
        logger.info("="*60)
        
        try:
            # Obtener todos los grupos de Mailrelay
            groups_response = await self.mcp.mailrelay_get_groups(per_page=1000)
            
            if not groups_response.get("success"):
                logger.error("❌ Error obteniendo grupos de Mailrelay")
                return self.stats
            
            all_groups = groups_response.get("data", [])
            logger.info(f" Total de grupos en Mailrelay: {len(all_groups)}")
            
            # Filtrar grupos que coincidan con el patrón
            masterclass_groups = []
            for group in all_groups:
                parsed = self.parse_group_name(group["name"])
                if parsed:
                    masterclass_groups.append(group)
                    logger.debug(f"  ✓ {group['name']} → Estrategia S{parsed['estrategia_id']}")
            
            if not masterclass_groups:
                logger.info(" No se encontraron grupos con el patrón")
                return self.stats
            
            logger.info(f"\n🎯 Grupos de Masterclass encontrados: {len(masterclass_groups)}")
            
            # Procesar cada grupo
            for group in masterclass_groups:
                await self.process_masterclass_group(group)
            
            # Mostrar estadísticas finales
            logger.info("\n" + "="*60)
            logger.info(" RESUMEN")
            logger.info("="*60)
            logger.info(f" Grupos procesados: {self.stats['grupos_procesados']}")
            logger.info(f" Grupos individuales creados: {self.stats['grupos_individuales_creados']}")
            logger.info(f" Relaciones BD creadas: {self.stats['relaciones_bd_creadas']}")
            logger.info(f" Suscriptores configurados: {self.stats['suscriptores_movidos']}")
            logger.info(f" Iniciados en estrategia: {self.stats['suscriptores_iniciados_estrategia']}")
            logger.info(f" Errores: {self.stats['errores']}")
            logger.info("="*60)
            
            return self.stats
            
        except Exception as e:
            logger.error(f" Error en proceso principal: {str(e)}")
            import traceback
            logger.error(traceback.format_exc())
            return self.stats
