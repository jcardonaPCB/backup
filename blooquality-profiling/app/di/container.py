import argparse

from injector import Module, singleton, provider

from app.config.settings import AppSettings, CLIArgs
from app.interfaces.database_config_provider import DatabaseConfigProvider
from app.service.etcd_service import EtcdService


def parse_arguments():
    """Parsea argumentos de línea de comandos para producción"""
    parser = argparse.ArgumentParser(
        description="Perfilado de datos en producción con Deequ",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Ejemplos de uso:

# Perfilado completo
spark-submit --packages com.amazon.deequ:deequ:2.0.3-spark-3.3 \\
  data_profiling_production.py \\
  --source_table public.usuarios \\
  --target_schema profiling \\
  --db_host mydb.example.com \\
  --db_name production_db

# Con sampling del 10%
spark-submit --packages com.amazon.deequ:deequ:2.0.3-spark-3.3 \\
  data_profiling_production.py \\
  --source_table public.usuarios \\
  --target_schema profiling \\
  --sample_fraction 0.1 \\
  --generate_constraints
        """
    )

    # Parámetros obligatorios
    parser.add_argument("--source_table", required=True,
                        help="Tabla fuente a perfilar (schema.table)")

    parser.add_argument("--target_schema", default="bq_results",
                        help="Schema destino (ignorado — siempre bq_results)")


    parser.add_argument("--sample_fraction", type=float, default=1.0,
                        help="Fracción de datos a usar (0.1 = 10%, default: 1.0)")
    """
    parser.add_argument("--generate_constraints", action="store_true",
                       help="Generar sugerencias de constraints")
    """

    parser.add_argument("--tenant", type=str, help="Tenant yo get config from etcd", required=True)

    parser.add_argument("--source_id", type=int, default=None,
                        help="ID de bq_internal.source — activa autodiagnosis LLM tras el perfilado")

    return parser.parse_args()


class AppModule(Module):
    def configure(self, binder):
        binder.bind(DatabaseConfigProvider, to=EtcdService, scope=singleton)

    @provider
    @singleton
    def provide_settings(self) -> AppSettings:
        # provide settings as a singleton dependency
        return AppSettings()

    @provider
    @singleton
    def provide_cliargs(self) -> CLIArgs:
        # provide settings as a singleton dependency
        return CLIArgs(**vars(parse_arguments()))