from datetime import date, time
from decimal import Decimal
from os import environ
from typing import Literal
from zoneinfo import ZoneInfo

from dotenv import load_dotenv
from pydantic import BaseModel, Field, SecretStr, field_validator


class Settings(BaseModel):
    builder_enabled: bool = False
    builder_execution_enabled: bool = False
    builder_auth_mode: Literal["disabled", "chatgpt", "api_key"] = "disabled"
    builder_allow_api_fallback: bool = False
    builder_scheduled_enabled: bool = False
    builder_max_concurrent: int = Field(default=1, ge=1, le=1)
    builder_max_jobs_per_night: int = Field(default=1, ge=0, le=5)
    builder_monthly_jobs: int = Field(default=10, ge=0, le=100)
    builder_window_start: time = time(0)
    builder_window_end: time = time(5)
    builder_max_runtime_minutes: int = Field(default=30, ge=1, le=60)
    preferred_name: str = Field(default="Stephen", max_length=50)
    cos_dispatch_mode: Literal["legacy", "tools"] = "legacy"
    privacy_mode: Literal["strict", "balanced", "trusted"] = "strict"
    privacy_allow_one_time_override: bool = True
    privacy_override_timeout_minutes: int = Field(default=10, ge=1, le=120)
    cos_project_labels: str = ""
    engineering_profile_enabled: bool = False
    cos_objective_context: bool = False
    cos_acknowledgement_mode: Literal["local", "selective", "always"] = "local"
    cos_acknowledgement_daily_cap: Decimal = Field(default=Decimal(0), ge=0)
    response_mode: Literal["quiet", "balanced", "chief"] = "balanced"
    ai_processing_mode: Literal["legacy", "local", "smart", "ai_first"] = "legacy"
    reasoning_model: str = ""
    review_model: str = ""
    reasoning_context_chars: int = Field(default=8000, ge=1000, le=24000)
    workday_ai_enabled: bool = False
    workday_ai_context: Literal["aggregates"] = "aggregates"
    briefing_ai_enabled: bool = False
    voice_enabled: bool = True
    conversation_daily_cap: Decimal = Field(default=Decimal(0), ge=0)

    @field_validator("ai_processing_mode", mode="before")
    @classmethod
    def normalise_ai_mode(cls, value):
        return value.casefold() if isinstance(value, str) else value

    classification_model: str = ""
    conversational_model: str = ""
    context_chars: int = Field(default=1800, ge=100, le=6000)
    response_tokens: int = Field(default=4096, ge=128, le=8192)
    ai_timeout: int = Field(default=35, ge=2, le=120)
    monthly_budget: Decimal = Field(default=Decimal(0), ge=0)
    telegram_user_id: int = Field(gt=0)
    telegram_bot_token: SecretStr = SecretStr("")
    transport: Literal["polling", "webhook"] = "polling"
    telegram_poll_timeout: int = Field(default=25, ge=1, le=50)
    telegram_poll_read_timeout: int = Field(
        default=40, ge=6, le=180, validate_default=True
    )
    telegram_poll_connect_timeout: int = Field(default=40, ge=1, le=120)
    telegram_poll_keepalive: bool = True
    telegram_poll_diagnostics: bool = True
    ai_diagnostics_enabled: bool = True

    @field_validator("telegram_poll_read_timeout")
    @classmethod
    def poll_margin(cls, value, info):
        if value < info.data.get("telegram_poll_timeout", 0) + 5:
            raise ValueError("Allow five seconds above the long poll")
        return value

    webhook_secret: SecretStr = SecretStr("")
    timezone: str = "Europe/London"
    morning: str = "06:45"
    evening: str = "20:30"
    adviser_ai_enabled: bool = False
    adviser_question_context: Literal["intent_only", "screened_personal"] = (
        "intent_only"
    )
    planning_context_mode: Literal["aggregates", "approved_personal"] = "aggregates"
    planning_ai_enabled: bool = False
    council_ai_enabled: bool = False
    engineering_diagnostics: bool = False
    productivity_context: bool = False
    professional_questions: bool = False
    evaluation_max_usd: Decimal = Field(default=0, ge=0)
    board_ai_enabled: bool = False
    adviser_context_mode: Literal["aggregates", "approved_personal"] = "aggregates"
    board_context_mode: Literal["aggregates", "approved_personal"] = "aggregates"
    board_enabled: bool = False
    board_day: int = Field(default=6, ge=0, le=6)
    board_time: str = "18:00"
    board_max_priorities: int = Field(default=3, ge=1, le=3)
    specialists_disabled: str = ""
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

    workday_enabled: bool = False
    workday_prompt: str = "17:30"
    workday_start: time = time(9)
    workday_end: time = time(17)
    workday_days: str = "0,1,2,3,4"
    workday_exclude: str = ""
    workday_include: str = ""
    workday_categories: str = ""
    quiet_start: str = "off"
    quiet_end: str = "off"
    proactive_mode: Literal["off", "briefings_only", "balanced", "proactive"] = (
        "briefings_only"
    )
    idea_advice_enabled: bool = False
    portfolio_attention: bool = False
    engineering_monitoring: bool = False
    project_interruptions: bool = False
    incident_interruptions: bool = False
    personal_holiday_prompts: bool = False
    discretionary_limit: int = Field(default=2, ge=0, le=8)
    incident_threshold: int = Field(default=5, ge=3, le=1000)
    proactive_interval_minutes: int = Field(default=15, ge=5, le=60)
    proactive_cooldown_minutes: int = Field(default=180, ge=60, le=1440)
    preparation_minutes: int = Field(default=15, ge=0, le=180)
    transition_minutes: int = Field(default=10, ge=0, le=120)
    cos_proactive_aggregates: bool = False
    cos_proactive_ai_enabled: bool = False
    cos_proactive_ai_times: str = "11:30,16:30"

    @field_validator("cos_proactive_ai_times")
    @classmethod
    def assessment_times(cls, v):
        slots = v.split(",")
        if (
            len(slots) > 2
            or len(set(slots)) != len(slots)
            or any(time.fromisoformat(t).strftime("%H:%M") != t for t in slots)
        ):
            raise ValueError("Choose one or two distinct local HH:MM times")
        return v

    proactive_daily_cap: Decimal = Field(default=Decimal(0), ge=0)

    @field_validator("proactive_mode", mode="before")
    @classmethod
    def normalise_proactive(cls, value):
        return value.lower() if isinstance(value, str) else value

    daily_notification_limit: int = Field(default=4, ge=0, le=10)
    email_alerts_enabled: bool = False
    email_alerts_mode: Literal["urgent", "important"] = "important"
    email_alerts_max_per_day: int = Field(default=3, ge=0, le=10)
    email_alerts_urgent_max_per_day: int = Field(default=0, ge=0, le=5)
    email_alerts_group_minutes: int = Field(default=15, ge=0, le=120)
    email_alerts_during_holiday: bool = True
    email_alerts_sensitive_mode: Literal["generic", "off"] = "generic"
    email_ai_enabled: bool = False
    opportunity_ai_enabled: bool = False
    mailopoly_enabled: bool = False
    mailopoly_api_key: SecretStr = SecretStr("")
    mailopoly_mcp_url: Literal[
        "https://mcp.mailopoly.com", "https://mcp.mailopoly.com/"
    ] = "https://mcp.mailopoly.com"
    mailopoly_allowed_accounts: str = ""
    mailopoly_email_only_account: str = ""
    mailopoly_search_verified: bool = False
    mailopoly_scheduled: bool = False
    mailopoly_sync_interval_minutes: int = Field(default=60, ge=15, le=1440)
    mailopoly_initial_lookback_days: int = Field(default=7, ge=1, le=30)
    mailopoly_max_messages_per_sync: int = Field(default=50, ge=1, le=500)
    mailopoly_content_mode: Literal["metadata", "snippet"] = "metadata"
    mailopoly_retention_days: int = Field(default=30, ge=1, le=365)
    mailopoly_exclude_senders: str = ""
    mailopoly_exclude_domains: str = ""
    mailopoly_exclude_categories: str = ""
    mailopoly_include_bulk: bool = False

    @field_validator(
        "board_time",
        "morning",
        "evening",
        "weekly",
        "workday_prompt",
        "quiet_start",
        "quiet_end",
    )
    @classmethod
    def schedule(cls, v):
        if v != "off" and time.fromisoformat(v).strftime("%H:%M") != v:
            raise ValueError("Expected HH:MM or off")
        return v

    @field_validator("builder_allow_api_fallback")
    @classmethod
    def prohibit_fallback(cls, value):
        if value:
            raise ValueError("Automatic API fallback is unsupported")
        return False

    @field_validator("builder_window_start", "builder_window_end")
    @classmethod
    def wall_clock(cls, value):
        if value.tzinfo or value.second or value.microsecond:
            raise ValueError("Use London HH:MM")
        return value

    @field_validator("workday_days", "workday_include", "workday_exclude")
    @classmethod
    def work_schedule(cls, value, info):
        parts = [x.strip() for x in value.split(",") if x.strip()]
        if info.field_name == "workday_days":
            if any(x not in set("0123456") for x in parts):
                raise ValueError("Use weekdays 0 to 6")
        else:
            parts = [date.fromisoformat(x).isoformat() for x in parts]
        return ",".join(parts)

    @field_validator("workday_categories")
    @classmethod
    def work_labels(cls, value):
        if value:
            names = [x.strip() for x in value.split(",")]
            if (
                len(names) != 10
                or len(set(names)) != 10
                or not all(0 < len(x) <= 50 and x.isprintable() for x in names)
            ):
                raise ValueError("Supply ten unique short labels")
        return value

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
