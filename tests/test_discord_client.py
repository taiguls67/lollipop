import json
import base64
import unittest
from unittest.mock import patch

from lollipop.discord_client import (
    DiscordClient,
    decode_marker,
    encode_marker,
    message_to_archive_part,
)


class MarkerTests(unittest.TestCase):
    def test_marker_round_trip_preserves_unicode_metadata(self) -> None:
        metadata = {
            "id": "abc123",
            "name": "documento à.pdf",
            "part": 1,
            "parts": 3,
            "tag": "personale",
        }

        self.assertEqual(decode_marker(encode_marker(metadata)), metadata)

    def test_non_lollipop_message_is_ignored(self) -> None:
        self.assertIsNone(decode_marker("un normale messaggio"))

    def test_upload_sends_multipart_and_returns_discord_ids(self) -> None:
        client = DiscordClient("bot-token", "123456")
        response = json.dumps(
            {"id": "message-1", "attachments": [{"id": "attachment-1"}]}
        ).encode()

        with patch.object(client, "_request", return_value=response) as request:
            result = client.send_part("archive.part0001", "LOLLIPOP1:test", b"part-data")

        self.assertEqual(result, {"message_id": "message-1", "attachment_id": "attachment-1"})
        method, path, body, headers = request.call_args.args
        self.assertEqual(method, "POST")
        self.assertEqual(path, "/channels/123456/messages")
        self.assertIn(b"part-data", body)
        self.assertIn(b"multipart/form-data", headers["Content-Type"].encode())

    def test_discord_message_is_parsed_for_archive_sync(self) -> None:
        metadata = {
            "id": "a" * 32,
            "name": "video.mkv",
            "size": 10,
            "tag": "video",
            "sha256": "a" * 64,
            "part": 1,
            "parts": 1,
        }
        message = {
            "id": "message-1",
            "content": encode_marker(metadata),
            "attachments": [{"id": "attachment-1", "size": 10}],
        }

        record = message_to_archive_part(message)

        self.assertEqual(record["file_id"], "a" * 32)
        self.assertEqual(record["part_index"], 1)
        self.assertEqual(record["message_id"], "message-1")
        self.assertEqual(record["part_size"], 10)

    def test_encrypted_marker_uses_ciphertext_size_and_public_crypto_parameters(self) -> None:
        from lollipop.crypto import CIPHER_ID

        plaintext_size = 7
        remote_size = plaintext_size + 16
        metadata = {
            "id": "b" * 32,
            "name": "secret.bin",
            "size": plaintext_size,
            "remote_size": remote_size,
            "tag": "",
            "sha256": "c" * 64,
            "part": 1,
            "parts": 1,
            "encrypted": True,
            "encryption": CIPHER_ID,
            "salt": base64.urlsafe_b64encode(b"s" * 16).decode().rstrip("="),
            "nonce": base64.urlsafe_b64encode(b"n" * 12).decode().rstrip("="),
        }
        message = {
            "id": "message-encrypted",
            "content": encode_marker(metadata),
            "attachments": [
                {"id": "attachment-encrypted", "size": remote_size}
            ],
        }

        record = message_to_archive_part(message)

        self.assertIsNotNone(record)
        self.assertEqual(record["size"], plaintext_size)
        self.assertEqual(record["remote_size"], remote_size)
        self.assertTrue(record["encrypted"])
        self.assertEqual(record["salt"], b"s" * 16)
        self.assertEqual(record["nonce"], b"n" * 12)

    def test_encrypted_marker_with_wrong_transfer_size_is_ignored(self) -> None:
        from lollipop.crypto import CIPHER_ID

        metadata = {
            "id": "d" * 32,
            "name": "secret.bin",
            "size": 7,
            "remote_size": 23,
            "tag": "",
            "sha256": "e" * 64,
            "part": 1,
            "parts": 1,
            "encrypted": True,
            "encryption": CIPHER_ID,
            "salt": base64.urlsafe_b64encode(b"s" * 16).decode().rstrip("="),
            "nonce": base64.urlsafe_b64encode(b"n" * 12).decode().rstrip("="),
        }
        message = {
            "id": "message-encrypted",
            "content": encode_marker(metadata),
            "attachments": [{"id": "attachment-encrypted", "size": 7}],
        }

        self.assertIsNone(message_to_archive_part(message))

    def test_message_history_uses_before_cursor_for_pagination(self) -> None:
        client = DiscordClient("bot-token", "123456")
        first_page = [{"id": str(index)} for index in range(100)]
        first_response = json.dumps(first_page).encode()

        with patch.object(client, "_request", side_effect=[first_response, b"[]"]) as request:
            messages = list(client.iter_messages())

        self.assertEqual(len(messages), 100)
        self.assertIn("before=99", request.call_args.args[1])

    def test_bot_user_id_is_read_from_discord(self) -> None:
        client = DiscordClient("bot-token", "123456")

        with patch.object(client, "_request", return_value=b'{"id":"bot-1"}'):
            self.assertEqual(client.get_bot_user_id(), "bot-1")

    def test_channel_name_is_read_from_discord(self) -> None:
        client = DiscordClient("bot-token", "123456")

        with patch.object(client, "_request", return_value=b'{"name":"project-files"}') as request:
            self.assertEqual(client.get_channel_name(), "project-files")

        request.assert_called_once_with("GET", "/channels/123456")

    def test_invalid_channel_response_is_reported(self) -> None:
        client = DiscordClient("bot-token", "123456")

        with patch.object(client, "_request", return_value=b'{"id":"123456"}'):
            with self.assertRaisesRegex(RuntimeError, "nome del canale"):
                client.get_channel_name()


if __name__ == "__main__":
    unittest.main()
