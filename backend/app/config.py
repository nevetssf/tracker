from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # Database
    database_url: str = "sqlite:///./tracker.db"

    # eBay API credentials
    ebay_app_id: Optional[str] = None
    ebay_cert_id: Optional[str] = None
    ebay_dev_id: Optional[str] = None

    # Scheduling
    scan_schedule_hour: int = 9  # Default: 9 AM
    scan_schedule_minute: int = 0

    # API settings
    api_rate_limit: int = 5000  # eBay daily rate limit

    class Config:
        env_file = ".env"


settings = Settings()
