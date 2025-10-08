import logging
from mcp.types import Tool, TextContent
from database.connection import execute_query, get_db_config, get_table_names
import json

logger = logging.getLogger("email_mcp_tools")

class BaseTool:
    """Clase base para herramientas con funcionalidad común."""
    
    @staticmethod
    def format_result(data, message: str = "Success"):
        """Formatear el resultado de la consulta como contenido de texto."""
        if isinstance(data, (list, dict)):
            result_text = json.dumps(data, indent=2, default=str)
        else:
            result_text = str(data)
        
        return [TextContent(type="text", text=result_text)]

class ExecuteSQLTool(Tool):
    def __init__(self):
        super().__init__(
            name="execute_sql",
            description="Ejecute cualquier consulta SQL en la base de datos de marketing por correo electrónico MySQL",
            inputSchema={
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "La consulta SQL a ejecutar"
                    }
                },
                "required": ["query"]
            }
        )
    
    async def execute(self, query: str):
        try:
            if query.strip().upper().startswith(('SELECT', 'SHOW', 'DESCRIBE')):
                result = execute_query(query)
                return BaseTool.format_result(result, "Query executed successfully")
            else:
                rowcount = execute_query(query, fetch=False)
                return BaseTool.format_result(f"Rows affected: {rowcount}", "Query executed successfully")
        except Exception as e:
            return BaseTool.format_result(f"Error: {str(e)}", "Error")

class GetSubscribersTool(Tool):
    def __init__(self):
        super().__init__(
            name="get_subscribers",
            description="Get subscribers from the email marketing database",
            inputSchema={
                "type": "object",
                "properties": {
                    "limit": {
                        "type": "integer", 
                        "description": "Number of records to return",
                        "default": 10
                    },
                    "estado": {
                        "type": "string",
                        "description": "Filter by estado_mailrelay",
                        "enum": ["activo", "inactivo", "no_confirmado", "desuscrito"]
                    },
                    "with_groups": {
                        "type": "boolean",
                        "description": "Include group information",
                        "default": False
                    }
                }
            }
        )
    
    async def execute(self, limit: int = 10, estado: str = None, with_groups: bool = False):
        try:
            query = """
                SELECT s.id, s.email, s.nombre, s.estado_mailrelay, 
                       s.suscrito_at, s.created_at, s.updated_at
                FROM subscribers s
                WHERE 1=1
            """
            params = []
            
            if estado:
                query += " AND s.estado_mailrelay = %s"
                params.append(estado)
            
            query += " ORDER BY s.created_at DESC LIMIT %s"
            params.append(limit)
            
            subscribers = execute_query(query, tuple(params) if params else None)
            
            if with_groups and subscribers:
                subscriber_ids = [str(s['id']) for s in subscribers]
                if subscriber_ids:
                    groups_query = f"""
                        SELECT sg.subscriber_id, gm.nombre as grupo_nombre
                        FROM subscriber_grupos sg
                        JOIN grupos_mailrelay gm ON sg.grupo_id = gm.id
                        WHERE sg.subscriber_id IN ({','.join(subscriber_ids)})
                    """
                    groups_result = execute_query(groups_query)
                    
                    groups_by_subscriber = {}
                    for group in groups_result:
                        sub_id = group['subscriber_id']
                        if sub_id not in groups_by_subscriber:
                            groups_by_subscriber[sub_id] = []
                        groups_by_subscriber[sub_id].append(group['grupo_nombre'])
                    
                    for subscriber in subscribers:
                        subscriber['grupos'] = groups_by_subscriber.get(subscriber['id'], [])
            
            return BaseTool.format_result(subscribers, "Subscribers retrieved successfully")
            
        except Exception as e:
            return BaseTool.format_result(f"Error: {str(e)}", "Error")

class GetEstrategiasTool(Tool):
    def __init__(self):
        super().__init__(
            name="get_estrategias",
            description="Get marketing strategies information",
            inputSchema={
                "type": "object",
                "properties": {
                    "activas_only": {
                        "type": "boolean",
                        "description": "Show only active strategies",
                        "default": True
                    },
                    "with_boletines": {
                        "type": "boolean", 
                        "description": "Include newsletters information",
                        "default": False
                    }
                }
            }
        )
    
    async def execute(self, activas_only: bool = True, with_boletines: bool = False):
        try:
            query = """
                SELECT e.id, e.nombre, e.descripcion, e.activa, e.created_at, e.updated_at,
                       p.nombre as producto_nombre
                FROM estrategias e
                JOIN productos p ON e.producto_id = p.id
                WHERE 1=1
            """
            params = []
            
            if activas_only:
                query += " AND e.activa = TRUE"
            
            query += " ORDER BY e.created_at DESC"
            
            estrategias = execute_query(query, tuple(params) if params else None)
            
            if with_boletines and estrategias:
                estrategia_ids = [str(e['id']) for e in estrategias]
                if estrategia_ids:
                    boletines_query = f"""
                        SELECT b.estrategia_id, b.orden, b.titulo, b.tipo, b.activo, b.mailrelay_campaign_id
                        FROM boletines b
                        WHERE b.estrategia_id IN ({','.join(estrategia_ids)})
                        ORDER BY b.estrategia_id, b.orden
                    """
                    boletines_result = execute_query(boletines_query)
                    
                    boletines_by_estrategia = {}
                    for boletin in boletines_result:
                        est_id = boletin['estrategia_id']
                        if est_id not in boletines_by_estrategia:
                            boletines_by_estrategia[est_id] = []
                        boletines_by_estrategia[est_id].append(boletin)
                    
                    for estrategia in estrategias:
                        estrategia['boletines'] = boletines_by_estrategia.get(estrategia['id'], [])
            
            return BaseTool.format_result(estrategias, "Strategies retrieved successfully")
            
        except Exception as e:
            return BaseTool.format_result(f"Error: {str(e)}", "Error")

class GetEstadisticasTool(Tool):
    def __init__(self):
        super().__init__(
            name="get_estadisticas",
            description="Get email marketing statistics and analytics",
            inputSchema={
                "type": "object",
                "properties": {
                    "days_back": {
                        "type": "integer",
                        "description": "Number of days to look back for statistics",
                        "default": 30
                    }
                }
            }
        )
    
    async def execute(self, days_back: int = 30):
        try:
            stats = {}
            
            # Subscriber counts by status
            status_query = """
                SELECT estado_mailrelay, COUNT(*) as count
                FROM subscribers 
                GROUP BY estado_mailrelay
            """
            stats['subscribers_by_status'] = execute_query(status_query)
            
            # Strategy statistics
            strategy_query = """
                SELECT e.nombre as estrategia, 
                       COUNT(se.id) as total_suscriptores,
                       SUM(CASE WHEN es.nombre = 'completado' THEN 1 ELSE 0 END) as completados
                FROM estrategias e
                LEFT JOIN subscriber_estrategias se ON e.id = se.estrategia_id
                LEFT JOIN estados_estrategias es ON se.estado_estrategia_id = es.id
                WHERE e.activa = TRUE
                GROUP BY e.id, e.nombre
            """
            stats['estrategia_stats'] = execute_query(strategy_query)
            
            # Email interactions statistics
            interactions_query = """
                SELECT DATE(ib.enviado_at) as fecha,
                       COUNT(*) as total_envios,
                       SUM(CASE WHEN ib.abierto_at IS NOT NULL THEN 1 ELSE 0 END) as aperturas,
                       SUM(ib.total_clicks) as clicks_total,
                       ROUND(SUM(CASE WHEN ib.abierto_at IS NOT NULL THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 2) as tasa_apertura,
                       ROUND(SUM(ib.total_clicks) * 100.0 / COUNT(*), 2) as tasa_clicks
                FROM interacciones_boletines ib
                WHERE ib.enviado_at >= DATE_SUB(NOW(), INTERVAL %s DAY)
                GROUP BY DATE(ib.enviado_at)
                ORDER BY fecha DESC
            """
            stats['interacciones_recientes'] = execute_query(interactions_query, (days_back,))
            
            # Top performing newsletters
            top_boletines_query = """
                SELECT b.titulo, b.tipo,
                       COUNT(ib.id) as total_envios,
                       SUM(CASE WHEN ib.abierto_at IS NOT NULL THEN 1 ELSE 0 END) as aperturas,
                       SUM(ib.total_clicks) as clicks,
                       ROUND(SUM(CASE WHEN ib.abierto_at IS NOT NULL THEN 1 ELSE 0 END) * 100.0 / COUNT(ib.id), 2) as tasa_apertura
                FROM boletines b
                JOIN interacciones_boletines ib ON b.id = ib.boletin_id
                WHERE ib.enviado_at >= DATE_SUB(NOW(), INTERVAL %s DAY)
                GROUP BY b.id, b.titulo, b.tipo
                ORDER BY tasa_apertura DESC
                LIMIT 10
            """
            stats['top_boletines'] = execute_query(top_boletines_query, (days_back,))
            
            return BaseTool.format_result(stats, "Statistics retrieved successfully")
            
        except Exception as e:
            return BaseTool.format_result(f"Error: {str(e)}", "Error")

class DescribeTableTool(Tool):
    def __init__(self):
        super().__init__(
            name="describe_table",
            description="Describe the structure of a database table",
            inputSchema={
                "type": "object", 
                "properties": {
                    "table_name": {
                        "type": "string",
                        "description": "Name of the table to describe"
                    }
                },
                "required": ["table_name"]
            }
        )
    
    async def execute(self, table_name: str):
        try:
            # Get table structure
            describe_result = execute_query(f"DESCRIBE {table_name}")
            
            # Get table info
            config = get_db_config()
            table_info = execute_query("""
                SELECT table_comment, table_rows, create_time, update_time
                FROM information_schema.tables 
                WHERE table_schema = %s AND table_name = %s
            """, (config["database"], table_name))
            
            # Get sample data
            sample_data = execute_query(f"SELECT * FROM {table_name} LIMIT 5")
            
            result = {
                "table": table_name,
                "structure": describe_result,
                "info": table_info[0] if table_info else {},
                "sample_data": sample_data
            }
            
            return BaseTool.format_result(result, "Table description retrieved successfully")
            
        except Exception as e:
            return BaseTool.format_result(f"Error: {str(e)}", "Error")

class ListTablesTool(Tool):
    def __init__(self):
        super().__init__(
            name="list_tables",
            description="List all tables in the email marketing database",
            inputSchema={
                "type": "object",
                "properties": {}
            }
        )
    
    async def execute(self):
        try:
            tables = get_table_names()
            table_info = []
            
            for table in tables:
                # Get row count for each table
                count_result = execute_query(f"SELECT COUNT(*) as count FROM {table}")
                table_info.append({
                    "name": table,
                    "row_count": count_result[0]['count'] if count_result else 0
                })
            
            return BaseTool.format_result(table_info, "Tables listed successfully")
            
        except Exception as e:
            return BaseTool.format_result(f"Error: {str(e)}", "Error")

# Export all tools
def get_all_tools():
    return [
        ExecuteSQLTool(),
        GetSubscribersTool(),
        GetEstrategiasTool(),
        GetEstadisticasTool(),
        DescribeTableTool(),
        ListTablesTool()
    ]