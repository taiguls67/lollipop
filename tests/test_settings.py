import os
import tempfile
import unittest
from pathlib import Path

from lollipop.settings import SettingsStore


@unittest.skipUnless(os.name == "nt", "DPAPI settings are Windows-only")
class SettingsStoreTests(unittest.TestCase):
    def test_token_is_encrypted_and_settings_persist(self) -> None:
        token = "test-token-that-must-not-be-plaintext"
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "settings.json"
            store = SettingsStore(path)

            store.save(token, "123456789012345678")

            self.assertNotIn(token, path.read_text(encoding="utf-8"))
            self.assertEqual(
                store.load(),
                {"token": token, "channel_id": "123456789012345678"},
            )
            secret = b"file-encryption-password"
            protected_secret = store.protect_secret(secret)
            self.assertNotEqual(protected_secret, secret)
            self.assertEqual(store.unprotect_secret(protected_secret), secret)


class LanguagePreferenceTests(unittest.TestCase):
    def test_language_preference_persists(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            store = SettingsStore(Path(directory) / "settings.json")

            self.assertEqual(store.load_language(), "en")
            store.save_language("en")

            self.assertEqual(store.load_language(), "en")
            store.save_language("es")
            self.assertEqual(store.load_language(), "es")

    def test_unsupported_language_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            store = SettingsStore(Path(directory) / "settings.json")

            with self.assertRaises(ValueError):
                store.save_language("xx")


if __name__ == "__main__":
    unittest.main()
