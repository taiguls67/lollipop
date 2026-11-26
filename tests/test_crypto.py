import tempfile
import unittest
from pathlib import Path

from lollipop.crypto import DecryptionError, decrypt_file, encrypt_file


class FileEncryptionTests(unittest.TestCase):
    def test_streaming_encryption_round_trips_and_authenticates(self) -> None:
        content = b"private file contents" * 100
        password = b"correct horse battery staple"
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "plain.bin"
            encrypted = root / "encrypted.bin"
            restored = root / "restored.bin"
            source.write_bytes(content)

            metadata = encrypt_file(source, encrypted, password)
            result = decrypt_file(
                encrypted,
                restored,
                password,
                metadata["salt"],
                metadata["nonce"],
            )

            self.assertEqual(encrypted.stat().st_size, len(content) + 16)
            self.assertEqual(result["size"], len(content))
            self.assertEqual(restored.read_bytes(), content)

            with self.assertRaises(DecryptionError):
                decrypt_file(
                    encrypted,
                    root / "wrong-password.bin",
                    b"incorrect password",
                    metadata["salt"],
                    metadata["nonce"],
                )
            self.assertFalse((root / "wrong-password.bin").exists())

            encrypted.write_bytes(encrypted.read_bytes()[:-1] + b"x")
            with self.assertRaises(DecryptionError):
                decrypt_file(
                    encrypted,
                    root / "tampered.bin",
                    password,
                    metadata["salt"],
                    metadata["nonce"],
                )
            self.assertFalse((root / "tampered.bin").exists())

    def test_empty_file_is_authenticated(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "empty.bin"
            encrypted = root / "encrypted.bin"
            restored = root / "restored.bin"
            source.write_bytes(b"")

            metadata = encrypt_file(source, encrypted, b"empty-file-password")
            result = decrypt_file(
                encrypted,
                restored,
                b"empty-file-password",
                metadata["salt"],
                metadata["nonce"],
            )

            self.assertEqual(encrypted.stat().st_size, 16)
            self.assertEqual(result["size"], 0)
            self.assertEqual(restored.read_bytes(), b"")


if __name__ == "__main__":
    unittest.main()
