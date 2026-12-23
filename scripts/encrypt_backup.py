"""Authenticated AES-256-GCM encryption for local/off-device backup files.

The 32-byte key is supplied out-of-band through an environment variable. The
encrypted file can be copied to an independently controlled storage destination.
"""
from __future__ import annotations

import argparse
import os
import secrets
import tempfile
from pathlib import Path
from typing import BinaryIO

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

MAGIC = b"PTBACKUP1"
NONCE_BYTES = 12
TAG_BYTES = 16
CHUNK_BYTES = 1024 * 1024
KEY_ENV = "PLANET_TODAY_BACKUP_ENCRYPTION_KEY_HEX"


def _validate_key(key: bytes) -> None:
    if not isinstance(key, bytes) or len(key) != 32:
        raise ValueError("Backup encryption key must contain exactly 32 bytes")


def _temporary_output(destination: Path) -> tuple[int, Path]:
    destination.parent.mkdir(parents=True, exist_ok=True)
    descriptor, name = tempfile.mkstemp(
        prefix=f".{destination.name}.", suffix=".tmp", dir=str(destination.parent)
    )
    temporary = Path(name)
    if os.name != "nt":
        os.chmod(temporary, 0o600)
    return descriptor, temporary


def _atomic_stream_write(destination: Path, writer) -> None:
    descriptor, temporary = _temporary_output(destination)
    try:
        with os.fdopen(descriptor, "wb") as output:
            writer(output)
            output.flush()
            os.fsync(output.fileno())
        os.replace(temporary, destination)
        if os.name != "nt":
            os.chmod(destination, 0o600)
    except Exception:
        temporary.unlink(missing_ok=True)
        raise


def encrypt_backup(source: str | Path, destination: str | Path, key: bytes) -> Path:
    """Encrypt a file using streaming AES-256-GCM and atomic destination replace."""
    _validate_key(key)
    source_path, destination_path = Path(source), Path(destination)
    if source_path.resolve() == destination_path.resolve():
        raise ValueError("Source and encrypted destination must be different files")
    nonce = secrets.token_bytes(NONCE_BYTES)
    encryptor = Cipher(algorithms.AES(key), modes.GCM(nonce)).encryptor()
    encryptor.authenticate_additional_data(MAGIC)

    def write(output: BinaryIO) -> None:
        output.write(MAGIC)
        output.write(nonce)
        with source_path.open("rb") as input_stream:
            while chunk := input_stream.read(CHUNK_BYTES):
                output.write(encryptor.update(chunk))
        output.write(encryptor.finalize())
        output.write(encryptor.tag)

    _atomic_stream_write(destination_path, write)
    return destination_path


def decrypt_backup(source: str | Path, destination: str | Path, key: bytes) -> Path:
    """Authenticate and decrypt a backup; publish plaintext only after tag success."""
    _validate_key(key)
    source_path, destination_path = Path(source), Path(destination)
    if source_path.resolve() == destination_path.resolve():
        raise ValueError("Encrypted source and restored destination must be different files")
    size = source_path.stat().st_size
    minimum = len(MAGIC) + NONCE_BYTES + TAG_BYTES
    if size < minimum:
        raise ValueError("Invalid encrypted backup format: truncated header or tag")
    with source_path.open("rb") as stream:
        magic = stream.read(len(MAGIC))
        nonce = stream.read(NONCE_BYTES)
        stream.seek(-TAG_BYTES, os.SEEK_END)
        tag = stream.read(TAG_BYTES)
    if magic != MAGIC or len(nonce) != NONCE_BYTES or len(tag) != TAG_BYTES:
        raise ValueError("Invalid encrypted backup format: unsupported header")

    decryptor = Cipher(
        algorithms.AES(key), modes.GCM(nonce, tag)
    ).decryptor()
    decryptor.authenticate_additional_data(MAGIC)

    def write(output: BinaryIO) -> None:
        with source_path.open("rb") as input_stream:
            input_stream.seek(len(MAGIC) + NONCE_BYTES)
            remaining = size - minimum
            while remaining:
                chunk = input_stream.read(min(CHUNK_BYTES, remaining))
                if not chunk:
                    raise ValueError("Invalid encrypted backup format: truncated ciphertext")
                remaining -= len(chunk)
                output.write(decryptor.update(chunk))
        try:
            output.write(decryptor.finalize())
        except InvalidTag as exc:
            raise ValueError("Backup authentication failed: wrong key or tampered file") from exc

    _atomic_stream_write(destination_path, write)
    return destination_path


def _load_key() -> bytes:
    encoded = os.environ.get(KEY_ENV, "").strip()
    if not encoded:
        raise ValueError(f"{KEY_ENV} is required; keep the key outside backup storage")
    try:
        key = bytes.fromhex(encoded)
    except ValueError as exc:
        raise ValueError(f"{KEY_ENV} must be hexadecimal") from exc
    _validate_key(key)
    return key


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--encrypt", metavar="SOURCE")
    action.add_argument("--decrypt", metavar="ENCRYPTED_SOURCE")
    parser.add_argument("--output", required=True, help="Destination file")
    args = parser.parse_args(argv)
    try:
        key = _load_key()
        if args.encrypt:
            encrypt_backup(args.encrypt, args.output, key)
            print("Encrypted backup written and authenticated format finalized")
        else:
            decrypt_backup(args.decrypt, args.output, key)
            print("Backup authenticated and restored")
        return 0
    except Exception as exc:
        # Avoid leaking paths, keys, or database connection details from exceptions.
        print(f"Backup encryption operation failed ({type(exc).__name__})")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
