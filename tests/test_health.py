from planet_today.main import health_check


def test_health_check_returns_expected_service_status(monkeypatch):
    monkeypatch.setenv("APP_ENV", "testing")
    monkeypatch.setenv("LOG_LEVEL", "INFO")

    result = health_check()

    assert result == {
        "status": "ok",
        "service": "planet-today",
        "environment": "testing",
    }
