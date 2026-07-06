import argparse

from injector import Module, singleton, provider

from app.config.settings import AppSettings, CLIArgs
from app.interfaces.config_provider import ConfigProvider
from app.interfaces.database_config_provider import DatabaseConfigProvider
from app.service.etcd_service import EtcdService
from app.service.gcs_config_provider import GCSConfigProvider
from app.service.local_config_provider import LocalConfigProvider
from app.utils.app_logger import logger


def parse_arguments():
    """Parsea argumentos de línea de comandos para producción"""
    parser = argparse.ArgumentParser(
        description="BlooQuality Remediation Job",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=""" """
    )

    parser.add_argument("--path", required=True, type=str, help="JSON config path (local or gcs)")
    parser.add_argument("--tenant", required=True, type=str, help="Tenant key")
    parser.add_argument("--sample-fraction", type=float, default=1.0, help="Fracción de datos a usar (0.1 = 10%, default: 1.0)")
    parser.add_argument("--source-schema", type=str, help="Source schema", default="tenant_data")
    parser.add_argument("--target-schema", type=str, help="Target schema", default="bq_results")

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

    @provider
    @singleton
    def provide_config_provider(self, args: CLIArgs, settings: AppSettings) -> ConfigProvider:
        config_source = settings.config_source
        if config_source == "gcs":
            logger.info("Using GCS provider (CONFIG_SOURCE=gcs)")
            return GCSConfigProvider()
        elif config_source == "local":
            logger.info("Using Local provider (CONFIG_SOURCE=local)")
            return LocalConfigProvider()
        else:
            # Auto-detect based on path format
            if args.path.startswith("gs://"):
                logger.info(f"Auto-detected GCS provider from path: {args.path}")
                return GCSConfigProvider()
            else:
                logger.info(f"Auto-detected Local provider from path: {args.path}")
                return LocalConfigProvider()
    