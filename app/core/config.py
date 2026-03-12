from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    mongodb_uri: str = "mongodb://localhost:27017"
    mongodb_db_name: str = "adaptive_engine"
    openai_api_key: str = ""

    model_config = SettingsConfigDict(env_file=".env")

settings = Settings()
