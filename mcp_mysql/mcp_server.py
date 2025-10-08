#!/usr/bin/env python3
import asyncio
import logging
import os
from pathlib import Path

# # CARGAR VARIABLES DE ENTORNO DESDE EL INICIO
# project_root = Path(__file__).parent
# load_dotenv(project_root / '.env')
from dotenv import load_dotenv, find_dotenv

load_dotenv(find_dotenv())

# Verificar variables críticas antes de importar otros módulos
required_vars = ['MYSQL_USER', 'MYSQL_PASSWORD', 'MYSQL_DATABASE']
missing_vars = [var for var in required_vars if not os.getenv(var)]
if missing_vars:
    print(f"Error: Variables de entorno faltantes: {missing_vars}")
    print("Por favor, verifica tu archivo .env")
    exit(1)

# Configurar logging DESPUÉS de cargar .env
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("email_mcp_server")

# Importar módulos después de configurar el entorno
from mcp.server import Server
from mcp.types import Resource, TextContent, Tool
from pydantic import AnyUrl
from database.connection import get_db_config, test_connection, get_table_names
from tools.query_tools import get_all_tools

# Initialize server
app = Server("email_marketing_mcp_server")

@app.list_resources()
async def list_resources() -> list[Resource]:
    """Listar tablas MySQL como recursos."""
    try:
        tables = get_table_names()
        
        resources = []
        for table in tables:
            resources.append(
                Resource(
                    uri=AnyUrl(f"mysql://{get_db_config()['database']}/{table}"),
                    name=f"Tabla: {table}",
                    mimeType="application/json",
                    description=f"Datos de la tabla {table}"
                )
            )

        logger.info(f"Se encontraron {len(resources)} tablas como recursos")
        return resources
        
    except Exception as e:
        logger.error(f"Error al listar recursos: {str(e)}")
        return []

@app.read_resource()
async def read_resource(uri: AnyUrl) -> str:
    """Leer contenido de la tabla."""
    uri_str = str(uri)
    logger.info(f"Lectura de recurso: {uri_str}")
    
    if not uri_str.startswith("mysql://"):
        raise ValueError(f"Esquema de URI no válido: {uri_str}")
        
    parts = uri_str[8:].split('/')
    if len(parts) < 2:
        raise ValueError(f"Formato de URI no válido: {uri_str}")

    database = parts[0]
    table = parts[1]
    
    config = get_db_config()
    if database != config["database"]:
        raise ValueError(f"Desajuste de base de datos: se esperaba {config['database']}, se obtuvo {database}")
    
    try:
        from database.connection import execute_query
        import json

        # Obtener estructura de la tabla
        describe_result = execute_query(f"DESCRIBE {table}")

        # Obtener datos de ejemplo
        data_result = execute_query(f"SELECT * FROM {table} LIMIT 20")
        
        result = {
            "table": table,
            "structure": describe_result,
            "sample_data": data_result,
            "total_records": len(data_result)
        }
        
        return json.dumps(result, indent=2, default=str)
        
    except Exception as e:
        logger.error(f"Error de base de datos al leer el recurso {uri}: {str(e)}")
        raise RuntimeError(f"Error de base de datos: {str(e)}")

@app.list_tools()
async def list_tools() -> list[Tool]:
    """Lista de herramientas disponibles."""
    logger.info("Herramientas de listado...")
    return get_all_tools()

@app.call_tool()
async def call_tool(name: str, arguments: dict) -> list[TextContent]:
    """Ejecutar herramientas."""
    logger.info(f"LLamada a la herramienta: {name} con argumentos: {arguments}")
    
    tools_dict = {tool.name: tool for tool in get_all_tools()}
    
    if name not in tools_dict:
        raise ValueError(f"Herramienta desconocida: {name}")
    
    tool = tools_dict[name]
    return await tool.execute(**arguments)

async def main():
    """Punto de entrada principal para ejecutar el servidor MCP."""
    from mcp.server.stdio import stdio_server

    logger.info("Iniciando el servidor MCP de Email Marketing MySQL...")

    # Probar conexión
    if not test_connection():
        logger.error("Error al conectar a la base de datos. Saliendo.")
        return
    
    config = get_db_config()
    logger.info(f"Base de datos: {config['host']}:{config['port']}/{config['database']}")

    # Registrar herramientas disponibles
    tools = get_all_tools()
    logger.info(f"Herramientas disponibles: {[tool.name for tool in tools]}")

    async with stdio_server() as (read_stream, write_stream):
        try:
            await app.run(
                read_stream,
                write_stream,
                app.create_initialization_options()
            )
        except Exception as e:
            logger.error(f"Error del servidor: {str(e)}", exc_info=True)
            raise

if __name__ == "__main__":
    asyncio.run(main())