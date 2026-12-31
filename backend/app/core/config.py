import base64
import json
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    environment: Literal["dev", "test", "production"] = "dev"
    database_url: str = "postgresql+psycopg://mail:mail@localhost:5433/mail"
    public_base_url: str = "http://localhost:8000"
    dashboard_url: str = "http://localhost:3000"

    secret_key: str
    token_key: str
    recipient_hmac_key: str
    recipient_enc_key: str

    google_client_secrets_file: str | None = None
    google_client_id: str | None = None
    google_client_secret: str | None = None

    dev_login_enabled: bool = False
    # Chrome extension ids allowed to sign in. Empty means any extension, for local development
    # with an unpacked extension whose id varies; production must list ids explicitly.
    allowed_extension_ids: list[str] = []
    # While the extension reports that the sender is looking at a message, opens are not theirs
    # to count (PRD 4.2). Also how far back an already recorded open is relabelled.
    sender_view_window_seconds: int = 60
    session_ttl_hours: int = 24 * 14
    # A recipient event on a message still `prepared` after this long means it was sent
    # without the extension observing it (PRD section 4.3). Earlier events are the sender's own.
    infer_sent_after_seconds: int = 120

    # Sent-copy cleaning (PRD 4.2). Gmail only files a message under Sent once its Undo Send
    # window has passed, so the job retries at these delays (seconds after the send is seen).
    sent_copy_cleaning_enabled: bool = True
    sent_copy_retry_delays: list[int] = [8, 20, 45, 120]
    # A cleaning job still unfinished after this long is given up on and marked failed.
    sent_copy_give_up_hours: int = 24

    # Plan limits (PRD 6). Tracked sends per calendar month; past the limit emails go out
    # untracked. The hourly limit applies to every plan and is an abuse control, not a quota.
    free_monthly_limit: int = 100
    pro_monthly_limit: int = 5000
    hourly_send_limit: int = 20
    # Link destinations that are never tracked or redirected to (a domain covers its subdomains).
    blocked_link_domains: list[str] = []
    # Google Safe Browsing lookups for link destinations. Off when no key is set.
    safe_browsing_api_key: str | None = None
    # Registration waits at most this long; no answer means "not flagged" (checked again later).
    safe_browsing_timeout_seconds: float = 0.7
    # How often the sweep re-checks links in emails sent within `link_recheck_days`.
    link_recheck_interval_minutes: int = 60
    link_recheck_days: int = 14

    # Housekeeping (see app.services.maintenance). 0 turns the in-process timer off; the same
    # work can then be run from cron with `python -m scripts.sweep`.
    # Local file for coarse recipient locations; see scripts/update_geoip.py. Optional.
    geoip_db_path: str = "app/data/geo/dbip-city-lite.mmdb"
    sweep_interval_seconds: int = 300
    # A draft registered but never seen sent, and with no recipient activity, after this long.
    prepared_retention_days: int = 30
    cancelled_retention_days: int = 7

    # Alert emails for whoever runs the service (see app.services.alerts and scripts/monitor.py).
    # Off unless both a recipient and a mail server are set.
    alert_email_to: list[str] = []
    alert_email_from: str | None = None
    smtp_host: str | None = None
    smtp_port: int = 587  # 465 uses TLS from the first byte; other ports upgrade with STARTTLS
    smtp_starttls: bool = True
    smtp_username: str | None = None
    smtp_password: str | None = None
    # The same unexpected error is emailed at most once in this long.
    alert_error_quiet_minutes: int = 30
    # Monitor (scripts/monitor.py): what it watches and when the daily summary goes out.
    monitor_api_url: str = "http://localhost:8000/healthz"
    monitor_dashboard_url: str | None = None
    monitor_interval_seconds: int = 60
    monitor_backup_dir: str | None = None
    monitor_backup_max_age_hours: int = 26
    monitor_disk_path: str = "/"
    monitor_disk_min_percent_free: int = 15
    monitor_state_path: str = "monitor-state.json"
    monitor_digest_hour_utc: int = 3  # 03:00 UTC is 08:30 in India

    @model_validator(mode="after")
    def _validate(self) -> "Settings":
        if self.environment == "production" and self.dev_login_enabled:
            raise ValueError("DEV_LOGIN_ENABLED must be false in production")
        if self.environment == "production" and not self.allowed_extension_ids:
            raise ValueError("ALLOWED_EXTENSION_IDS must be set in production")
        if self.environment == "production":
            for name in ("public_base_url", "dashboard_url"):
                if not getattr(self, name).startswith("https://"):
                    raise ValueError(f"{name.upper()} must be an https:// address in production")
        for name in ("secret_key", "token_key", "recipient_hmac_key"):
            if len(getattr(self, name)) < 32:
                raise ValueError(f"{name.upper()} must be at least 32 characters")
        if len(self.recipient_enc_key_bytes) != 32:
            raise ValueError("RECIPIENT_ENC_KEY must be base64url of exactly 32 bytes")
        if self.google_client_secrets_file and not self.google_client_id:
            data = json.loads(Path(self.google_client_secrets_file).read_text())["web"]
            self.google_client_id = data["client_id"]
            self.google_client_secret = data["client_secret"]
        return self

    @property
    def recipient_enc_key_bytes(self) -> bytes:
        return base64.urlsafe_b64decode(self.recipient_enc_key)

    @property
    def is_production(self) -> bool:
        return self.environment == "production"

    @property
    def google_redirect_uri(self) -> str:
        return f"{self.public_base_url}/v1/auth/google/callback"


@lru_cache
def get_settings() -> Settings:
    return Settings()
