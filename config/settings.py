from pydantic_settings import BaseSettings
from pathlib import Path


class Settings(BaseSettings):
    # Anthropic
    anthropic_api_key: str = ""

    # Agent identity
    agent_name: str = "Felix"
    agent_company: str = "The Masinov Company"
    agent_owner: str = "Owner"

    # Telegram
    telegram_bot_token: str = ""
    telegram_owner_chat_id: str = ""

    # Stripe
    stripe_secret_key: str = ""
    stripe_webhook_secret: str = ""
    stripe_price_id_info_product: str = ""

    # Web
    web_host: str = "0.0.0.0"
    web_port: int = 8000
    web_base_url: str = "http://localhost:8000"

    # Marketplace
    marketplace_commission_rate: float = 0.10
    marketplace_creator_monthly_fee: float = 20.0

    # Crypto
    eth_wallet_address: str = ""

    # Paths
    data_dir: str = "./data"
    memory_dir: str = "./data/memory"
    daily_notes_dir: str = "./data/daily_notes"

    model_config = {"env_file": ".env", "extra": "ignore"}

    def ensure_dirs(self):
        for d in [self.data_dir, self.memory_dir, self.daily_notes_dir,
                  "./data/products", "./data/marketplace"]:
            Path(d).mkdir(parents=True, exist_ok=True)


settings = Settings()
settings.ensure_dirs()
