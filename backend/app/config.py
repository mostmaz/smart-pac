from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="SMARTPAC_", env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://smartpac:smartpac@localhost:5432/smartpac"
    # Dev-only default. Production must set SMARTPAC_SECRET_KEY; startup refuses the default when env=production.
    secret_key: str = "dev-only-change-me"
    env: str = "development"
    access_token_minutes: int = 60
    cors_origins: list[str] = ["http://localhost:3000"]
    # Rules not marked clinically approved are disabled when env=production.
    allow_unreviewed_rules: bool = True
    hospital_name: str = "Demo Hospital"


settings = Settings()

# Hosting providers (e.g. Render) give "postgres://" or "postgresql://" URLs; use the psycopg 3 driver.
for _prefix in ("postgres://", "postgresql://"):
    if settings.database_url.startswith(_prefix):
        settings.database_url = "postgresql+psycopg://" + settings.database_url[len(_prefix):]

if settings.env == "production":
    if settings.secret_key == "dev-only-change-me":
        raise RuntimeError("SMARTPAC_SECRET_KEY must be set in production")
    settings.allow_unreviewed_rules = False
