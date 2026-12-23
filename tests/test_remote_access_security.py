from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_remote_dashboard_is_loopback_only_and_uses_persistent_volumes():
    compose = (ROOT / "docker-compose.yml").read_text(encoding="utf-8")
    assert '"127.0.0.1:8501:8501"' in compose
    assert "newsroom_data:" in compose
    assert "newsroom_backups:" in compose
    assert "PLANET_TODAY_DB_PATH: /data/planet_today.sqlite3" in compose
    assert '"0.0.0.0:8501:8501"' not in compose


def test_windows_remote_script_never_enables_public_remote_access():
    script = (ROOT / "scripts/windows_remote_setup.ps1").read_text(encoding="utf-8")
    assert "tailscale serve --bg 8501" in script
    assert "tailscale funnel" not in script.lower()
    assert "New-NetFirewallRule" not in script
    assert "Enable-PSRemoting" not in script
    assert "Set-ItemProperty" not in script
    assert "InstallStartupTask" in script
    assert "RemoveStartupTask" in script
    assert "StartStack" in script
    assert "StopStack" in script
    assert "Test-LoopbackBinding" in script
    assert "127.0.0.1:8501:8501" in script


def test_remote_access_documentation_defers_device_acceptance():
    guide = (ROOT / "docs/REMOTE_CONTROL_SETUP.md").read_text(encoding="utf-8")
    assert "Acceptance deferred to real devices" in guide
    assert "mobile data with Wi-Fi disabled" in guide
    assert "No paid service" in guide
    assert "Never expose TCP 3389 publicly" in guide
