from __future__ import annotations

from enum import StrEnum
from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Environment(StrEnum):
    DEV = "dev"
    TEST = "test"
    PROD = "prod"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        env_nested_delimiter="__",
        extra="ignore",
    )

    app_name: str = "ATS CV Validator"
    environment: Environment = Field(default=Environment.DEV, alias="ENVIRONMENT")
    api_host: str = Field(default="0.0.0.0", alias="API_HOST")
    api_port: int = Field(default=8000, alias="API_PORT")
    log_level: str = Field(default="info", alias="LOG_LEVEL")
    allowed_origins: list[str] = Field(default_factory=lambda: ["*"], alias="ALLOWED_ORIGINS")

    # Azure resource names — all auth via DefaultAzureCredential (Managed Identity)
    sql_server_fqdn: str | None = Field(default=None, alias="SQL_SERVER_FQDN")
    sql_database_name: str | None = Field(default=None, alias="SQL_DATABASE_NAME")
    storage_account_name: str | None = Field(default=None, alias="STORAGE_ACCOUNT_NAME")
    blob_container_name: str = Field(default="cv-uploads", alias="BLOB_CONTAINER_NAME")
    service_bus_connection_string: str | None = Field(
        default=None, alias="SERVICE_BUS_CONNECTION_STRING"
    )
    service_bus_namespace: str | None = Field(default=None, alias="SERVICE_BUS_NAMESPACE")
    service_bus_queue: str = Field(default="cv-validation-jobs", alias="SERVICE_BUS_QUEUE")
    azure_openai_endpoint: str | None = Field(default=None, alias="AZURE_OPENAI_ENDPOINT")
    azure_openai_deployment: str = Field(default="default", alias="AZURE_OPENAI_DEPLOYMENT")
    ai_search_endpoint: str | None = Field(default=None, alias="AI_SEARCH_ENDPOINT")
    key_vault_url: str | None = Field(default=None, alias="KEY_VAULT_URL")
    app_insights_connection_string: str | None = Field(
        default=None, alias="APP_INSIGHTS_CONNECTION_STRING"
    )
    taxonomy_data_dir: Path | None = Field(default=None, alias="TAXONOMY_DATA_DIR")

    @field_validator(
        "sql_server_fqdn",
        "sql_database_name",
        "storage_account_name",
        "service_bus_connection_string",
        "service_bus_namespace",
        "azure_openai_endpoint",
        "ai_search_endpoint",
        "key_vault_url",
        "app_insights_connection_string",
        "taxonomy_data_dir",
        mode="before",
    )
    @classmethod
    def blank_to_none(cls, value: object) -> object:
        if value == "":
            return None
        return value

    @property
    def is_development(self) -> bool:
        return self.environment is Environment.DEV

    @property
    def is_testing(self) -> bool:
        return self.environment is Environment.TEST

    @property
    def is_production(self) -> bool:
        return self.environment is Environment.PROD


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
