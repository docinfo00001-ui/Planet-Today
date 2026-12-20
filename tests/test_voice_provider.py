import pytest

from planet_today.voice_provider import resolve_voice_execution_mode


@pytest.mark.parametrize(
    ("requested", "cuda_available", "expected"),
    [
        ("auto", False, "cpu"),
        ("auto", True, "gpu"),
        ("cpu", True, "cpu"),
        ("gpu", False, "gpu"),
    ],
)
def test_voice_mode_router_respects_auto_and_explicit_modes(requested, cuda_available, expected):
    assert resolve_voice_execution_mode(
        requested, cuda_available=cuda_available
    ) == expected


@pytest.mark.parametrize("requested", ["", "cloud", "cuda", "CPU"])
def test_voice_mode_router_rejects_unknown_modes(requested):
    with pytest.raises(ValueError, match="voice_mode"):
        resolve_voice_execution_mode(requested, cuda_available=False)


def test_auto_mode_checks_local_hardware_when_not_injected(monkeypatch):
    import sys
    from types import SimpleNamespace
    from planet_today import voice_provider

    monkeypatch.setattr(
        voice_provider, "_gpu_runtime_available",
        lambda: True,
    )
    assert voice_provider.resolve_voice_execution_mode("auto") == "gpu"


def test_auto_mode_does_not_require_cuda_for_cpu_only_install(monkeypatch):
    from planet_today import voice_provider

    monkeypatch.setattr(voice_provider, "_gpu_runtime_available", lambda: False)
    assert voice_provider.resolve_voice_execution_mode("auto") == "cpu"
