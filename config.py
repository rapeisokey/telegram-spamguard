from dataclasses import dataclass, field
from os import getenv
from dotenv import load_dotenv

load_dotenv()


def _int_set(env_var: str) -> set[int]:
    raw = getenv(env_var, "")
    return {int(x.strip()) for x in raw.split(",") if x.strip().lstrip("-").isdigit()}


@dataclass
class Config:
    BOT_TOKEN: str = field(default_factory=lambda: getenv("BOT_TOKEN", ""))
    CHANNEL_ID: int = field(default_factory=lambda: int(getenv("CHANNEL_ID", "0")))
    GROUP_ID: int = field(default_factory=lambda: int(getenv("GROUP_ID", "0")))
    TRUSTED_IDS: set[int] = field(default_factory=lambda: _int_set("TRUSTED_IDS"))
    MAX_MESSAGES: int = field(default_factory=lambda: int(getenv("MAX_MESSAGES", "3")))
    WINDOW_SECONDS: int = field(default_factory=lambda: int(getenv("WINDOW_SECONDS", "60")))
    MUTE_SECONDS: int = field(default_factory=lambda: int(getenv("MUTE_SECONDS", "600")))
    BAN_AFTER_VIOLATIONS: int = field(default_factory=lambda: int(getenv("BAN_AFTER_VIOLATIONS", "3")))
    CHANNEL_FLOOD_THRESHOLD: int = field(default_factory=lambda: int(getenv("CHANNEL_FLOOD_THRESHOLD", "3")))


config = Config()
