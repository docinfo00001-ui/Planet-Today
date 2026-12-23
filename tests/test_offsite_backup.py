import hashlib
import os

from scripts.prepare_offsite_backup import prepare_offsite_backups


def test_prepare_offsite_backups_encrypts_and_verifies_source_files(tmp_path, monkeypatch):
    source = tmp_path / "local-backups"
    destination = tmp_path / "synced-folder"
    source.mkdir()
    (source / "db-snapshot.json").write_bytes(b"database snapshot")
    (source / "memory-snapshot.json").write_bytes(b"memory snapshot")
    monkeypatch.setenv("PLANET_TODAY_BACKUP_ENCRYPTION_KEY_HEX", (b"z" * 32).hex())

    report = prepare_offsite_backups([source], destination, keep=14)

    assert report["encrypted"] == 2
    assert report["verified"] == 2
    encrypted = sorted(destination.glob("*.enc"))
    assert len(encrypted) == 2
    assert all(b"snapshot" not in item.read_bytes() for item in encrypted)


def test_prepare_offsite_backups_does_not_delete_source_or_prune_before_verified(tmp_path, monkeypatch):
    source = tmp_path / "local"
    destination = tmp_path / "offsite"
    source.mkdir()
    original = source / "one.json"
    original.write_bytes(b"retain source copy")
    monkeypatch.setenv("PLANET_TODAY_BACKUP_ENCRYPTION_KEY_HEX", (b"q" * 32).hex())

    report = prepare_offsite_backups([source], destination, keep=1)

    assert report["encrypted"] == 1
    assert original.exists()
    assert len(list(destination.glob("*.enc"))) == 1

def test_empty_source_does_not_prune_existing_verified_copies(tmp_path, monkeypatch):
    source = tmp_path / "empty"
    destination = tmp_path / "offsite"
    source.mkdir()
    destination.mkdir()
    preserved = destination / "previous.enc"
    preserved.write_bytes(b"previous verified artifact")
    monkeypatch.setenv("PLANET_TODAY_BACKUP_ENCRYPTION_KEY_HEX", (b"r" * 32).hex())

    report = prepare_offsite_backups([source], destination, keep=1)

    assert report["encrypted"] == 0
    assert preserved.exists()
