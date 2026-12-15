from scripts.validate_deployment import validate_compose_config


def _config():
    return {
        "services": {
            "newsroom": {
                "ports": [{"host_ip": "127.0.0.1", "target": 8501}],
                "read_only": True,
                "security_opt": ["no-new-privileges:true"],
                "volumes": ["newsroom_data:/data"],
            },
            "runtime-worker": {
                "command": ["python", "-m", "scripts.runtime_worker"],
                "volumes": ["newsroom_data:/data"],
            },
            "backup": {"volumes": ["newsroom_backups:/backups"]},
        }
    }


def test_deployment_config_accepts_private_durable_worker_stack():
    assert validate_compose_config(_config()) == []


def test_deployment_config_rejects_publicly_bound_streamlit_port():
    config = _config()
    config["services"]["newsroom"]["ports"][0]["host_ip"] = "0.0.0.0"

    assert any("loopback" in issue for issue in validate_compose_config(config))


def test_deployment_config_rejects_missing_worker_or_backup():
    config = _config()
    del config["services"]["runtime-worker"]
    del config["services"]["backup"]

    issues = validate_compose_config(config)

    assert any("runtime-worker" in issue for issue in issues)
    assert any("backup" in issue for issue in issues)
