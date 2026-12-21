"""Environment-driven configuration for Shorts Studio Pro."""

from __future__ import annotations

import os
import secrets
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    app_name: str
    base_url: str
    data_dir: Path
    tiktok_client_key: str
    tiktok_client_secret: str
    tiktok_scopes: str
    admin_password: str
    api_key: str
    session_secret: str
    verify_filename: str
    verify_content: str
    scheduler_poll_seconds: int = 20

    @property
    def redirect_uri(self) -> str:
        return f"{self.base_url.rstrip('/')}/auth/tiktok/callback"

    @property
    def db_path(self) -> Path:
        return self.data_dir / "studio.db"

    @property
    def uploads_dir(self) -> Path:
        return self.data_dir / "uploads"


def load_settings() -> Settings:
    data_dir = Path(os.getenv("DATA_DIR", "./data")).resolve()
    data_dir.mkdir(parents=True, exist_ok=True)
    (data_dir / "uploads").mkdir(parents=True, exist_ok=True)

    secret_file = data_dir / ".session_secret"
    env_secret = os.getenv("SESSION_SECRET", "").strip()
    if env_secret:
        session_secret = env_secret
    elif secret_file.is_file():
        session_secret = secret_file.read_text(encoding="utf-8").strip()
    else:
        session_secret = secrets.token_urlsafe(32)
        secret_file.write_text(session_secret, encoding="utf-8")

    return Settings(
        app_name=os.getenv("APP_NAME", "Shorts Studio Pro").strip() or "Shorts Studio Pro",
        base_url=os.getenv("BASE_URL", "https://studio.pingbook.co").strip().rstrip("/"),
        data_dir=data_dir,
        tiktok_client_key=os.getenv("TIKTOK_CLIENT_KEY", "").strip(),
        tiktok_client_secret=os.getenv("TIKTOK_CLIENT_SECRET", "").strip(),
        tiktok_scopes=os.getenv(
            "TIKTOK_SCOPES",
            "user.info.basic,user.info.profile,user.info.stats,video.list,video.publish,video.upload",
        ).strip(),
        admin_password=os.getenv("STUDIO_ADMIN_PASSWORD", "").strip(),
        api_key=os.getenv("STUDIO_API_KEY", "").strip(),
        session_secret=session_secret,
        verify_filename=os.getenv("TIKTOK_VERIFY_FILENAME", "").strip(),
        verify_content=os.getenv("TIKTOK_VERIFY_CONTENT", "").strip(),
        scheduler_poll_seconds=max(5, int(os.getenv("SCHEDULER_POLL_SECONDS", "20"))),
    )
