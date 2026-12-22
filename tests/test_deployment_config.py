from scripts.validate_deployment import validate_compose_config


def _config():
    return {
        "volumes": {"voice_model_cache": {}},
        "services": {
            "volume-init": {
                "entrypoint": ["/bin/sh", "/app/scripts/init_volumes.sh"],
                "volumes": [
                    "newsroom_data:/data",
                    "newsroom_backups:/backups",
                    "voice_model_cache:/model-cache",
                ],
            },
            "newsroom": {
                "ports": [{"host_ip": "127.0.0.1", "target": 8501}],
                "read_only": True,
                "security_opt": ["no-new-privileges:true"],
                "volumes": ["newsroom_data:/data"],
                "environment": {"PLANET_TODAY_WORKER_HEARTBEAT": "/data/runtime-worker-heartbeat.json"},
            },
            "runtime-worker": {
                "image": "planet-today:voice",
                "build": {"context": ".", "dockerfile": "Dockerfile.voice"},
                "command": ["python", "-m", "scripts.runtime_worker"],
                "volumes": ["newsroom_data:/data", "voice_model_cache:/model-cache"],
                "environment": {
                    "HOME": "/tmp",
                    "HF_HOME": "/model-cache",
                    "HF_HUB_CACHE": "/model-cache/hub",
                    "PLANET_TODAY_TTS_VOICE_EN": "Siddhant",
                    "PLANET_TODAY_TTS_VOICE_BN": "Jahnavi",
                    "PLANET_TODAY_REQUIRE_VOICE_RUNTIME": "1",
                    "PLANET_TODAY_WORKER_HEARTBEAT": "/data/runtime-worker-gpu-heartbeat.json",
                },
                "deploy": {
                    "resources": {
                        "reservations": {
                            "devices": [
                                {"driver": "nvidia", "count": 1, "capabilities": ["gpu"]}
                            ]
                        }
                    }
                },
                "read_only": True,
                "security_opt": ["no-new-privileges:true"],
                "healthcheck": {"test": ["CMD", "python", "-c", "check-worker-process"]},
            },
            "runtime-worker-cpu": {
                "image": "planet-today:voice-cpu",
                "build": {"context": ".", "dockerfile": "Dockerfile.voice.cpu"},
                "command": ["python", "-m", "scripts.runtime_worker"],
                "volumes": ["newsroom_data:/data", "voice_model_cache:/model-cache"],
                "environment": {
                    "HOME": "/tmp",
                    "HF_HOME": "/model-cache",
                    "HF_HUB_CACHE": "/model-cache/hub",
                    "PLANET_TODAY_REQUIRE_VOICE_RUNTIME": "1",
                    "PLANET_TODAY_WORKER_MODE": "cpu",
                    "PLANET_TODAY_WORKER_HEARTBEAT": "/data/runtime-worker-heartbeat.json",
                },
                "read_only": True,
                "security_opt": ["no-new-privileges:true"],
                "healthcheck": {"test": ["CMD", "python", "-c", "check-worker-process"]},
            },
            "backup": {
                "volumes": ["newsroom_backups:/backups"],
                "read_only": True,
                "security_opt": ["no-new-privileges:true"],
                "command": "set -e; while true; do python scripts/backup_database.py; sleep 86400; done",
                "healthcheck": {"test": ["CMD", "python", "-c", "check-recent-backup"]},
            },
        }
    }


def test_deployment_config_accepts_private_durable_gpu_voice_worker_stack():
    assert validate_compose_config(_config()) == []


def test_deployment_config_rejects_publicly_bound_streamlit_port():
    config = _config()
    config["services"]["newsroom"]["ports"][0]["host_ip"] = "0.0.0.0"

    assert any("loopback" in issue for issue in validate_compose_config(config))


def test_deployment_config_rejects_missing_worker_or_backup():
    config = _config()
    del config["services"]["runtime-worker"]
    del config["services"]["runtime-worker-cpu"]
    del config["services"]["backup"]

    issues = validate_compose_config(config)

    assert any("runtime-worker" in issue for issue in issues)
    assert any("backup" in issue for issue in issues)


def test_deployment_config_rejects_writable_or_privileged_sidecars():
    config = _config()
    config["services"]["runtime-worker"]["read_only"] = False
    config["services"]["backup"]["security_opt"] = []
    config["services"]["backup"]["read_only"] = False

    issues = validate_compose_config(config)

    assert any("runtime-worker container filesystem" in issue for issue in issues)
    assert any("backup must enable no-new-privileges" in issue for issue in issues)
    assert any("backup container filesystem must be read-only" in issue for issue in issues)


def test_deployment_config_requires_worker_process_healthcheck():
    config = _config()
    del config["services"]["runtime-worker"]["healthcheck"]

    issues = validate_compose_config(config)

    assert any("runtime-worker healthcheck" in issue for issue in issues)


def test_deployment_config_requires_backup_freshness_healthcheck():
    config = _config()
    config["services"]["backup"]["command"] = (
        "set -e; while true; do python scripts/backup_database.py; sleep 86400; done"
    )
    config["services"]["backup"]["healthcheck"] = {
        "test": ["CMD", "python", "-c", "check-recent-backup"]
    }
    del config["services"]["backup"]["healthcheck"]

    issues = validate_compose_config(config)

    assert any("backup healthcheck" in issue.lower() for issue in issues)


def test_deployment_config_requires_backup_loop_to_fail_fast():
    config = _config()
    config["services"]["backup"]["healthcheck"] = {
        "test": ["CMD", "python", "-c", "check-recent-backup"]
    }
    config["services"]["backup"]["command"] = (
        "while true; do python scripts/backup_database.py; sleep 86400; done"
    )

    issues = validate_compose_config(config)

    assert any("fail fast" in issue.lower() for issue in issues)


def test_deployment_config_rejects_worker_without_nvidia_gpu_reservation():
    config = _config()
    config["services"]["runtime-worker"]["deploy"]["resources"]["reservations"]["devices"] = []

    issues = validate_compose_config(config)

    assert any("NVIDIA GPU reservation" in issue for issue in issues)


def test_deployment_config_rejects_worker_without_voice_image_or_persistent_model_cache():
    config = _config()
    worker = config["services"]["runtime-worker"]
    worker["build"]["dockerfile"] = "Dockerfile"
    worker["volumes"] = ["newsroom_data:/data"]

    issues = validate_compose_config(config)

    assert any("Dockerfile.voice" in issue for issue in issues)
    assert any("persistent /model-cache" in issue for issue in issues)


def test_deployment_config_rejects_unset_bilingual_voice_configuration():
    config = _config()
    del config["services"]["runtime-worker"]["environment"]["PLANET_TODAY_TTS_VOICE_BN"]

    issues = validate_compose_config(config)

    assert any("Bangla voice" in issue for issue in issues)
