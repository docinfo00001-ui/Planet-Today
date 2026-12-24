import os

import pytest

from scripts.encrypt_backup import decrypt_backup, encrypt_backup


@pytest.fixture
def key():
    return b"\x91" * 32


def test_encrypted_backup_round_trip_never_contains_plaintext(tmp_path, key):
    source = tmp_path / "memory-snapshot.json"
    encrypted = tmp_path / "memory-snapshot.json.enc"
    restored = tmp_path / "restored.json"
    source.write_bytes(b'{"memory":"private newsroom data"}' * 2000)

    encrypt_backup(source, encrypted, key)
    assert encrypted.read_bytes() != source.read_bytes()
    assert b"private newsroom data" not in encrypted.read_bytes()

    decrypt_backup(encrypted, restored, key)
    assert restored.read_bytes() == source.read_bytes()


def test_encrypted_backup_rejects_wrong_key_without_replacing_destination(tmp_path, key):
    source = tmp_path / "snapshot.json"
    encrypted = tmp_path / "snapshot.enc"
    restored = tmp_path / "restored.json"
    source.write_bytes(b"owner data")
    encrypt_backup(source, encrypted, key)
    restored.write_bytes(b"keep existing file")

    with pytest.raises(ValueError, match="authentication"):
        decrypt_backup(encrypted, restored, b"\x22" * 32)
    assert restored.read_bytes() == b"keep existing file"


def test_encrypted_backup_rejects_tampering(tmp_path, key):
    source = tmp_path / "snapshot.json"
    encrypted = tmp_path / "snapshot.enc"
    restored = tmp_path / "restored.json"
    source.write_bytes(b"important backup")
    encrypt_backup(source, encrypted, key)
    blob = bytearray(encrypted.read_bytes())
    blob[-20] ^= 0x01
    encrypted.write_bytes(blob)

    with pytest.raises(ValueError, match="authentication"):
        decrypt_backup(encrypted, restored, key)
    assert not restored.exists()


@pytest.mark.parametrize("bad_key", [b"", b"short", "not-bytes"])
def test_encrypted_backup_requires_32_byte_key(tmp_path, bad_key):
    source = tmp_path / "snapshot.json"
    source.write_bytes(b"data")
    with pytest.raises(ValueError, match="32 bytes"):
        encrypt_backup(source, tmp_path / "snapshot.enc", bad_key)


def test_encrypted_backup_rejects_truncated_or_invalid_format(tmp_path, key):
    encrypted = tmp_path / "bad.enc"
    encrypted.write_bytes(b"not-a-valid-backup")
    with pytest.raises(ValueError, match="format"):
        decrypt_backup(encrypted, tmp_path / "out", key)
