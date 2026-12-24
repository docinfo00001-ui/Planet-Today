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
    assert "tailscale ip -4" in script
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
    assert "[::]:8501:8501" in script


def test_remote_access_documentation_defers_device_acceptance():
    guide = (ROOT / "docs/REMOTE_CONTROL_SETUP.md").read_text(encoding="utf-8")
    assert "Acceptance deferred to real devices" in guide
    assert "mobile data with Wi-Fi disabled" in guide
    assert "No paid service" in guide
    assert "Never expose TCP 3389 publicly" in guide


def test_windows_setup_has_safe_private_environment_initialization():
    script = (ROOT / "scripts/windows_remote_setup.ps1").read_text(encoding="utf-8")
    assert "InitializeEnvironment" in script
    assert 'Read-Host -AsSecureString -Prompt "Create the private dashboard password (20+ URL-safe characters)"' in script
    assert "-AsSecureString" in script
    assert "SecureStringToBSTR" in script
    assert "SetAccessRuleProtection" in script
    assert "PLANET_TODAY_ACCESS_PASSWORD" in script
    assert "Write-Log \"Initialized private environment" in script
    assert "Write-Log $accessPassword" not in script


def test_compose_environment_example_documents_required_access_password():
    example = (ROOT / ".env.example").read_text(encoding="utf-8")
    assert "PLANET_TODAY_ACCESS_PASSWORD=" in example


def test_windows_remote_setup_has_single_complete_secure_environment_branch():
    script = (ROOT / "scripts/windows_remote_setup.ps1").read_text(encoding="utf-8")
    assert script.count("if ($InitializeEnvironment) {") == 1
    assert script.count("if ($InstallStartupTask) {") == 1
    assert script.count("function Initialize-PrivateEnvironment") == 1
    assert "SetAccessRuleProtection($true, $false)" in script
    assert "[System.IO.File]::Move($tempEnv, $envFile)" in script
    assert "Use at least 20 URL-safe characters" in script


def test_temporary_private_environment_files_are_git_ignored():
    ignore = (ROOT / ".gitignore").read_text(encoding="utf-8")
    assert ".env.*.tmp" in ignore


def test_tailscale_port_serve_does_not_require_elevation_or_enable_funnel():
    script = (ROOT / "scripts/windows_remote_setup.ps1").read_text(encoding="utf-8")
    assert "WindowsBuiltInRole]::Administrator" not in script
    assert "tailscale serve --bg 8501" in script
    assert "tailscale funnel" not in script.lower()
