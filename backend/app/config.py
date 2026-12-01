from functools import lru_cache

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # Repo-root .env when running from backend/, local .env otherwise; real env vars win.
    model_config = SettingsConfigDict(env_file=("../.env", ".env"), extra="ignore")

    database_url: str = "postgresql+psycopg://chapterlab:chapterlab@localhost:5432/chapterlab"
    app_version: str = "dev"
    render_git_commit: str | None = None
    public_origin: str = ""
    cookie_secure: bool = True
    session_hours: int = 12
    # Public sign up page; set ALLOW_SIGNUP=false to go back to admin seeded accounts only.
    allow_signup: bool = True

    # Generation
    provider_mode: str = "chain"  # "chain" (real providers) or "stub" (tests/CI)
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    groq_api_key: str = ""
    groq_model: str = "openai/gpt-oss-120b"
    openrouter_api_key: str = ""
    fallback_enabled: bool = True
    # Laptop agent (deploy/agent): the Antigravity CLI behind a bridge, tried before the APIs.
    agent_bridge_url: str = ""
    agent_bridge_token: str = ""
    agent_models: str = "gemini-4-hydrogen-medium,gemini-4-neon-medium"
    agent_timeout: float = 170.0
    generations_per_hour: int = 5
    global_daily_generation_cap: int = 200
    # Characters sent to the AI per study pack. Bigger lessons are split into study parts.
    max_notes_chars: int = 12000
    # Storage limits sized for long readings (a 600 page casebook is roughly 1.5M characters).
    max_material_chars: int = 2_000_000
    max_lesson_chars: int = 6_000_000
    max_materials_per_lesson: int = 40
    # Imported sources (app/sources): CORE API v3; "stub" serves placeholder records offline.
    source_mode: str = "live"
    core_api_key: str = ""
    source_searches_per_hour: int = 30
    max_source_chars: int = 300_000
    # Backup directory and automatic backup schedule (mounted volume in Compose).
    backup_dir: str = ""
    auto_backup_enabled: bool = True
    auto_backup_interval_hours: int = 24
    backup_retention_count: int = 14

    @field_validator("database_url")
    @classmethod
    def use_psycopg_driver(cls, v: str) -> str:
        # Neon/Render hand out postgresql:// URLs; SQLAlchemy needs the psycopg 3 driver name.
        for prefix in ("postgres://", "postgresql://"):
            if v.startswith(prefix):
                return "postgresql+psycopg://" + v[len(prefix) :]
        return v

    @property
    def version(self) -> str:
        return self.render_git_commit or self.app_version


@lru_cache
def get_settings() -> Settings:
    return Settings()
