import queue
import tempfile
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import patch

from lollipop.discord_client import decode_marker
from lollipop.crypto import DecryptionError
from lollipop.storage import Archive
from lollipop.ui import DownloadClient, LollipopApp, UploadClient


class FakeDiscordClient(UploadClient):
    def __init__(self, cancel_after_first: threading.Event | None = None) -> None:
        self.cancel_after_first = cancel_after_first
        self.parts_sent: list[int] = []
        self.payloads: list[dict[str, object]] = []
        self.channel_id = "123456"

    def get_channel_name(self) -> str:
        return "test-channel"

    def send_part(self, _name: str, content: str, data: bytes) -> dict[str, str]:
        marker = decode_marker(content)
        self.parts_sent.append(marker["part"])
        message_id = f"message-{id(self)}-{len(self.parts_sent)}"
        attachment_id = f"attachment-{id(self)}-{len(self.parts_sent)}"
        self.payloads.append(
            {
                "marker": marker,
                "data": data,
                "message_id": message_id,
                "attachment_id": attachment_id,
            }
        )
        if self.cancel_after_first and len(self.parts_sent) == 1:
            self.cancel_after_first.set()
        return {
            "message_id": message_id,
            "attachment_id": attachment_id,
        }


class FakeEncryptedDownloadClient(DownloadClient):
    def __init__(self, payloads: list[dict[str, object]]) -> None:
        self.payloads = {item["message_id"]: item for item in payloads}

    def get_message(self, message_id: str) -> dict[str, Any]:
        payload = self.payloads[message_id]
        data = payload["data"]
        return {
            "attachments": [
                {
                    "id": payload["attachment_id"],
                    "url": message_id,
                    "size": len(data),
                }
            ]
        }

    def download_attachment(self, url: str, destination: Path) -> int:
        data = self.payloads[url]["data"]
        destination.write_bytes(data)
        return len(data)


class UploadWorkerTests(unittest.TestCase):
    def test_cancelled_upload_resumes_only_missing_parts(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "payload.bin"
            source.write_bytes(b"0123456789")
            app = LollipopApp.__new__(LollipopApp)
            app.archive = Archive(root / "archive.sqlite3")
            app.events = queue.Queue()
            app.channel_name = None
            destination_folder = app.archive.create_folder("Incoming")

            cancel_event = threading.Event()
            first_client = FakeDiscordClient(cancel_event)
            with patch("lollipop.ui.CHUNK_SIZE", 4):
                app._upload_worker(
                    first_client,
                    [source],
                    "test",
                    None,
                    cancel_event,
                    destination_folder,
                    None,
                )

            incomplete = app.archive.list_files()[0]
            self.assertEqual(incomplete["status"], "incomplete")
            self.assertEqual(incomplete["folder"], "Incoming")
            self.assertEqual(len(app.archive.get_file(incomplete["id"])["parts"]), 1)
            history = app.archive.list_upload_history()[0]
            self.assertEqual(history["status"], "cancelled")
            self.assertEqual(history["uploaded_bytes"], 4)

            resume_client = FakeDiscordClient()
            resume_event = threading.Event()
            with patch("lollipop.ui.CHUNK_SIZE", 4):
                app._upload_worker(
                    resume_client,
                    [source],
                    "test",
                    app.archive.get_file(incomplete["id"]),
                    resume_event,
                    "",
                    None,
                )

            completed = app.archive.get_file(incomplete["id"])
            self.assertEqual(completed["status"], "complete")
            self.assertEqual(completed["folder"], "Incoming")
            self.assertEqual(len(completed["parts"]), 3)
            self.assertEqual(resume_client.parts_sent, [2, 3])
            self.assertEqual(app.archive.list_upload_history()[0]["status"], "complete")

    def test_encrypted_upload_resumes_consistently_and_downloads(self) -> None:
        password = b"lollipop-test-password"
        protected_password = b"dpapi-protected-test-password"
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "secret.bin"
            source.write_bytes(b"0123456789")
            app = LollipopApp.__new__(LollipopApp)
            app.archive = Archive(root / "archive.sqlite3")
            app.events = queue.Queue()
            app.settings_store = SimpleNamespace(
                unprotect_secret=lambda protected: (
                    password if protected == protected_password else b""
                )
            )
            app._t = lambda text, **values: text.format(**values) if values else text

            cancel_event = threading.Event()
            first_client = FakeDiscordClient(cancel_event)
            with patch("lollipop.ui.CHUNK_SIZE", 8):
                app._upload_worker(
                    first_client,
                    [source],
                    "",
                    None,
                    cancel_event,
                    "",
                    protected_passwords={str(source): protected_password},
                )

                incomplete = app.archive.list_files()[0]
                incomplete_record = app.archive.get_file(incomplete["id"])
                self.assertEqual(incomplete["status"], "incomplete")
                self.assertTrue(incomplete_record["encrypted"])
                self.assertEqual(incomplete_record["remote_size"], 26)
                self.assertEqual(
                    incomplete_record["protected_password"],
                    protected_password,
                )

                resume_client = FakeDiscordClient()
                app._upload_worker(
                    resume_client,
                    [source],
                    "",
                    incomplete_record,
                    threading.Event(),
                    "",
                    protected_passwords={str(source): protected_password},
                )

            complete = app.archive.get_file(incomplete["id"])
            self.assertEqual(complete["status"], "complete")
            self.assertEqual(resume_client.parts_sent, [2, 3, 4])
            self.assertEqual(len(complete["parts"]), 4)
            assert complete is not None

            all_payloads = first_client.payloads + resume_client.payloads
            markers = [item["marker"] for item in all_payloads]
            self.assertTrue(all(marker["encrypted"] for marker in markers))
            self.assertTrue(all("encryption" in marker for marker in markers))
            self.assertTrue(all(password.decode() not in str(marker) for marker in markers))
            self.assertEqual(
                {marker["salt"] for marker in markers},
                {markers[0]["salt"]},
            )
            ordered_payloads = sorted(
                all_payloads,
                key=lambda item: item["marker"]["part"],
            )
            client = FakeEncryptedDownloadClient(ordered_payloads)
            destination = root / "restored.bin"
            app._download_record(
                client,
                complete,
                destination,
                None,
                password,
                None,
            )
            self.assertEqual(destination.read_bytes(), source.read_bytes())

            wrong_password_destination = root / "wrong-password.bin"
            with self.assertRaises(DecryptionError):
                app._download_record(
                    client,
                    complete,
                    wrong_password_destination,
                    None,
                    b"incorrect password",
                    None,
                )
            self.assertFalse(wrong_password_destination.exists())
            self.assertEqual(
                {path.name for path in root.iterdir()},
                {"secret.bin", "archive.sqlite3", "restored.bin"},
            )

    def test_encrypted_password_can_remain_session_only(self) -> None:
        password = b"lollipop-test-password"
        protected_password = b"dpapi-protected-test-password"
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "secret.bin"
            source.write_bytes(b"secret")
            app = LollipopApp.__new__(LollipopApp)
            app.archive = Archive(root / "archive.sqlite3")
            app.events = queue.Queue()
            app.session_encryption_passwords = {}
            app.settings_store = SimpleNamespace(
                unprotect_secret=lambda _protected: password
            )

            app._upload_worker(
                FakeDiscordClient(),
                [source],
                "",
                None,
                threading.Event(),
                "",
                {str(source): protected_password},
                False,
            )

            record = app.archive.get_file(app.archive.list_files()[0]["id"])
            self.assertIsNone(record["protected_password"])
            self.assertEqual(
                app.session_encryption_passwords[record["id"]],
                password,
            )


if __name__ == "__main__":
    unittest.main()
