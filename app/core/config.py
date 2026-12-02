import os
import re
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from dotenv import load_dotenv

load_dotenv()

_MIN_PRODUCTION_SECRET_LENGTH = 32
_MIN_PRODUCTION_SECRET_UNIQUE_CHARACTERS = 8


def _is_local_url(value: str) -> bool:
  try:
    hostname = (urlsplit(value).hostname or "").lower()
  except ValueError:
    return False
  return hostname in {"localhost", "127.0.0.1", "::1"}


def _is_strong_production_secret(value: str) -> bool:
  return (
      len(value) >= _MIN_PRODUCTION_SECRET_LENGTH
      and len(set(value)) >= _MIN_PRODUCTION_SECRET_UNIQUE_CHARACTERS
  )


def _with_localhost_alias(origin: str) -> str | None:
  parsed = urlsplit(origin)
  if parsed.hostname not in {"localhost", "127.0.0.1"}:
    return None

  alias_host = "127.0.0.1" if parsed.hostname == "localhost" else "localhost"
  netloc = alias_host
  if parsed.port:
    netloc = f"{netloc}:{parsed.port}"
  if parsed.username or parsed.password:
    auth = parsed.username or ""
    if parsed.password:
      auth = f"{auth}:{parsed.password}"
    netloc = f"{auth}@{netloc}"
  return urlunsplit((parsed.scheme, netloc, parsed.path, parsed.query, parsed.fragment))


def _parse_cors_allow_origins(raw_value: str | None, fallback_origin: str) -> list[str]:
  origins = [
      origin.strip()
      for origin in (raw_value or fallback_origin).split(",")
      if origin.strip()
  ]
  if "*" in origins:
    raise ValueError("CORS_ALLOW_ORIGINS cannot contain '*' when credentials are enabled")

  if raw_value is None:
    localhost_alias = _with_localhost_alias(fallback_origin)
    if localhost_alias and localhost_alias not in origins:
      origins.append(localhost_alias)

  return origins


def _parse_cors_allow_origin_regex(raw_value: str | None) -> str | None:
  origin_regex = (raw_value or "").strip()
  if not origin_regex:
    return None
  try:
    re.compile(origin_regex)
  except re.error as exc:
    raise ValueError("CORS_ALLOW_ORIGIN_REGEX must be a valid regex") from exc
  return origin_regex


def _parse_app_env(raw_value: str | None) -> str:
  env = (raw_value or "dev").strip().lower()
  if env == "development":
    env = "dev"
  allowed_envs = {"dev", "preview", "develop", "production"}
  if env not in allowed_envs:
    raise ValueError(f"APP_ENV must be one of {sorted(allowed_envs)}")
  return env


def _normalize_asyncpg_database_url(database_url: str) -> str:
  if not database_url.startswith("postgresql+asyncpg://"):
    return database_url

  parsed_url = urlsplit(database_url)
  query_params = parse_qsl(parsed_url.query, keep_blank_values=True)
  normalized_query_params = [
      (key, {"true": "require", "false": "disable"}.get(value.lower(), value))
      if key == "ssl"
      else (key, value)
      for key, value in query_params
  ]
  return urlunsplit(parsed_url._replace(query=urlencode(normalized_query_params)))


def _default_linkedin_redirect_uri() -> str:
  public_api_base_url = os.getenv("PUBLIC_API_BASE_URL", "http://localhost:5001")
  return f"{public_api_base_url.rstrip('/')}/api/v1/auth/linkedin/callback"


_FRONTEND_ORIGIN = os.getenv("FRONTEND_ORIGIN", "http://localhost:3001")


def _default_linkedin_allowed_redirect_uris() -> str:
  frontend_callback = f"{_FRONTEND_ORIGIN.rstrip('/')}/auth/linkedin/callback"
  allowed_uris = [_default_linkedin_redirect_uri(), frontend_callback]
  frontend_alias = _with_localhost_alias(_FRONTEND_ORIGIN)
  if frontend_alias:
    allowed_uris.append(f"{frontend_alias.rstrip('/')}/auth/linkedin/callback")
  return ",".join(allowed_uris)


class Settings:
  APP_ENV: str = _parse_app_env(os.getenv("APP_ENV", os.getenv("ENVIRONMENT")))
  SECRET_KEY = os.getenv("SECRET_KEY", "secret")
  ALGORITHM = "HS256"
  ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "60"))
  REFRESH_TOKEN_EXPIRE_DAYS = int(os.getenv("REFRESH_TOKEN", "7"))
  FRONTEND_ORIGIN: str = _FRONTEND_ORIGIN
  PUBLIC_API_BASE_URL: str = os.getenv("PUBLIC_API_BASE_URL", "http://localhost:5001")
  CORS_ALLOW_ORIGINS: list[str] = _parse_cors_allow_origins(
      os.getenv("CORS_ALLOW_ORIGINS"),
      _FRONTEND_ORIGIN,
  )
  CORS_ALLOW_ORIGIN_REGEX: str | None = _parse_cors_allow_origin_regex(
      os.getenv("CORS_ALLOW_ORIGIN_REGEX"),
  )
  DATABASE_URL: str = _normalize_asyncpg_database_url(
      os.getenv("DATABASE_URL", "sqlite:///./test.db"),
  )
  DATABASE_URL_SYNC: str = os.getenv("DATABASE_URL_SYNC") or DATABASE_URL
  DEBUG: bool = os.getenv("DEBUG", "False").lower() in ("true", "1", "t")

  # Stripe API
  STRIPE_SECRET_KEY: str = os.getenv("STRIPE_SECRET_KEY", "")
  STRIPE_WEBHOOK_SECRET: str = os.getenv("STRIPE_WEBHOOK_SECRET", "")
  # Lookup keys définis dans le Dashboard Stripe (par environnement via .env)
  STRIPE_PRO_PRICE_LOOKUP_KEY: str = os.getenv("STRIPE_PRO_PRICE_LOOKUP_KEY", "jobai_pro_monthly")
  STRIPE_ENTERPRISE_PRICE_LOOKUP_KEY: str = os.getenv(
      "STRIPE_ENTERPRISE_PRICE_LOOKUP_KEY", "jobai_enterprise_monthly",
  )

  # Password reset and transactional email
  PASSWORD_RESET_SIGNING_KEY: str = os.getenv(
      "PASSWORD_RESET_SIGNING_KEY",
      os.getenv("JWT_SECRET", SECRET_KEY),
  )
  RESEND_API_KEY_SANDBOX: str = os.getenv("RESEND_API_KEY_SANDBOX", "")
  RESEND_API_KEY_PROD: str = os.getenv("RESEND_API_KEY_PROD", "")
  RESEND_API_KEY: str = os.getenv("RESEND_API_KEY", "")
  RESEND_FROM_EMAIL: str = os.getenv(
      "RESEND_FROM_EMAIL",
      "JobAI <onboarding@resend.dev>",
  )
  RESEND_TIMEOUT: float = float(os.getenv("RESEND_TIMEOUT", "10.0"))

  # LinkedIn OAuth
  LINKEDIN_CLIENT_ID: str = os.getenv("LINKEDIN_CLIENT_ID", "")
  LINKEDIN_CLIENT_SECRET: str = os.getenv("LINKEDIN_CLIENT_SECRET", "")
  LINKEDIN_REDIRECT_URI: str = os.getenv(
      "LINKEDIN_REDIRECT_URI",
      _default_linkedin_redirect_uri(),
  )
  LINKEDIN_ALLOWED_REDIRECT_URIS: tuple[str, ...] = tuple(
      uri.strip()
      for uri in os.getenv(
          "LINKEDIN_ALLOWED_REDIRECT_URIS",
          _default_linkedin_allowed_redirect_uris(),
      ).split(",")
      if uri.strip()
  )

  # LinkedIn scraper proxies — comma-separated list, e.g. "http://user:pass@host:port,http://..."
  # Leave empty in dev. Required in prod to avoid LinkedIn rate-limiting.
  LINKEDIN_PROXIES: list[str] | None = (
      [p.strip() for p in os.getenv("LINKEDIN_PROXIES", "").split(",") if p.strip()]
      or None
  )

  # S3 / MinIO storage
  S3_ENDPOINT_URL: str = os.getenv("S3_ENDPOINT_URL", "http://localhost:9000")
  S3_ACCESS_KEY: str = os.getenv("S3_ACCESS_KEY", "minioadmin")
  S3_SECRET_KEY: str = os.getenv("S3_SECRET_KEY", "minioadmin")
  S3_BUCKET_CVS: str = os.getenv("S3_BUCKET_CVS", "jobai-cvs")
  S3_BUCKET_AVATARS: str = os.getenv("S3_BUCKET_AVATARS", "jobai-avatars")
  S3_REGION: str = os.getenv("S3_REGION", "us-east-1")
  S3_PUBLIC_BASE_URL: str = os.getenv("S3_PUBLIC_BASE_URL", "http://localhost:9000")

  # ==========================================
  # AI PROVIDERS CONFIGURATION
  # ==========================================
  EMBEDDING_PROVIDER: str = os.getenv("EMBEDDING_PROVIDER", "ollama")
  LLM_PROVIDER: str = os.getenv("LLM_PROVIDER", "ollama")

  # Ollama — points to the Docker "ollama" service in Docker, localhost in pure local dev
  OLLAMA_BASE_URL: str = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
  OLLAMA_EMBEDDING_MODEL: str = os.getenv("OLLAMA_EMBEDDING_MODEL", "nomic-embed-text")
  OLLAMA_LLM_MODEL: str = os.getenv("OLLAMA_LLM_MODEL", "mistral:7b")
  OLLAMA_TIMEOUT: float = float(os.getenv("OLLAMA_TIMEOUT", "120.0"))

  # OpenAI — optional, only required when EMBEDDING_PROVIDER or LLM_PROVIDER is "openai"
  OPENAI_API_KEY: str | None = os.getenv("OPENAI_API_KEY") or None
  OPENAI_EMBEDDING_MODEL: str = os.getenv("OPENAI_EMBEDDING_MODEL", "text-embedding-3-small")
  OPENAI_LLM_MODEL: str = os.getenv("OPENAI_LLM_MODEL", "gpt-4o-mini")

  # Langfuse — LLM observability (self-hosted via docker-compose)
  LANGFUSE_SECRET_KEY: str | None = os.getenv("LANGFUSE_SECRET_KEY") or None
  LANGFUSE_PUBLIC_KEY: str | None = os.getenv("LANGFUSE_PUBLIC_KEY") or None
  LANGFUSE_HOST: str = os.getenv("LANGFUSE_HOST", "http://langfuse:3000")

  class Config:
      env_file = ".env"
      case_sensitive = True


_settings: Settings | None = None


def get_settings() -> Settings:
    """Returns the Settings singleton. Prefer this in new code."""
    global _settings
    if _settings is None:
        _settings = Settings()
    return _settings


# Module-level singleton kept for backward compatibility with existing imports:
#   from app.core.config import settings
settings = get_settings()


def _validate_production_settings(current: Settings) -> None:
    if current.APP_ENV != "production":
        return

    if not _is_strong_production_secret(current.SECRET_KEY):
        raise ValueError("SECRET_KEY must be a strong production secret")
    if not _is_strong_production_secret(current.PASSWORD_RESET_SIGNING_KEY):
        raise ValueError("PASSWORD_RESET_SIGNING_KEY must be a strong production secret")
    if current.PASSWORD_RESET_SIGNING_KEY == current.SECRET_KEY:
        raise ValueError("PASSWORD_RESET_SIGNING_KEY must be distinct from SECRET_KEY")
    if current.EMBEDDING_PROVIDER.lower() != "ollama" or current.LLM_PROVIDER.lower() != "ollama":
        raise ValueError("Production AI providers must both be Ollama")
    if _is_local_url(current.OLLAMA_BASE_URL):
        raise ValueError("OLLAMA_BASE_URL must point to the production Ollama service")
    if current.S3_ACCESS_KEY == "minioadmin" or current.S3_SECRET_KEY == "minioadmin":
        raise ValueError("S3 credentials must not use MinIO development defaults in production")
    if _is_local_url(current.S3_ENDPOINT_URL) or _is_local_url(current.S3_PUBLIC_BASE_URL):
        raise ValueError("S3 endpoints must not point to localhost in production")
    if any(
        _is_local_url(origin)
        for origin in current.CORS_ALLOW_ORIGINS
    ):
        raise ValueError("Production CORS origins must not point to localhost")
    if current.CORS_ALLOW_ORIGIN_REGEX:
        raise ValueError("CORS_ALLOW_ORIGIN_REGEX is not allowed in production")


_validate_production_settings(settings)
