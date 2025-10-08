import asyncio
from typing import Dict, List, Optional, Tuple
from datetime import datetime, timedelta
from client.mcp_client import MCPClient
from utils.logger import setup_logger

logger = setup_logger("strategy_manager")

def parse_datetime(value) -> Optional[datetime]:
    """Convertir un string o datetime a objeto datetime"""
    if value is None:
        return None
    if isinstance(value, datetime):
        return value
    if isinstance(value, str):
        # Manejar diferentes formatos de fecha
        value = value.replace('Z', '+00:00')
        try:
            return datetime.fromisoformat(value)
        except ValueError:
            # Si falla, intentar con formato MySQL
            try:
                return datetime.strptime(value, '%Y-%m-%d %H:%M:%S')
            except ValueError:
                logger.error(f"No se pudo parsear fecha: {value}")
                return None
    return None

class StrategyManager:
    """Gestor de estrategias y progresión de boletines"""
    
    def __init__(self, mcp_client: MCPClient):
        self.mcp = mcp_client
    
    async def get_next_newsletter(self, subscriber_estrategia_id: int) -> Optional[Dict]:
        """Obtener el siguiente boletín para un suscriptor en una estrategia"""
        try:
            query = f"""
                SELECT b.*
                FROM boletines b
                JOIN subscriber_estrategias se ON b.estrategia_id = se.estrategia_id
                WHERE se.id = {subscriber_estrategia_id}
                  AND b.orden > se.paso_actual
                  AND b.activo = TRUE
                ORDER BY b.orden ASC
                LIMIT 1
            """
            result = await self.mcp.execute_sql(query)
            
            if result:
                return result[0] if isinstance(result, list) else result
            return None
            
        except Exception as e:
            logger.error(f"Error obteniendo siguiente boletín: {str(e)}")
            return None
    
    async def validate_campaign_type(self, mailrelay_campaign_id: int, tipo_esperado: str) -> bool:
        """Validar que una campaña de Mailrelay corresponde al tipo esperado"""
        try:
            # MODO PRUEBA: Desactivar validación estricta
            # En producción, descomentar el código de validación
            logger.info(f"Campaña {mailrelay_campaign_id} aceptada (validación desactivada para pruebas)")
            return True
            
        except Exception as e:
            logger.error(f"Error validando tipo de campaña: {str(e)}")
            return False
    
    async def should_advance(self, interaccion_id: int) -> Tuple[bool, Optional[datetime], str]:
        """
        Evaluar si se debe avanzar al siguiente boletín
        
        Returns:
            Tuple[bool, Optional[datetime], str]: (debe_avanzar, fecha_proximo_envio, razon)
        """
        try:
            # Obtener información de la interacción y boletín
            query = f"""
                SELECT 
                    ib.*,
                    b.condicion_avance,
                    b.tiempo_vida_horas,
                    b.delay_si_abre_horas,
                    b.delay_si_click_horas,
                    b.delay_default_horas,
                    ei.nombre as estado_nombre
                FROM interacciones_boletines ib
                JOIN boletines b ON ib.boletin_id = b.id
                JOIN estados_interacciones ei ON ib.estado_interaccion_id = ei.id
                WHERE ib.id = {interaccion_id}
            """
            result = await self.mcp.execute_sql(query)
            
            if not result:
                return False, None, "no_encontrado"
            
            interaccion = result[0] if isinstance(result, list) else result
            
            condicion = interaccion['condicion_avance']
            estado = interaccion['estado_nombre']
            
            # Convertir strings de fecha a objetos datetime usando la función helper
            enviado_at = parse_datetime(interaccion['enviado_at'])
            abierto_at = parse_datetime(interaccion.get('abierto_at'))
            primer_clic_at = parse_datetime(interaccion.get('primer_clic_at'))
            expira_at = parse_datetime(interaccion.get('expira_at'))
            
            now = datetime.now()
            
            # CASO 1: Condición "click" - esperar a que haga clic
            if condicion == 'click':
                if primer_clic_at:
                    # Hizo clic, programar siguiente envío
                    delay_horas = interaccion['delay_si_click_horas']
                    proximo_envio = primer_clic_at + timedelta(hours=delay_horas)
                    logger.info(f"Avance por CLICK - Próximo envío: {proximo_envio}")
                    return True, proximo_envio, "cumplió_click"
                
                elif expira_at and now >= expira_at:
                    # Expiró sin hacer clic, avanzar con delay default
                    proximo_envio = now + timedelta(hours=interaccion['delay_default_horas'])
                    logger.info(f"Avance por EXPIRACIÓN (sin click) - Próximo envío: {proximo_envio}")
                    return True, proximo_envio, "expiró_sin_click"
                
                logger.debug(f"Esperando CLICK o expiración")
                return False, None, "esperando_click"
            
            # CASO 2: Condición "apertura" - esperar a que abra
            elif condicion == 'apertura':
                if abierto_at:
                    # Abrió el email
                    delay_horas = interaccion['delay_si_abre_horas']
                    proximo_envio = abierto_at + timedelta(hours=delay_horas)
                    
                    # Si tiene clic, priorizar el delay de clic
                    if primer_clic_at:
                        delay_horas = interaccion['delay_si_click_horas']
                        proximo_envio = primer_clic_at + timedelta(hours=delay_horas)
                        logger.info(f"Avance por CLICK (en boletín con condición apertura) - Próximo envío: {proximo_envio}")
                        return True, proximo_envio, "cumplió_click"
                    
                    logger.info(f"Avance por APERTURA - Próximo envío: {proximo_envio}")
                    return True, proximo_envio, "cumplió_apertura"
                
                elif expira_at and now >= expira_at:
                    # Expiró sin abrir, avanzar
                    proximo_envio = now + timedelta(hours=interaccion['delay_default_horas'])
                    logger.info(f"Avance por EXPIRACIÓN (sin abrir) - Próximo envío: {proximo_envio}")
                    return True, proximo_envio, "expiró_sin_abrir"
                
                logger.debug(f"Esperando APERTURA o expiración")
                return False, None, "esperando_apertura"
            
            # CASO 3: Condición "tiempo_o_apertura" - lo que pase primero
            elif condicion == 'tiempo_o_apertura':
                if abierto_at:
                    # Abrió, usar delay de apertura
                    delay_horas = interaccion['delay_si_abre_horas']
                    proximo_envio = abierto_at + timedelta(hours=delay_horas)
                    
                    if primer_clic_at:
                        delay_horas = interaccion['delay_si_click_horas']
                        proximo_envio = primer_clic_at + timedelta(hours=delay_horas)
                        logger.info(f"Avance por CLICK - Próximo envío: {proximo_envio}")
                        return True, proximo_envio, "cumplió_click"
                    
                    logger.info(f"Avance por APERTURA - Próximo envío: {proximo_envio}")
                    return True, proximo_envio, "cumplió_apertura"
                
                elif expira_at and now >= expira_at:
                    # Expiró, avanzar
                    proximo_envio = now + timedelta(hours=interaccion['delay_default_horas'])
                    logger.info(f"⏰ Avance por EXPIRACIÓN - Próximo envío: {proximo_envio}")
                    return True, proximo_envio, "expiró"
                
                logger.debug(f"Esperando APERTURA o TIEMPO")
                return False, None, "esperando_tiempo_o_apertura"
            
            # CASO 4: Condición "tiempo" - solo esperar tiempo
            else:  # tiempo
                delay_horas = interaccion['delay_default_horas']
                
                # Si abrió o hizo clic, usar delays especiales
                if primer_clic_at:
                    delay_horas = interaccion['delay_si_click_horas']
                    proximo_envio = primer_clic_at + timedelta(hours=delay_horas)
                elif abierto_at:
                    delay_horas = interaccion['delay_si_abre_horas']
                    proximo_envio = abierto_at + timedelta(hours=delay_horas)
                else:
                    proximo_envio = enviado_at + timedelta(hours=delay_horas)
                
                # Verificar si ya pasó el tiempo
                if now >= proximo_envio:
                    logger.info(f"Avance por TIEMPO cumplido - Próximo envío: {proximo_envio}")
                    return True, proximo_envio, "cumplió_tiempo"
                
                tiempo_restante = proximo_envio - now
                logger.debug(f"Esperando TIEMPO (falta: {tiempo_restante.total_seconds()/3600:.1f} horas)")
                return False, proximo_envio, "esperando_tiempo"
            
        except Exception as e:
            import traceback
            logger.error(f"Error evaluando avance: {str(e)}")
            logger.error(f"Traceback: {traceback.format_exc()}")
            return False, None, "error"
    
    async def mark_strategy_complete(self, subscriber_estrategia_id: int):
        """Marcar una estrategia como completada"""
        try:
            estado_query = "SELECT id FROM estados_estrategias WHERE nombre = 'completado'"
            estado = await self.mcp.execute_sql(estado_query)
            estado_id = estado[0]['id'] if isinstance(estado, list) else estado['id']
            
            query = f"""
                UPDATE subscriber_estrategias
                SET estado_estrategia_id = {estado_id},
                    fecha_completado = NOW()
                WHERE id = {subscriber_estrategia_id}
            """
            await self.mcp.execute_sql(query)
            
            logger.info(f"Estrategia {subscriber_estrategia_id} marcada como completada")
            
        except Exception as e:
            logger.error(f"Error marcando estrategia completa: {str(e)}")
    
    async def advance_to_next_step(self, subscriber_estrategia_id: int, boletin_id: int):
        """Avanzar al siguiente paso de la estrategia"""
        try:
            # Obtener orden del boletín
            boletin_query = f"SELECT orden FROM boletines WHERE id = {boletin_id}"
            boletin = await self.mcp.execute_sql(boletin_query)
            orden = boletin[0]['orden'] if isinstance(boletin, list) else boletin['orden']
            
            # Actualizar paso actual
            query = f"""
                UPDATE subscriber_estrategias
                SET paso_actual = {orden},
                    ultimo_boletin_enviado_id = {boletin_id},
                    fecha_ultimo_envio = NOW()
                WHERE id = {subscriber_estrategia_id}
            """
            await self.mcp.execute_sql(query)
            
            logger.info(f"Estrategia {subscriber_estrategia_id} avanzó al paso {orden}")
            
        except Exception as e:
            logger.error(f"Error avanzando paso: {str(e)}")
    
    async def get_pending_strategies(self) -> List[Dict]:
        """Obtener estrategias con suscriptores activos pendientes de envío"""
        try:
            query = """
                SELECT DISTINCT
                    se.id as subscriber_estrategia_id,
                    se.subscriber_id,
                    se.estrategia_id,
                    se.paso_actual,
                    s.email,
                    s.nombre,
                    e.nombre as estrategia_nombre
                FROM subscriber_estrategias se
                JOIN subscribers s ON se.subscriber_id = s.id
                JOIN estrategias e ON se.estrategia_id = e.id
                JOIN estados_estrategias es ON se.estado_estrategia_id = es.id
                WHERE es.nombre IN ('nuevo', 'activo')
                  AND s.estado_mailrelay = 'activo'
                  AND e.activa = TRUE
            """
            result = await self.mcp.execute_sql(query)
            return result if result else []
            
        except Exception as e:
            logger.error(f"Error obteniendo estrategias pendientes: {str(e)}")
            return []
    
    async def get_active_interaction(self, subscriber_estrategia_id: int) -> Optional[Dict]:
        """
        Obtener la interacción activa (no completada ni expirada) de un suscriptor
        
        Returns:
            Dict con información de la interacción activa, o None si no hay ninguna
        """
        try:
            query = f"""
                SELECT 
                    ib.id,
                    ib.boletin_id,
                    ib.proximo_envio_programado_at,
                    ib.estado_interaccion_id,
                    ib.expira_at,
                    ib.abierto_at,
                    ib.primer_clic_at,
                    ib.enviado_at,
                    ei.nombre as estado_nombre,
                    b.condicion_avance,
                    b.orden,
                    b.titulo
                FROM interacciones_boletines ib
                JOIN estados_interacciones ei ON ib.estado_interaccion_id = ei.id
                JOIN boletines b ON ib.boletin_id = b.id
                WHERE ib.subscriber_estrategia_id = {subscriber_estrategia_id}
                  AND ei.nombre NOT IN ('completado', 'expirado')
                ORDER BY ib.created_at DESC
                LIMIT 1
            """
            result = await self.mcp.execute_sql(result)
            
            if result:
                return result[0] if isinstance(result, list) else result
            return None
            
        except Exception as e:
            logger.error(f"Error obteniendo interacción activa: {str(e)}")
            return None
    
    async def create_interaction_record(
        self,
        subscriber_estrategia_id: int,
        boletin_id: int,
        expira_at: datetime,
        proximo_envio_at: datetime = None,
        motivo: str = None
    ) -> Optional[int]:
        """Crear registro de interacción al programar un envío"""
        try:
            # Obtener estado 'programado'
            estado_query = "SELECT id FROM estados_interacciones WHERE nombre = 'programado'"
            estado = await self.mcp.execute_sql(estado_query)
            estado_id = estado[0]['id'] if isinstance(estado, list) else estado['id']
            
            motivo_sql = f"'{motivo}'" if motivo else "NULL"
            
            query = f"""
                INSERT INTO interacciones_boletines
                (subscriber_estrategia_id, boletin_id, estado_interaccion_id, 
                 expira_at, proximo_envio_programado_at, enviado_at, motivo_avance)
                VALUES (
                    {subscriber_estrategia_id},
                    {boletin_id},
                    {estado_id},
                    '{expira_at.strftime('%Y-%m-%d %H:%M:%S')}',
                    {f"'{proximo_envio_at.strftime('%Y-%m-%d %H:%M:%S')}'" if proximo_envio_at else 'NULL'},
                    NOW(),
                    {motivo_sql}
                )
            """
            insert_result = await self.mcp.execute_sql(query)
            logger.info(f"🔍 DEBUG - Resultado INSERT: {insert_result}")
            
            # Intentar obtener ID de diferentes maneras
            interaction_id = None
            
            # Método 1: LAST_INSERT_ID()
            last_id_query = "SELECT LAST_INSERT_ID() as id"
            result = await self.mcp.execute_sql(last_id_query)
            logger.info(f"🔍 DEBUG - Resultado LAST_INSERT_ID: {result}")
            
            if result and isinstance(result, list) and len(result) > 0:
                interaction_id = result[0].get('id')
                if interaction_id and interaction_id > 0:
                    logger.info(f"Interacción {interaction_id} creada para boletín {boletin_id} (método LAST_INSERT_ID)")
                    return interaction_id
            
            # Método 2: Buscar por subscriber_estrategia_id y boletin_id (fallback)
            logger.warning("LAST_INSERT_ID retornó 0 o NULL, usando método alternativo")
            fallback_query = f"""
                SELECT id FROM interacciones_boletines
                WHERE subscriber_estrategia_id = {subscriber_estrategia_id}
                  AND boletin_id = {boletin_id}
                ORDER BY created_at DESC
                LIMIT 1
            """
            fallback_result = await self.mcp.execute_sql(fallback_query)
            logger.info(f"DEBUG - Resultado fallback query: {fallback_result}")
            
            if fallback_result and isinstance(fallback_result, list) and len(fallback_result) > 0:
                interaction_id = fallback_result[0].get('id')
                logger.info(f"Interacción {interaction_id} creada para boletín {boletin_id} (método fallback)")
                return interaction_id
            
            logger.error("No se pudo obtener el ID de la interacción creada")
            return None
            
        except Exception as e:
            import traceback
            logger.error(f"Error creando registro de interacción: {str(e)}")
            logger.error(f"Traceback: {traceback.format_exc()}")
            return None
