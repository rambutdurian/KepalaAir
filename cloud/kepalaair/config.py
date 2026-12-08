"""Settings loaded from environment variables (see .env.example).

Every value has a safe default for local development, so the test-suite and the
simulator run without a .env file.
"""
import os
from dataclasses import dataclass, field


def _env(name: str, default: str) -> str:
    return os.environ.get(name, default)


def _load_dotenv(path: str = ".env") -> None:
    """Minimal .env loader (KEY=VALUE lines) so we need no extra dependency."""
    if not os.path.exists(path):
        return
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


_load_dotenv(os.environ.get("KEPALAAIR_ENV_FILE", ".env"))


@dataclass(frozen=True)
class Settings:
    site: str = field(default_factory=lambda: _env("KA_SITE", "demo01"))

    # MQTT
    mqtt_host: str = field(default_factory=lambda: _env("KA_MQTT_HOST", "127.0.0.1"))
    mqtt_port: int = field(default_factory=lambda: int(_env("KA_MQTT_PORT", "1883")))
    mqtt_tls_ca: str = field(default_factory=lambda: _env("KA_MQTT_TLS_CA", ""))  # path to ca.crt, empty = no TLS
    ingest_user: str = field(default_factory=lambda: _env("KA_MQTT_INGEST_USER", "ingest"))
    ingest_pass: str = field(default_factory=lambda: _env("KA_MQTT_INGEST_PASS", ""))
    api_user: str = field(default_factory=lambda: _env("KA_MQTT_API_USER", "api"))
    api_pass: str = field(default_factory=lambda: _env("KA_MQTT_API_PASS", ""))

    # MongoDB
    mongo_uri: str = field(default_factory=lambda: _env("KA_MONGO_URI", "mongodb://127.0.0.1:27017"))
    mongo_db: str = field(default_factory=lambda: _env("KA_MONGO_DB", "kepalaair"))

    # Flask
    secret_key: str = field(default_factory=lambda: _env("KA_SECRET_KEY", "dev-only-change-me"))
    cookie_secure: bool = field(default_factory=lambda: _env("KA_COOKIE_SECURE", "0") == "1")

    # Alert engine timing (milliseconds unless stated)
    heartbeat_timeout_ms: int = field(default_factory=lambda: int(_env("KA_HEARTBEAT_TIMEOUT_MS", "6000")))
    watch_quiet_ms: int = field(default_factory=lambda: int(_env("KA_WATCH_QUIET_MS", "300000")))
    clear_calm_ms: int = field(default_factory=lambda: int(_env("KA_CLEAR_CALM_MS", "60000")))
    clear_tolerance_cm: float = field(default_factory=lambda: float(_env("KA_CLEAR_TOLERANCE_CM", "0.5")))


settings = Settings()
