"""Minimal application entry point."""

from planet_today.config import Settings


def health_check() -> dict[str, str]:
    """Return a lightweight process health response."""
    settings = Settings.from_env()
    return {
        "status": "ok",
        "service": "planet-today",
        "environment": settings.app_env,
    }


if __name__ == "__main__":
    print(health_check())
