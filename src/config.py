from pydantic_settings import BaseSettings
from pydantic import Field


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # Telegram
    telegram_bot_token: str = Field(..., description="Telegram bot token from @BotFather")
    telegram_chat_id: str = Field(..., description="Chat ID to send alerts to")

    # Detection thresholds
    min_bet_size_usd: float = Field(
        default=100.0,
        description="Minimum bet size in USD to trigger alert"
    )
    max_price_threshold: float = Field(
        default=0.25,
        description="Maximum token price to consider 'high upside' (0.25 = 4x potential)"
    )
    min_account_age_hours: float = Field(
        default=0,
        description="Minimum account age in hours (0 = brand new)"
    )
    max_account_age_hours: float = Field(
        default=168,
        description="Maximum account age in hours to be considered 'new' (168 = 1 week)"
    )

    # Scanning
    scan_interval_seconds: int = Field(
        default=60,
        description="How often to scan for new trades (seconds)"
    )
    trades_per_scan: int = Field(
        default=500,
        description="Number of trades to fetch per scan"
    )

    # Database
    database_path: str = Field(
        default="data/sniffer.db",
        description="Path to SQLite database"
    )

    # API endpoints
    polymarket_data_api: str = Field(
        default="https://data-api.polymarket.com",
        description="Polymarket Data API base URL"
    )
    polymarket_gamma_api: str = Field(
        default="https://gamma-api.polymarket.com",
        description="Polymarket Gamma API base URL"
    )

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


def get_settings() -> Settings:
    """Get application settings."""
    return Settings()
