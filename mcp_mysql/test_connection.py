#!/usr/bin/env python3
import os
from pathlib import Path

# Cargar .env primero
# project_root = Path(__file__).parent
# load_dotenv(project_root / '.env')

from dotenv import load_dotenv, find_dotenv

load_dotenv(find_dotenv())

from database.connection import test_connection, get_table_names

def main():
    print("Verificando configuración...")

    # Verificar variables de entorno
    required_vars = ['MYSQL_HOST', 'MYSQL_USER', 'MYSQL_PASSWORD', 'MYSQL_DATABASE']
    for var in required_vars:
        value = os.getenv(var)
        if value:
            print(f"{var}: {'*' * len(value) if 'PASSWORD' in var else value}")
        else:
            print(f"{var}: MISSING")
            return False
    
    # Verificar conexión a la base de datos
    print("\n Probando conexión a la base de datos...")
    if test_connection():
        print("Conexión a la base de datos exitosa")
        
        # Mostrar tablas
        tables = get_table_names()
        print(f"Tablas encontradas: {len(tables)}")
        for table in tables:
            print(f"  - {table}")
        
        return True
    else:
        print("Error de conexión a la base de datos")
        return False

if __name__ == "__main__":
    main()