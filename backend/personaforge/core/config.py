from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="PERSONAFORGE_")

    app_name: str = "PersonaForge"
    database_path: str = "data/personaforge.sqlite3"
    test_mode: bool = False
    hybrid_enhancement_enabled: bool = False
