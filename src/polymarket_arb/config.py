import logging
import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)


@dataclass
class Settings:
    anthropic_api_key: str | None
    polymarket_private_key: str | None
    slack_webhook_url: str | None


def _warn_if_missing(name: str, value: str | None) -> str | None:
    if not value:
        logger.warning("Environment variable %s is not set", name)
    return value


def load_settings() -> Settings:
    return Settings(
        anthropic_api_key=_warn_if_missing(
            "ANTHROPIC_API_KEY", os.environ.get("ANTHROPIC_API_KEY")
        ),
        polymarket_private_key=_warn_if_missing(
            "POLYMARKET_PRIVATE_KEY", os.environ.get("POLYMARKET_PRIVATE_KEY")
        ),
        slack_webhook_url=_warn_if_missing(
            "SLACK_WEBHOOK_URL", os.environ.get("SLACK_WEBHOOK_URL")
        ),
    )


settings = load_settings()
