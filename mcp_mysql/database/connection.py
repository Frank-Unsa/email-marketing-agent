import os
import logging
from mysql.connector import connect, Error
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger("email_mcp_database")

def get_db_config():
    """Obtener la configuración de la base de datos a partir de las variables de entorno."""
    config = {
        "host": os.getenv("MYSQL_HOST", "localhost"),
        "port": int(os.getenv("MYSQL_PORT", "3306")),
        "user": os.getenv("MYSQL_USER", "root"),
        "password": os.getenv("MYSQL_PASSWORD", ""),
        "database": os.getenv("MYSQL_DATABASE", "email_bd_v1"),
        "charset": os.getenv("MYSQL_CHARSET", "utf8mb4"),
        "auth_plugin": "mysql_native_password"
    }
    
    if not config["database"]:
        logger.error("Se requiere MYSQL_DATABASE")
        raise ValueError("Falta configuración de la base de datos")
    
    return config

def test_connection():
    """Conexión a la base de datos de prueba."""
    config = get_db_config()
    try:
        with connect(**config) as conn:
            logger.info("Conexión a la base de datos exitosa")
            return True
    except Error as e:
        logger.error(f"La conexión a la base de datos falló: {e}")
        return False

def execute_query(query: str, params: tuple = None, fetch: bool = True):
    """Ejecutar una consulta y devolver resultados."""
    config = get_db_config()
    # Agregar autocommit=True a la configuración
    config['autocommit'] = True
    
    try:
        with connect(**config) as conn:
            with conn.cursor(dictionary=True) as cursor:
                cursor.execute(query, params or ())
                
                if fetch and query.strip().upper().startswith(('SELECT', 'SHOW', 'DESCRIBE')):
                    result = cursor.fetchall()
                    return result
                else:
                    # Para INSERT, UPDATE, DELETE ya se hace commit automático
                    # pero retornamos el rowcount para confirmar
                    affected = cursor.rowcount
                    logger.info(f"Query ejecutado: {affected} filas afectadas")
                    return affected
                    
    except Error as e:
        logger.error(f"Error de base de datos en la consulta: {query[:100]}... - Error: {str(e)}")
        raise

def get_table_names():
    """Obtener la lista de tablas en la base de datos."""
    config = get_db_config()
    try:
        with connect(**config) as conn:
            with conn.cursor() as cursor:
                cursor.execute("SHOW TABLES")
                return [table[0] for table in cursor.fetchall()]
    except Error as e:
        logger.error(f"Error al obtener los nombres de las tablas: {e}")
        return []