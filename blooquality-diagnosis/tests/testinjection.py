from injector import Module, singleton, provider
from pydantic_settings import BaseSettings

from app.config.settings import CLIArgs, AppSettings
from app.dto.app_dtos import AppConfig, Rule, Source, Field
from app.interfaces.config_provider import ConfigProvider
from app.interfaces.database_config_provider import DatabaseConfigProvider
from app.services.etcd_service import EtcdService


class MockConfigProvider(ConfigProvider):

    def get_config(self, path: str) -> AppConfig:
        return AppConfig(
            rules=[
                Rule(id=1, expression="_FIELD_ IS NOT NULL")
            ],
            sources=[
                Source(sourceTable="users", id=1,fields=[Field(rules=[1], name="name",internalType="text")])
            ]
        )


class MockAIConfigProvider(ConfigProvider):
    """Config provider that includes an AI_FUN rule for testing."""

    def get_config(self, path: str) -> AppConfig:
        return AppConfig(
            rules=[
                Rule(id=1, expression="_FIELD_ IS NOT NULL"),
                Rule(
                    id=2,
                    expression=(
                        "Analiza los valores del campo _FIELD_ de tipo _TYPE_ "
                        "y detecta cuales son invalidos o parecen errores de digitacion. "
                        "Valores a analizar: _SAMPLE_"
                    ),
                    type="DIAGNOSIS",
                    applicationType="AI_FUN",
                    model="gemini-2.0-flash"
                ),
            ],
            sources=[
                Source(
                    sourceTable="users",
                    id=1,
                    fields=[
                        Field(rules=[1, 2], name="name", internalType="text"),
                        Field(rules=[1], name="email", internalType="text"),
                    ]
                )
            ]
        )


class MockAppModule(Module):
    def configure(self, binder):
        binder.bind(DatabaseConfigProvider, to=EtcdService, scope=singleton)

    @provider
    @singleton
    def provide_settings(self) -> AppSettings:
        # provide settings as a singleton dependency
        from app.config.settings import AppSettings
        return AppSettings()

    @provider
    @singleton
    def provide_cliargs(self) -> CLIArgs:
        # provide settings as a singleton dependency
        return CLIArgs(
            path="loquesea",
            tenant="testbloo"
        )

    @provider
    @singleton
    def provide_config_provider(self) -> ConfigProvider:
        return MockConfigProvider()


class MockAIAppModule(Module):
    """App module that uses MockAIConfigProvider for AI_FUN testing."""

    def configure(self, binder):
        binder.bind(DatabaseConfigProvider, to=EtcdService, scope=singleton)

    @provider
    @singleton
    def provide_settings(self) -> AppSettings:
        from app.config.settings import AppSettings
        return AppSettings()

    @provider
    @singleton
    def provide_cliargs(self) -> CLIArgs:
        return CLIArgs(
            path="loquesea",
            tenant="testbloo"
        )

    @provider
    @singleton
    def provide_config_provider(self) -> ConfigProvider:
        return MockAIConfigProvider()
