import os
import asyncio
from typing import Optional, Dict, Any, List
from contextlib import AsyncExitStack
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from dotenv import load_dotenv
from utils.logger import setup_logger

load_dotenv()
logger = setup_logger("mcp_client")

class MCPClient:
    """Cliente unificado para conectar a ambos servidores MCP"""
    
    def __init__(self):
        self.mysql_session: Optional[ClientSession] = None
        self.mailrelay_session: Optional[ClientSession] = None
        self.exit_stack = AsyncExitStack()
        
    async def connect(self, mysql_script: str, mailrelay_script: str):
        """Conectar a ambos servidores MCP"""
        
        logger.info("Conectando a servidores MCP...")
        
        # Conectar a MySQL MCP
        await self._connect_mysql(mysql_script)
        
        # Conectar a Mailrelay MCP
        await self._connect_mailrelay(mailrelay_script)
        
        logger.info("Conexión exitosa a ambos servidores MCP")
    
    async def _connect_mysql(self, script_path: str):
        """Conectar al servidor MCP de MySQL"""
        try:
            server_params = StdioServerParameters(
                command="python",
                args=[script_path],
                env=None
            )
            
            stdio_transport = await self.exit_stack.enter_async_context(
                stdio_client(server_params)
            )
            stdio, write = stdio_transport
            self.mysql_session = await self.exit_stack.enter_async_context(
                ClientSession(stdio, write)
            )
            
            result = await self.mysql_session.initialize()
            logger.info(f"MySQL MCP conectado: {result.serverInfo.name}")
            
            # Listar herramientas disponibles
            tools = await self.mysql_session.list_tools()
            logger.info(f"Herramientas MySQL: {[t.name for t in tools.tools]}")
            
        except Exception as e:
            logger.error(f"Error conectando a MySQL MCP: {str(e)}")
            raise
    
    async def _connect_mailrelay(self, script_path: str):
        """Conectar al servidor MCP de Mailrelay"""
        try:
            server_params = StdioServerParameters(
                command="python",
                args=[script_path],
                env=None
            )
            
            stdio_transport = await self.exit_stack.enter_async_context(
                stdio_client(server_params)
            )
            stdio, write = stdio_transport
            self.mailrelay_session = await self.exit_stack.enter_async_context(
                ClientSession(stdio, write)
            )
            
            result = await self.mailrelay_session.initialize()
            logger.info(f"Mailrelay MCP conectado: {result.serverInfo.name}")
            
            # Listar herramientas disponibles
            tools = await self.mailrelay_session.list_tools()
            logger.info(f"Herramientas Mailrelay: {[t.name for t in tools.tools]}")
            
        except Exception as e:
            logger.error(f"Error conectando a Mailrelay MCP: {str(e)}")
            raise
    
    # ==========================================
    # MÉTODOS PARA MySQL
    # ==========================================
    
    async def execute_sql(self, query: str) -> Any:
        """Ejecutar consulta SQL"""
        if not self.mysql_session:
            raise RuntimeError("MySQL MCP no está conectado")
        
        result = await self.mysql_session.call_tool(
            "execute_sql",
            {"query": query}
        )
        return self._parse_tool_result(result)
    
    async def get_subscribers(self, limit: int = 100, estado: str = None, with_groups: bool = False) -> List[Dict]:
        """Obtener suscriptores de la BD interna"""
        if not self.mysql_session:
            raise RuntimeError("MySQL MCP no está conectado")
        
        result = await self.mysql_session.call_tool(
            "get_subscribers",
            {
                "limit": limit,
                "estado": estado,
                "with_groups": with_groups
            }
        )
        return self._parse_tool_result(result)
    
    async def get_estrategias(self, activas_only: bool = True, with_boletines: bool = False) -> List[Dict]:
        """Obtener estrategias"""
        if not self.mysql_session:
            raise RuntimeError("MySQL MCP no está conectado")
        
        result = await self.mysql_session.call_tool(
            "get_estrategias",
            {
                "activas_only": activas_only,
                "with_boletines": with_boletines
            }
        )
        return self._parse_tool_result(result)
    
    async def get_estadisticas(self, days_back: int = 30) -> Dict:
        """Obtener estadísticas"""
        if not self.mysql_session:
            raise RuntimeError("MySQL MCP no está conectado")
        
        result = await self.mysql_session.call_tool(
            "get_estadisticas",
            {"days_back": days_back}
        )
        return self._parse_tool_result(result)
    
    # ==========================================
    # MÉTODOS PARA Mailrelay
    # ==========================================
    
    async def mailrelay_get_subscribers(
        self,
        page: int = 1,
        per_page: int = 100,
        **filters
    ) -> Dict:
        """Obtener suscriptores de Mailrelay con filtros"""
        if not self.mailrelay_session:
            raise RuntimeError("Mailrelay MCP no está conectado")
        
        params = {
            "page": page,
            "per_page": per_page,
            **filters
        }
        
        result = await self.mailrelay_session.call_tool(
            "get_subscribers",
            params
        )
        return self._parse_tool_result(result)
    
    async def mailrelay_get_subscriber_by_id(self, subscriber_id: int) -> Dict:
        """Obtener un suscriptor específico"""
        if not self.mailrelay_session:
            raise RuntimeError("Mailrelay MCP no está conectado")
        
        result = await self.mailrelay_session.call_tool(
            "get_subscriber_by_id",
            {"subscriber_id": subscriber_id}
        )
        return self._parse_tool_result(result)
    
    async def mailrelay_get_groups(self, page: int = 1, per_page: int = 100) -> Dict:
        """Obtener grupos de Mailrelay"""
        if not self.mailrelay_session:
            raise RuntimeError("Mailrelay MCP no está conectado")
        
        result = await self.mailrelay_session.call_tool(
            "get_groups",
            {"page": page, "per_page": per_page}
        )
        return self._parse_tool_result(result)
    
    async def mailrelay_create_group(self, name: str, description: str = "") -> Dict:
        """Crear un nuevo grupo en Mailrelay"""
        if not self.mailrelay_session:
            raise RuntimeError("Mailrelay MCP no está conectado")
        
        result = await self.mailrelay_session.call_tool(
            "create_group",
            {"name": name, "description": description}
        )
        return self._parse_tool_result(result)
    
    async def mailrelay_add_subscriber_to_group(self, subscriber_id: int, group_id: int) -> Dict:
        """Agregar un suscriptor a un grupo en Mailrelay"""
        if not self.mailrelay_session:
            raise RuntimeError("Mailrelay MCP no está conectado")
        
        result = await self.mailrelay_session.call_tool(
            "add_subscriber_to_group",
            {"subscriber_id": subscriber_id, "group_id": group_id}
        )
        return self._parse_tool_result(result)
    
    async def mailrelay_get_campaign_by_id(self, campaign_id: int) -> Dict:
        """Obtener campaña por ID"""
        if not self.mailrelay_session:
            raise RuntimeError("Mailrelay MCP no está conectado")
        
        result = await self.mailrelay_session.call_tool(
            "get_campaign_by_id",
            {"campaign_id": campaign_id}
        )
        return self._parse_tool_result(result)
    
    async def mailrelay_send_campaign(
        self,
        campaign_id: int,
        target: str,
        group_ids: List[int] = None,
        segment_id: int = None,
        scheduled_at: str = None
    ) -> Dict:
        """Enviar campaña"""
        if not self.mailrelay_session:
            raise RuntimeError("Mailrelay MCP no está conectado")
        
        params = {
            "campaign_id": campaign_id,
            "target": target
        }
        if group_ids:
            params["group_ids"] = group_ids
        if segment_id:
            params["segment_id"] = segment_id
        if scheduled_at:
            params["scheduled_at"] = scheduled_at
        
        result = await self.mailrelay_session.call_tool(
            "send_campaign",
            params
        )
        return self._parse_tool_result(result)
    
    async def mailrelay_get_sent_campaign_by_id(self, campaign_id: int) -> Dict:
        """Obtener campaña enviada"""
        if not self.mailrelay_session:
            raise RuntimeError("Mailrelay MCP no está conectado")
        
        result = await self.mailrelay_session.call_tool(
            "get_sent_campaign_by_id",
            {"campaign_id": campaign_id}
        )
        return self._parse_tool_result(result)
    
    async def mailrelay_get_sent_campaign_emails(self, campaign_id: int, **params) -> Dict:
        """Obtener emails enviados de una campaña"""
        if not self.mailrelay_session:
            raise RuntimeError("Mailrelay MCP no está conectado")
        
        result = await self.mailrelay_session.call_tool(
            "get_sent_campaign_emails",
            {"campaign_id": campaign_id, **params}
        )
        return self._parse_tool_result(result)
    
    async def mailrelay_get_sent_campaign_clicks(self, campaign_id: int, **params) -> Dict:
        """Obtener clics de una campaña"""
        if not self.mailrelay_session:
            raise RuntimeError("Mailrelay MCP no está conectado")
        
        result = await self.mailrelay_session.call_tool(
            "get_sent_campaign_clicks",
            {"campaign_id": campaign_id, **params}
        )
        return self._parse_tool_result(result)
    
    async def mailrelay_get_sent_campaign_impressions(self, campaign_id: int, **params) -> Dict:
        """Obtener impresiones de una campaña"""
        if not self.mailrelay_session:
            raise RuntimeError("Mailrelay MCP no está conectado")
        
        result = await self.mailrelay_session.call_tool(
            "get_sent_campaign_impressions",
            {"campaign_id": campaign_id, **params}
        )
        return self._parse_tool_result(result)
    
    async def mailrelay_get_sent_campaign_unsubscribe_events(self, campaign_id: int, **params) -> Dict:
        """Obtener eventos de desuscripción"""
        if not self.mailrelay_session:
            raise RuntimeError("Mailrelay MCP no está conectado")
        
        result = await self.mailrelay_session.call_tool(
            "get_sent_campaign_unsubscribe_events",
            {"campaign_id": campaign_id, **params}
        )
        return self._parse_tool_result(result)
    
    async def mailrelay_update_subscriber(
        self,
        subscriber_id: int,
        group_ids: List[int] = None,
        **other_fields
    ) -> Dict:
        """Actualizar un suscriptor en Mailrelay"""
        if not self.mailrelay_session:
            raise RuntimeError("Mailrelay MCP no está conectado")
        
        params = {"subscriber_id": subscriber_id}
        if group_ids is not None:
            params["group_ids"] = group_ids
        params.update(other_fields)
        
        result = await self.mailrelay_session.call_tool(
            "update_subscriber",
            params
        )
        return self._parse_tool_result(result)
    
    # ==========================================
    # UTILIDADES
    # ==========================================
    
    def _parse_tool_result(self, result) -> Any:
        """Parsear resultado de herramienta MCP"""
        import json
        
        if hasattr(result, 'content') and result.content:
            content = result.content[0]
            if hasattr(content, 'text'):
                try:
                    return json.loads(content.text)
                except json.JSONDecodeError:
                    return content.text
        return result
    
    async def cleanup(self):
        """Cerrar conexiones"""
        logger.info("Cerrando conexiones MCP...")
        await self.exit_stack.aclose()

    
    # ==========================================
    # MÉTODO PARA OBTENER RECURSOS
    # ==========================================
    
    async def get_resource(self, uri: str, server: str = "mysql") -> Any:
        """Obtener un recurso de un servidor MCP"""
        try:
            if server == "mysql":
                if not self.mysql_session:
                    raise RuntimeError("MySQL MCP no está conectado")
                result = await self.mysql_session.read_resource(uri)
            elif server == "mailrelay":
                if not self.mailrelay_session:
                    raise RuntimeError("Mailrelay MCP no está conectado")
                result = await self.mailrelay_session.read_resource(uri)
            else:
                raise ValueError(f"Servidor desconocido: {server}")
            
            return self._parse_tool_result(result)
        
        except Exception as e:
            logger.error(f"Error obteniendo recurso {uri}: {str(e)}")
            raise