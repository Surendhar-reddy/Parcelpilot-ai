"""
Central configuration for the ParcelPilot AI backend.

Loads settings from environment variables (.env). Never hard-code
API keys or business constants here -- business constants that come
from the candidate data pack (e.g. the dataset reference time) are
read from the data pack itself during ingestion and cached in the
database, NOT hard-coded in this file. The only exception is the
raw string fallback below, used solely if ingestion has not yet run.
"""
from __future__ import annotations

import os
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent.parent  # parcelpilot-ai/
BACKEND_DIR = Path(__file__).resolve().parent       # parcelpilot-ai/backend/


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=str(BASE_DIR / ".env"), extra="ignore")

    # --- LLM provider (configurable, no hard-coded keys) ---
    llm_provider: str = "gemini"             # "gemini"
    gemini_api_key: str | None = None
    llm_model: str = "gemini-2.5-flash"

    # --- Paths ---
    candidate_data_dir: Path = BASE_DIR / "candidate_data"
    sqlite_path: Path = BACKEND_DIR / "database" / "parcelpilot.db"
    vector_store_path: Path = BACKEND_DIR / "rag" / "chunks.json"

    # --- App ---
    app_env: str = "development"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # --- Agent loop ---
    max_agent_iterations: int = 6

    def resolve_path(self, value: Path) -> Path:
        return value if value.is_absolute() else BASE_DIR / value

    @property
    def resolved_candidate_data_dir(self) -> Path:
        return self.resolve_path(self.candidate_data_dir)


settings = Settings()
