"""
Script para procesar grupos de Masterclass y crear grupos individuales

Este script busca grupos con patrón específico (grupo-Masterclass-idX-SY)
y crea grupos individuales para cada suscriptor, vinculándolos con estrategias.

Uso:
    python scripts/process_individual_groups.py [--dry-run]

Opciones:
    --dry-run, -d    Modo simulación, solo muestra qué se haría sin crear nada
    --help, -h       Muestra este mensaje de ayuda
"""

import asyncio
import sys
from pathlib import Path
from dotenv import load_dotenv

# Agregar directorio raíz al path
sys.path.insert(0, str(Path(__file__).parent.parent))

from client.mcp_client import MCPClient
from agent.individual_groups_manager import IndividualGroupsManager
from utils.logger import setup_logger

logger = setup_logger("process_individual_groups_script")

def print_help():
    """Mostrar ayuda"""
    print(__doc__)
    sys.exit(0)

async def main():
    """Función principal"""
    
    # Parsear argumentos
    dry_run = "--dry-run" in sys.argv or "-d" in sys.argv
    if "--help" in sys.argv or "-h" in sys.argv:
        print_help()
    
    # Cargar variables de entorno
    load_dotenv()
    
    logger.info("="*70)
    logger.info("SCRIPT: PROCESAR GRUPOS INDIVIDUALES")
    if dry_run:
        logger.info("🔍 MODO DRY-RUN: Solo simulación, no se crearán grupos")
    logger.info("="*70)
    
    # Inicializar MCP Client
    mcp_client = MCPClient()
    
    try:
        # Conectar a servidores MCP
        logger.info("\n Conectando a servidores MCP...")
        mysql_server = str(Path(__file__).parent.parent / "mcp_mysql" / "mcp_server.py")
        mailrelay_server = str(Path(__file__).parent.parent / "mcp_mailrelay" / "server.py")
        
        await mcp_client.connect(mysql_server, mailrelay_server)
        logger.info(" Conectado a servidores MCP\n")
        
        if dry_run:
            logger.info("🔍 MODO DRY-RUN ACTIVADO")
            logger.info("   - Se listaran los grupos que coincidan con el patrón")
            logger.info("   - NO se creará ningún grupo")
            logger.info("   - NO se modificará la base de datos")
            logger.info("")
            
            # Obtener grupos y solo mostrar cuáles se procesarían
            groups_response = await mcp_client.mailrelay_get_groups(per_page=1000)
            
            if not groups_response.get("success"):
                logger.error(" Error obteniendo grupos de Mailrelay")
                return
            
            all_groups = groups_response.get("data", [])
            logger.info(f" Total de grupos en Mailrelay: {len(all_groups)}\n")
            
            # Crear manager solo para parsear
            manager = IndividualGroupsManager(mcp_client)
            
            # Filtrar grupos que coincidan
            masterclass_groups = []
            for group in all_groups:
                parsed = manager.parse_group_name(group["name"])
                if parsed:
                    masterclass_groups.append((group, parsed))
            
            if not masterclass_groups:
                logger.info("ℹ No se encontraron grupos con el patrón")
                logger.info("   Patrón esperado: grupo-{nombre}-id{X}-S{Y}")
                logger.info("   Ejemplo: grupo-Masterclass-id13-S1")
                return
            
            logger.info(f" Grupos que se procesarían: {len(masterclass_groups)}\n")
            
            for group, parsed in masterclass_groups:
                logger.info(f"   {group['name']}")
                logger.info(f"   └─ Mailrelay ID: {group['id']}")
                logger.info(f"   └─ Estrategia: S{parsed['estrategia_id']}")
                logger.info(f"   └─ Suscriptores: {group.get('subscribers_count', '?')}")
                logger.info("")
            
            logger.info("="*70)
            logger.info("  Modo dry-run completado")
            logger.info("   Para ejecutar realmente, ejecuta sin --dry-run")
            logger.info("="*70)
            
        else:
            # Ejecución real
            logger.info(" INICIANDO PROCESAMIENTO REAL\n")
            
            # Crear y ejecutar el gestor de grupos individuales
            manager = IndividualGroupsManager(mcp_client)
            stats = await manager.process_all_masterclass_groups()
            
            # Resumen final con emojis
            logger.info("\n" + "="*70)
            logger.info("✨ PROCESO COMPLETADO EXITOSAMENTE")
            logger.info("="*70)
            
            if stats['grupos_procesados'] > 0:
                logger.info(" Resultados:")
                logger.info(f"    Grupos masterclass procesados: {stats['grupos_procesados']}")
                logger.info(f"    Grupos individuales creados: {stats['grupos_individuales_creados']}")
                logger.info(f"    Suscriptores configurados: {stats['suscriptores_movidos']}")
                logger.info(f"    Relaciones BD creadas: {stats['relaciones_bd_creadas']}")
                logger.info(f"    Iniciados en estrategia: {stats['suscriptores_iniciados_estrategia']}")
                
                if stats['errores'] > 0:
                    logger.warning(f"    Errores encontrados: {stats['errores']}")
                
                logger.info("")
                logger.info(" Los suscriptores ahora están listos para recibir emails")
                logger.info(" de sus estrategias individuales")
            else:
                logger.info(" No se encontraron grupos para procesar")
                logger.info(" Patrón esperado: grupo-{nombre}-id{X}-S{Y}")
            
            logger.info("="*70)
        
    except KeyboardInterrupt:
        logger.info("\n Proceso interrumpido por el usuario")
        
    except Exception as e:
        logger.error(f"\n Error crítico: {str(e)}")
        import traceback
        logger.error(traceback.format_exc())
        sys.exit(1)
        
    finally:
        logger.info("\n Cerrando conexiones...")
        await mcp_client.cleanup()
        logger.info(" Conexiones cerradas\n")

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n Script finalizado")
