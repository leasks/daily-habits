from datetime import time
from decimal import Decimal
from os import environ
from typing import Literal
from zoneinfo import ZoneInfo

from dotenv import load_dotenv
from pydantic import BaseModel, Field, SecretStr, field_validator


class Settings(BaseModel):
    preferred_name: str = Field(default="Stephen", max_length=50)
    response_mode: Literal["quiet", "balanced", "chief"] = "balanced"
    classification_model: str = ""
    conversational_model: str = ""
    context_chars: int = Field(default=1800, ge=100, le=6000)
    response_tokens: int = Field(default=4096, ge=128, le=8192)
    ai_timeout: int = Field(default=35, ge=2, le=120)
    monthly_budget: Decimal = Field(default=Decimal(0), ge=0)
    telegram_user_id: int = Field(gt=0)
    telegram_bot_token: SecretStr = SecretStr("")
    transport: Literal["polling", "webhook"] = "polling"
    webhook_secret: SecretStr = SecretStr("")
    timezone: str = "Europe/London"
    morning: str = "06:45"
    evening: str = "20:30"
    weekly: str = "18:00"
    weekly_day: int = Field(default=6, ge=0, le=6)
    energy_check: bool = False
    coaching: bool = False
    openai_api_key: SecretStr = SecretStr("")
    llm_model: str = "gpt-4.1-mini"
    transcription_model: str = "gpt-4o-mini-transcribe"
    daily_budget: Decimal = Field(default=Decimal(0), ge=0)
    request_reserve: Decimal = Field(default=Decimal("0.05"), gt=0)
    input_usd_per_million: Decimal | None = Field(default=None, ge=0)
    output_usd_per_million: Decimal | None = Field(default=None, ge=0)
    voice_usd_per_minute: Decimal | None = Field(default=None, ge=0)
    voice_seconds: int = Field(default=180, gt=0, le=600)
    voice_bytes: int = Field(default=5000000, gt=0, le=20000000)
    raw_days: int = Field(default=30, ge=1)
    calendar_include: str = ""
    calendar_exclude: str = ""
    ics_subscription_url: SecretStr = SecretStr("")
    icloud_username: SecretStr = SecretStr("")
    icloud_password: SecretStr = SecretStr("")
    categories: str = ""
    projects: str = "Aurora"

    @field_validator("morning", "evening", "weekly")
    @classmethod
    def schedule(cls, v):
        if v != "off" and time.fromisoformat(v).strftime("%H:%M") != v:
            raise ValueError("Expected HH:MM or off")
        return v

    @property
    def zone(self):
        return ZoneInfo(self.timezone)

    @classmethod
    def load(cls):
        load_dotenv("/etc/aurora/aurora.env", interpolate=False)
        return cls(
            **{
                key: environ[key.upper()]
                for key in cls.model_fields
                if key.upper() in environ
            }
        )
