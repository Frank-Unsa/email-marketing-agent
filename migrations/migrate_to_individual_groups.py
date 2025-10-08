"""
Script de Migración: Grupos Individuales por Usuario
Crea un grupo individual en Mailrelay para cada usuario en estrategias activas
"""
import asyncio
import sys
import os
from pathlib import Path

# Agregar el directorio raíz al path
sys.path.insert(0, str(Path(__file__).parent.parent))

from client.mcp_client import MCPClient
from utils.logger import setup_logger

logger = setup_logger("migration")

async def migrate_to_individual_groups():
    """Migrar usuarios a grupos individuales"""
    
    logger.info("=== INICIANDO MIGRACIÓN A GRUPOS INDIVIDUALES ===")
    
    try:
        # Conectar al cliente MCP
        mcp = MCPClient()
        await mcp.connect()
        
        # Obtener usuarios en estrategias activas
        query = """
            SELECT DISTINCT
                s.id as subscriber_id,
                s.email,
                s.mailrelay_subscriber_id
            FROM subscribers s
            JOIN subscriber_estrategias se ON s.id = se.subscriber_id
            WHERE se.estrategia_id = 1
            ORDER BY s.email
        """
        users = await mcp.execute_sql(query)
        
        if not users:
            logger.warning("No se encontraron usuarios para migrar")
            return
        
        logger.info(f"Encontrados {len(users)} usuarios para migrar")
        
        for user in users:
            subscriber_id = user['subscriber_id']
            email = user['email']
            mailrelay_subscriber_id = user['mailrelay_subscriber_id']
            
            logger.info(f"Procesando: {email}")
            
            # 1. Verificar si ya tiene grupo individual
            check_query = f"""
                SELECT gm.id, gm.nombre, gm.mailrelay_group_id
                FROM grupos_mailrelay gm
                JOIN subscriber_grupos sg ON gm.id = sg.grupo_id
                WHERE sg.subscriber_id = {subscriber_id}
                  AND gm.tipo = 'individual'
            """
            existing = await mcp.execute_sql(check_query)
            
            if existing:
                logger.info(f"  ✓ Ya tiene grupo individual: {existing[0]['nombre']}")
                continue
            
            # 2. Crear grupo en Mailrelay
            group_name = f"User_{subscriber_id}_Individual"
            logger.info(f"  Creando grupo: {group_name}")
            
            create_result = await mcp.mailrelay_create_group(group_name)
            
            if not create_result.get('success'):
                logger.error(f"  ✗ Error creando grupo: {create_result.get('error')}")
                continue
            
            mailrelay_group_id = create_result['data']['id']
            logger.info(f"  ✓ Grupo creado en Mailrelay: ID {mailrelay_group_id}")
            
            # 3. Insertar grupo en BD
            insert_group_query = f"""
                INSERT INTO grupos_mailrelay (nombre, mailrelay_group_id, tipo)
                VALUES ('{group_name}', {mailrelay_group_id}, 'individual')
            """
            await mcp.execute_sql(insert_group_query)
            
            # Obtener ID del grupo insertado
            last_id_query = "SELECT LAST_INSERT_ID() as id"
            result = await mcp.execute_sql(last_id_query)
            grupo_id = result[0]['id']
            
            logger.info(f"  ✓ Grupo registrado en BD: ID {grupo_id}")
            
            # 4. Agregar subscriber al grupo en Mailrelay
            if mailrelay_subscriber_id:
                add_result = await mcp.mailrelay_add_subscriber_to_group(
                    mailrelay_subscriber_id,
                    mailrelay_group_id
                )
                
                if add_result.get('success'):
                    logger.info(f"  Usuario agregado al grupo en Mailrelay")
                else:
                    logger.warning(f"  No se pudo agregar a Mailrelay: {add_result.get('error')}")
            
            # 5. Vincular en subscriber_grupos (mantener grupos anteriores también)
            link_query = f"""
                INSERT INTO subscriber_grupos (subscriber_id, grupo_id)
                VALUES ({subscriber_id}, {grupo_id})
            """
            await mcp.execute_sql(link_query)
            
            logger.info(f"  Vinculado en BD")
            logger.info(f"  Migración completada para {email}\n")
        
        logger.info("=== MIGRACIÓN COMPLETADA ===")
        
        # Mostrar resumen
        summary_query = """
            SELECT 
                gm.tipo,
                COUNT(DISTINCT sg.subscriber_id) as total
            FROM subscriber_grupos sg
            JOIN grupos_mailrelay gm ON sg.grupo_id = gm.id
            GROUP BY gm.tipo
        """
        summary = await mcp.execute_sql(summary_query)
        
        logger.info("\n=== RESUMEN ===")
        for row in summary:
            logger.info(f"  {row['tipo']}: {row['total']} usuarios")
        
        await mcp.disconnect()
        
    except Exception as e:
        logger.error(f"Error en migración: {str(e)}")
        import traceback
        logger.error(traceback.format_exc())

if __name__ == "__main__":
    asyncio.run(migrate_to_individual_groups())
