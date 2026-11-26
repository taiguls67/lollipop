import hashlib
import queue
import tempfile
import unittest
from pathlib import Path
from typing import Any

from lollipop.crypto import encrypt_file
from lollipop.ui import DownloadClient, LollipopApp


class FakeDownloadClient(DownloadClient):
    def __init__(self, content: bytes) -> None:
        self.content = content

    def get_message(self, _message_id: str) -> dict[str, Any]:
        return {
            "attachments": [
                {"id": "attachment", "url": "https://example.invalid/file", "size": len(self.content)}
            ]
        }

    def download_attachment(self, _url: str, destination: Path) -> int:
        destination.write_bytes(self.content)
        return len(self.content)


class FolderDownloadTests(unittest.TestCase):
    @staticmethod
    def make_record(content: bytes, checksum: str) -> dict[str, object]:
        return {
            "name": "report.bin",
            "size": len(content),
            "sha256": checksum,
            "total_parts": 1,
            "parts": [
                {
                    "part_index": 1,
                    "message_id": "message",
                    "attachment_id": "attachment",
                    "size": len(content),
                }
            ],
        }

    @staticmethod
    def make_app() -> LollipopApp:
        app = LollipopApp.__new__(LollipopApp)
        app.events = queue.Queue()
        app._t = lambda text, **values: text.format(**values) if values else text
        return app

    def test_folder_download_preserves_nested_layout_and_verifies_files(self) -> None:
        content = b"nested report"
        record = self.make_record(content, hashlib.sha256(content).hexdigest())
        app = self.make_app()

        with tempfile.TemporaryDirectory() as directory:
            parent = Path(directory)
            destination = parent / "Projects"
            app._download_folder_worker(
                FakeDownloadClient(content),
                [(record, Path("2026") / "report.bin")],
                [Path("2026"), Path("Empty")],
                destination,
                len(content),
                None,
            )

            self.assertEqual(
                (destination / "2026" / "report.bin").read_bytes(),
                content,
            )
            self.assertTrue((destination / "Empty").is_dir())
            self.assertEqual(app.events.get_nowait()[0], "status")
            self.assertEqual(app.events.get_nowait()[0], "status")
            self.assertEqual(app.events.get_nowait()[0], "folder_download_progress")
            self.assertEqual(app.events.get_nowait(), ("folder_download_done", str(destination)))

    def test_failed_file_verification_leaves_no_partial_folder(self) -> None:
        content = b"corrupt report"
        record = self.make_record(content, "0" * 64)
        app = self.make_app()

        with tempfile.TemporaryDirectory() as directory:
            parent = Path(directory)
            destination = parent / "Projects"
            app._download_folder_worker(
                FakeDownloadClient(content),
                [(record, Path("report.bin"))],
                [],
                destination,
                len(content),
                None,
            )

            self.assertFalse(destination.exists())
            self.assertEqual(list(parent.iterdir()), [])
            events = []
            while not app.events.empty():
                events.append(app.events.get_nowait())
            self.assertEqual(events[-1][0], "folder_download_error")
            self.assertIn("SHA-256", events[-1][1])

    def test_existing_destination_is_not_overwritten(self) -> None:
        app = self.make_app()

        with tempfile.TemporaryDirectory() as directory:
            parent = Path(directory)
            destination = parent / "Projects"
            destination.mkdir()
            sentinel = destination / "keep.txt"
            sentinel.write_text("existing", encoding="utf-8")

            app._download_folder_worker(
                None,
                [],
                [],
                destination,
                0,
                None,
            )

            self.assertEqual(sentinel.read_text(encoding="utf-8"), "existing")
            self.assertEqual(list(parent.iterdir()), [destination])
            self.assertEqual(app.events.get_nowait()[0], "folder_download_error")

    def test_folder_download_decrypts_encrypted_files_with_per_file_passwords(self) -> None:
        content = b"encrypted nested report"
        password = b"folder-download-password"
        app = self.make_app()

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "plain.bin"
            ciphertext = root / "cipher.bin"
            source.write_bytes(content)
            metadata = encrypt_file(source, ciphertext, password)
            remote_content = ciphertext.read_bytes()
            record = {
                "id": "encrypted-file",
                "name": "report.bin",
                "size": len(content),
                "remote_size": len(remote_content),
                "encrypted": True,
                "encryption_salt": metadata["salt"],
                "encryption_nonce": metadata["nonce"],
                "sha256": metadata["sha256"],
                "total_parts": 1,
                "parts": [
                    {
                        "part_index": 1,
                        "message_id": "message",
                        "attachment_id": "attachment",
                        "size": len(remote_content),
                    }
                ],
            }
            destination = root / "Export"
            app._download_folder_worker(
                FakeDownloadClient(remote_content),
                [(record, Path("report.bin"))],
                [],
                destination,
                len(content),
                {"encrypted-file": (password, None)},
            )

            self.assertEqual(
                (destination / "report.bin").read_bytes(),
                content,
            )
            self.assertEqual(
                app.events.get_nowait(),
                ("status", "Download cartella: report.bin"),
            )
            while app.events.get_nowait()[0] != "folder_download_done":
                pass


if __name__ == "__main__":
    unittest.main()
