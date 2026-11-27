from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str = "postgresql+asyncpg://escolar_admin:cambia_esta_clave_en_produccion@db:5432/vias_escolares"
    timeout_transmision_seg: int = 30
    tz: str = "America/Bogota"

    class Config:
        env_file = ".env"


settings = Settings()