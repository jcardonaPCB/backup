import os
import sys
import psycopg2
from datetime import datetime
import json
from loguru import logger  # usamos loguru directamente para simplificar

# Permitir importar el paquete local
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

# --------------------------------------------------
# Configuración de prueba (simula Secret Manager)
# --------------------------------------------------
def load_db_config(secret_file="app/secrets/local-test.json"):
    """
    Carga credenciales de un archivo JSON local para pruebas.
    Estructura esperada:
    {
        "HOST_DB": "localhost",
        "PORT": 5432,
        "DATABASE": "mi_db",
        "USER": "usuario",
        "PASSWORD": "contraseña"
    }
    """
    with open(secret_file, "r") as f:
        return json.load(f)


# --------------------------------------------------
# Test PostgreSQL real
# --------------------------------------------------
def test_postgres_real():
    """Test de conexión a PostgreSQL y listado de esquemas"""
    logger.info("=== Test PostgreSQL Real ===")

    try:
        # 1. Obtener credenciales
        logger.info("1. Cargando credenciales desde JSON local...")
        config = load_db_config()

        logger.info(f"   Host: {config['HOST_DB']}")
        logger.info(f"   Port: {config['PORT']}")
        logger.info(f"   Database: {config['DATABASE']}")
        logger.info(f"   User: {config['USER']}")

        # 2. Conectar a PostgreSQL
        logger.info("2. Conectando a PostgreSQL...")
        conn = psycopg2.connect(
            host=config["HOST_DB"],
            port=config["PORT"],
            database=config["DATABASE"],
            user=config["USER"],
            password=config["PASSWORD"]
        )
        logger.info("   Conexión exitosa!")

        # 3. Obtener versión
        cursor = conn.cursor()
        cursor.execute("SELECT version();")
        version = cursor.fetchone()[0]
        logger.info(f"   PostgreSQL: {version}")

        # 4. Listar esquemas excluyendo internos
        cursor.execute("""
            SELECT schema_name 
            FROM information_schema.schemata
            WHERE schema_name NOT IN ('pg_catalog', 'information_schema')
            ORDER BY schema_name;
        """)
        schemas = cursor.fetchall()
        logger.info("4. Esquemas encontrados:")
        for schema in schemas:
            logger.info(f"   - {schema[0]}")

        cursor.close()
        conn.close()
        logger.success("✓ Test completado exitosamente")
        return True

    except Exception as e:
        logger.error(f"✗ Error en test PostgreSQL: {str(e)}", exc_info=True)
        return False


# --------------------------------------------------
# Ejecución local
# --------------------------------------------------
if __name__ == "__main__":
    success = test_postgres_real()
    sys.exit(0 if success else 1)
