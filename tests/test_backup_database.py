import sqlite3
from scripts.backup_database import create_verified_backup,restore_verified_backup,verify_database

def test_backup_and_restore_round_trip(tmp_path):
    source=tmp_path/"live.sqlite3"
    with sqlite3.connect(source) as db:
        db.execute("CREATE TABLE newsroom(id INTEGER PRIMARY KEY, title TEXT)")
        db.execute("INSERT INTO newsroom(title) VALUES ('sample')")
    backup=create_verified_backup(source,tmp_path/"backups",now=123)
    assert backup.is_file() and verify_database(backup)
    restored=restore_verified_backup(backup,tmp_path/"restored.sqlite3")
    with sqlite3.connect(restored) as db:
        assert db.execute("SELECT title FROM newsroom").fetchone()[0] == "sample"

def test_missing_database_backup_fails(tmp_path):
    import pytest
    with pytest.raises(FileNotFoundError):
        create_verified_backup(tmp_path/"missing.sqlite3",tmp_path/"backups")
