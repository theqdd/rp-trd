from pydantic_settings import BaseSettings
from pydantic import Field
from typing import Literal


class Settings(BaseSettings):
    # AI
    hydra_api_key: str = Field(..., env="HYDRA_API_KEY")
    hydra_base_url: str = Field("https://api.hydraai.ru/v1", env="HYDRA_BASE_URL")
    hydra_model: str = Field("claude-sonnet-4.6", env="HYDRA_MODEL")

    # Bybit
    bybit_api_key: str = Field("", env="BYBIT_API_KEY")
    bybit_api_secret: str = Field("", env="BYBIT_API_SECRET")
    bybit_testnet: bool = Field(False, env="BYBIT_TESTNET")

    # MEXC
    mexc_api_key: str = Field("", env="MEXC_API_KEY")
    mexc_api_secret: str = Field("", env="MEXC_API_SECRET")

    # Telegram
    tg_bot_token: str = Field("", env="TG_BOT_TOKEN")
    tg_chat_id: str = Field("", env="TG_CHAT_ID")

    # Database
    postgres_url: str = Field(..., env="POSTGRES_URL")
    redis_url: str = Field("redis://localhost:6379/0", env="REDIS_URL")

    # App
    secret_key: str = Field("change_me", env="SECRET_KEY")
    node_env: Literal["development", "production"] = Field("development", env="NODE_ENV")

    # Trading config
    trading_pairs: list[str] = ["ETHUSDT", "TONUSDT"]
    # MEXC futures использует нижнее подчёркивание: ETH_USDT
    mexc_symbol_map: dict[str, str] = {"ETHUSDT": "ETH_USDT", "TONUSDT": "TON_USDT"}
    max_position_usdt: float = 80.0
    max_position_pct: float = 0.25
    max_daily_loss_pct: float = 0.05
    daily_profit_target: float = 0.12
    max_open_positions: int = 3
    daily_trade_limit: int = 20
    min_rr_ratio: float = 1.5
    default_leverage: int = 40
    agent_cycle_seconds: int = 30
    spread_alert_pct: float = 0.15
    spread_arb_pct: float = 0.30

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        extra = "ignore"


settings = Settings()
