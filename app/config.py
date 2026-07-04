"""
config.py
---------
Centralized application configuration.

Why this file exists:
Instead of scattering os.getenv() calls across every file (routes.py, ai_service.py, etc.),
we load all environment variables ONCE here into a single typed object.
Every other file imports `settings` from here.

This is a common production pattern because:
1. It gives you autocomplete + type checking for config values.
2. If an env var is missing, the app fails fast at startup (not mid-request).
3. It's a single source of truth — easy to explain in interviews.
"""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # ---- Database ----
    DATABASE_URL: str

    # ---- AI Provider (Gemini - free tier) ----
    GEMINI_API_KEY: str
    GEMINI_MODEL: str = "gemini-1.5-flash"

    # ---- Auth ----
    # JWT_SECRET_KEY signs every login token. Keep this secret and random -
    # if it leaks, anyone could forge valid login tokens for any user.
    JWT_SECRET_KEY: str
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = 1440  # 24 hours

    # A secret code a user must supply during registration to become an admin.
    # Prevents random signups from granting themselves support-staff access.
    ADMIN_SECRET_CODE: str

    # ---- App ----
    APP_ENV: str = "development"

    # This tells pydantic-settings to read values from a `.env` file
    # located in the backend/ root directory, using UTF-8 encoding.
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")


# Create ONE global settings instance.
# Every other module does: `from app.config import settings`
settings = Settings()
