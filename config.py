import os
from dotenv import load_dotenv
import logging

load_dotenv()

logger = logging.getLogger(__name__)


class Config:
    """Конфигурация приложения"""
    BOT_TOKEN: str = os.getenv("BOT_TOKEN")
    BOT_USERNAME: str = os.getenv("BOT_USERNAME", "").lstrip('@')
    ADMIN_ID: int = int(os.getenv("ADMIN_ID", "0") or 0)

    _channel_id_str = os.getenv("CHANNEL_ID", "-1001234567890")
    try:
        CHANNEL_ID: int = int(_channel_id_str)
    except ValueError:
        CHANNEL_ID: int = int(_channel_id_str) if _channel_id_str.startswith('-') else -int(_channel_id_str)

    CHANNEL_USERNAME: str = os.getenv("CHANNEL_USERNAME", "channel_name").lstrip('@')
    DATABASE_PATH: str = os.getenv("DATABASE_PATH", "./data/users.db")
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")

    # CRM
    BITRIX_WEBHOOK: str = os.getenv("BITRIX_WEBHOOK", "")
    BITRIX_ENABLED: bool = os.getenv("BITRIX_ENABLED", "false").lower() == "true"

    AMOCRM_API_URL: str = os.getenv("AMOCRM_API_URL", "")
    AMOCRM_API_TOKEN: str = os.getenv("AMOCRM_API_TOKEN", "")
    AMOCRM_ENABLED: bool = os.getenv("AMOCRM_ENABLED", "false").lower() == "true"

    @staticmethod
    def validate():
        """Проверка обязательных переменных"""
        if not Config.BOT_TOKEN:
            raise ValueError("BOT_TOKEN не установлен в .env файле")
        if not Config.CHANNEL_ID:
            raise ValueError("CHANNEL_ID не установлен в .env файле")

        logger.info(
            "Configuration loaded: bot_username=%s, channel_id=%s, channel_username=%s, "
            "database=%s, bitrix_enabled=%s, amocrm_enabled=%s",
            f"@{Config.BOT_USERNAME}" if Config.BOT_USERNAME else "(not set)",
            Config.CHANNEL_ID,
            f"@{Config.CHANNEL_USERNAME}" if Config.CHANNEL_USERNAME else "(not set)",
            Config.DATABASE_PATH,
            Config.BITRIX_ENABLED,
            Config.AMOCRM_ENABLED,
        )
