from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", env_ignore_empty=True)

    database_url: str = "sqlite:///./twiggy.db"
    data_dir: Path = Path(__file__).resolve().parents[2] / "data"
    eta_speed_kmh: float = 25.0
    eta_handoff_min: int = 3
    status_speed_factor: float = 1.0
    confirmation_ttl_seconds: int = 600
    high_value_limit: int = 2000
    quantity_cap: int = 50
    eval_token_rate_per_min: int = 60


settings = Settings()
