import hashlib
import os
from pathlib import Path

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC


KEY_SIZE = 32
SALT_SIZE = 16
NONCE_SIZE = 12
TAG_SIZE = 16
KDF_ITERATIONS = 600_000
CIPHER_ID = "AES-256-GCM/PBKDF2-SHA256-600000"
BLOCK_SIZE = 1024 * 1024


class DecryptionError(ValueError):
    pass


def _derive_key(password: bytes, salt: bytes) -> bytes:
    if len(salt) != SALT_SIZE:
        raise ValueError("Il sale di cifratura non è valido.")
    return PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=KEY_SIZE,
        salt=salt,
        iterations=KDF_ITERATIONS,
    ).derive(password)


def encrypt_file(
    source: Path,
    destination: Path,
    password: bytes,
    salt: bytes | None = None,
    nonce: bytes | None = None,
) -> dict[str, int | str | bytes]:
    salt = salt or os.urandom(SALT_SIZE)
    nonce = nonce or os.urandom(NONCE_SIZE)
    if len(nonce) != NONCE_SIZE:
        raise ValueError("Il nonce di cifratura non è valido.")
    encryptor = Cipher(
        algorithms.AES(_derive_key(password, salt)),
        modes.GCM(nonce),
    ).encryptor()
    digest = hashlib.sha256()
    plain_size = 0
    with source.open("rb") as input_file, destination.open("wb") as output_file:
        while True:
            block = input_file.read(BLOCK_SIZE)
            if not block:
                break
            digest.update(block)
            plain_size += len(block)
            output_file.write(encryptor.update(block))
        output_file.write(encryptor.finalize())
        output_file.write(encryptor.tag)
    return {
        "salt": salt,
        "nonce": nonce,
        "size": plain_size,
        "remote_size": plain_size + TAG_SIZE,
        "sha256": digest.hexdigest(),
    }


def decrypt_file(
    source: Path,
    destination: Path,
    password: bytes,
    salt: bytes,
    nonce: bytes,
) -> dict[str, int | str]:
    remote_size = source.stat().st_size
    if remote_size < TAG_SIZE:
        raise DecryptionError("Password errata o file cifrato danneggiato.")
    if len(nonce) != NONCE_SIZE:
        raise ValueError("Il nonce di cifratura non è valido.")
    with source.open("rb") as input_file:
        input_file.seek(-TAG_SIZE, os.SEEK_END)
        tag = input_file.read(TAG_SIZE)
        input_file.seek(0)
        decryptor = Cipher(
            algorithms.AES(_derive_key(password, salt)),
            modes.GCM(nonce, tag),
        ).decryptor()
        digest = hashlib.sha256()
        plain_size = 0
        remaining = remote_size - TAG_SIZE
        try:
            with destination.open("wb") as output_file:
                while remaining:
                    block = input_file.read(min(BLOCK_SIZE, remaining))
                    if not block:
                        raise DecryptionError(
                            "Password errata o file cifrato danneggiato."
                        )
                    remaining -= len(block)
                    plaintext = decryptor.update(block)
                    output_file.write(plaintext)
                    digest.update(plaintext)
                    plain_size += len(plaintext)
                plaintext = decryptor.finalize()
                output_file.write(plaintext)
                digest.update(plaintext)
                plain_size += len(plaintext)
        except InvalidTag as error:
            destination.unlink(missing_ok=True)
            raise DecryptionError(
                "Password errata o file cifrato danneggiato."
            ) from error
        except Exception:
            destination.unlink(missing_ok=True)
            raise
    return {"size": plain_size, "sha256": digest.hexdigest()}
