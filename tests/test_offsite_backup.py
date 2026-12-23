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

def test_offsite_backup_healthcheck_requires_fresh_authenticated_artifact(tmp_path, monkeypatch):
    import time

    from scripts.prepare_offsite_backup import verify_offsite_backup_directory

    source = tmp_path / "local"
    destination = tmp_path / "offsite"
    source.mkdir()
    (source / "db.json").write_bytes(b"database")
    monkeypatch.setenv("PLANET_TODAY_BACKUP_ENCRYPTION_KEY_HEX", (b"v" * 32).hex())
    prepare_offsite_backups([source], destination)

    assert verify_offsite_backup_directory(destination, max_age_seconds=3600)
    encrypted = next(destination.glob("*.enc"))
    blob = bytearray(encrypted.read_bytes())
    blob[-1] ^= 0x01
    encrypted.write_bytes(blob)
    assert not verify_offsite_backup_directory(destination, max_age_seconds=3600)

    encrypted.write_bytes(b"")
    assert not verify_offsite_backup_directory(destination, max_age_seconds=3600)

def test_offsite_backup_retention_is_per_source_category(tmp_path, monkeypatch):
    database = tmp_path / "database"
    memory = tmp_path / "memory"
    destination = tmp_path / "offsite"
    database.mkdir()
    memory.mkdir()
    (database / "db-old.json").write_bytes(b"old db")
    (database / "db-new.json").write_bytes(b"new db")
    (memory / "memory-old.json").write_bytes(b"old memory")
    (memory / "memory-new.json").write_bytes(b"new memory")
    monkeypatch.setenv("PLANET_TODAY_BACKUP_ENCRYPTION_KEY_HEX", (b"m" * 32).hex())

    report = prepare_offsite_backups([database, memory], destination, keep=1)

    assert report["encrypted"] == 4
    assert report["verified"] == 4
    assert report["retained"] == 2
    assert len(list(destination.glob("database--*.enc"))) == 1
    assert len(list(destination.glob("memory--*.enc"))) == 1

def test_offsite_healthcheck_requires_each_configured_source_category(tmp_path, monkeypatch):
    from scripts.prepare_offsite_backup import verify_offsite_backup_directory

    database = tmp_path / "database"
    memory = tmp_path / "memory"
    destination = tmp_path / "offsite"
    database.mkdir()
    memory.mkdir()
    (database / "db.json").write_bytes(b"database")
    (memory / "memory.json").write_bytes(b"memory")
    monkeypatch.setenv("PLANET_TODAY_BACKUP_ENCRYPTION_KEY_HEX", (b"k" * 32).hex())
    prepare_offsite_backups([database, memory], destination)

    assert verify_offsite_backup_directory(
        destination, required_prefixes=["database--", "memory--"]
    )
    memory_copy = next(destination.glob("memory--*.enc"))
    memory_copy.write_bytes(b"corrupt")
    assert not verify_offsite_backup_directory(
        destination, required_prefixes=["database--", "memory--"]
    )
