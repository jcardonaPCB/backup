import argparse
import os

from injector import Module, singleton, provider

from app.config.settings import AppSettings, CLIArgs
from app.interfaces.config_provider import ConfigProvider
from app.interfaces.database_config_provider import DatabaseConfigProvider
from app.services.etcd_service import EtcdService
from app.services.gcs_config_provider import GCSConfigProvider
from app.services.local_config_provider import LocalConfigProvider
from app.services.local_db_config_provider import LocalDatabaseConfigProvider


def parseArgs():
    parser = argparse.ArgumentParser(description="BlooQuality Diagnosis pyspark job")
    parser.add_argument("--path", type=str, required=True, help="Config path, at the moment only local and gs path are supported (json config only)")
    parser.add_argument("--tenant", type=str, required=True, help="tenant name to obtain config (eg: bloo/procibernetica)")

    args = parser.parse_args()
    return CLIArgs(**vars(args))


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
        return parseArgs()

    @provider
    @singleton
    def provide_config_provider(self) -> ConfigProvider:
        if os.getenv("CONFIG_SOURCE") == "gcs":
            return GCSConfigProvider()
        else:
            return LocalConfigProvider()