import base64
import json
import secrets
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Callable, Iterator

from lollipop.crypto import CIPHER_ID


API_BASE = "https://discord.com/api/v10"
CHUNK_SIZE = 8 * 1024 * 1024


def encode_marker(metadata: dict[str, Any]) -> str:
    payload = json.dumps(metadata, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    encoded = base64.urlsafe_b64encode(payload).decode("ascii").rstrip("=")
    return f"LOLLIPOP1:{encoded}"


def decode_marker(content: str) -> dict[str, Any] | None:
    prefix = "LOLLIPOP1:"
    if not content.startswith(prefix):
        return None
    encoded = content[len(prefix):]
    encoded += "=" * (-len(encoded) % 4)
    try:
        result = json.loads(base64.urlsafe_b64decode(encoded).decode("utf-8"))
    except (ValueError, UnicodeDecodeError, json.JSONDecodeError):
        return None
    return result if isinstance(result, dict) else None


def message_to_archive_part(message: dict[str, Any]) -> dict[str, Any] | None:
    content = message.get("content")
    if not isinstance(content, str):
        return None
    metadata = decode_marker(content)
    if metadata is None:
        return None

    file_id = metadata.get("id")
    name = metadata.get("name")
    size = metadata.get("size")
    tag = metadata.get("tag")
    checksum = metadata.get("sha256")
    part_index = metadata.get("part")
    total_parts = metadata.get("parts")
    encrypted = metadata.get("encrypted", False)
    remote_size = metadata.get("remote_size", size)
    salt_value = metadata.get("salt")
    nonce_value = metadata.get("nonce")
    salt: bytes | None = None
    nonce: bytes | None = None
    if encrypted is True and isinstance(salt_value, str) and isinstance(nonce_value, str):
        try:
            salt = base64.b64decode(
                salt_value + "=" * (-len(salt_value) % 4),
                altchars=b"-_",
                validate=True,
            )
            nonce = base64.b64decode(
                nonce_value + "=" * (-len(nonce_value) % 4),
                altchars=b"-_",
                validate=True,
            )
        except (ValueError, base64.binascii.Error):
            return None
    if (
        not isinstance(file_id, str)
        or len(file_id) != 32
        or any(character not in "0123456789abcdef" for character in file_id)
        or not isinstance(name, str)
        or not isinstance(size, int)
        or isinstance(size, bool)
        or size < 0
        or not isinstance(remote_size, int)
        or isinstance(remote_size, bool)
        or remote_size < 0
        or not isinstance(encrypted, bool)
        or (not encrypted and remote_size != size)
        or (
            encrypted
            and (
                remote_size != size + 16
                or metadata.get("encryption") != CIPHER_ID
                or salt is None
                or len(salt) != 16
                or nonce is None
                or len(nonce) != 12
            )
        )
        or not isinstance(tag, str)
        or len(tag) > 128
        or not isinstance(checksum, str)
        or len(checksum) != 64
        or any(character not in "0123456789abcdef" for character in checksum.lower())
        or not isinstance(part_index, int)
        or isinstance(part_index, bool)
        or not isinstance(total_parts, int)
        or isinstance(total_parts, bool)
        or total_parts < 1
        or not 1 <= part_index <= total_parts
        or total_parts != max(1, (remote_size + CHUNK_SIZE - 1) // CHUNK_SIZE)
    ):
        return None

    attachments = message.get("attachments")
    if not isinstance(attachments, list) or not attachments:
        return None
    attachment = attachments[0]
    if not isinstance(attachment, dict):
        return None
    message_id = message.get("id")
    attachment_id = attachment.get("id")
    part_size = attachment.get("size")
    if (
        not isinstance(message_id, (str, int))
        or not isinstance(attachment_id, (str, int))
        or not isinstance(part_size, int)
        or isinstance(part_size, bool)
        or part_size < 0
        or part_size != max(
            0,
            min(CHUNK_SIZE, remote_size - (part_index - 1) * CHUNK_SIZE),
        )
    ):
        return None
    return {
        "file_id": file_id,
        "name": name,
        "size": size,
        "remote_size": remote_size,
        "encrypted": encrypted,
        "salt": salt,
        "nonce": nonce,
        "tag": tag,
        "sha256": checksum.lower(),
        "part_index": part_index,
        "total_parts": total_parts,
        "message_id": str(message_id),
        "attachment_id": str(attachment_id),
        "part_size": part_size,
    }


class DiscordClient:
    def __init__(self, token: str, channel_id: str) -> None:
        self.token = token.strip()
        self.channel_id = channel_id.strip()
        if not self.token:
            raise ValueError("Inserisci il token del bot Discord.")
        if not self.channel_id.isdigit():
            raise ValueError("L'ID del canale Discord deve contenere solo cifre.")

    def _request(
        self,
        method: str,
        path: str,
        body: bytes | None = None,
        headers: dict[str, str] | None = None,
    ) -> bytes:
        request_headers = {
            "Authorization": f"Bot {self.token}",
            "User-Agent": "Lollipop/0.1",
        }
        if headers:
            request_headers.update(headers)
        request = urllib.request.Request(
            f"{API_BASE}{path}",
            data=body,
            headers=request_headers,
            method=method,
        )
        for attempt in range(5):
            try:
                with urllib.request.urlopen(request, timeout=90) as response:
                    return response.read()
            except urllib.error.HTTPError as error:
                details = error.read().decode("utf-8", errors="replace")
                if error.code == 429 and attempt < 4:
                    retry_after = error.headers.get("Retry-After")
                    try:
                        delay = float(retry_after) if retry_after else 1.0
                    except ValueError:
                        delay = 1.0
                    time.sleep(min(max(delay, 0.1), 30.0))
                    continue
                try:
                    message = json.loads(details).get("message", details)
                except (ValueError, AttributeError):
                    message = details or error.reason
                raise RuntimeError(f"Discord API ({error.code}): {message}") from error
            except urllib.error.URLError as error:
                raise RuntimeError(f"Connessione a Discord non riuscita: {error.reason}") from error
        raise RuntimeError("Discord ha continuato a limitare le richieste. Riprova più tardi.")

    def send_part(self, upload_name: str, content: str, data: bytes) -> dict[str, Any]:
        boundary = f"----Lollipop{secrets.token_hex(16)}"
        payload = json.dumps(
            {"content": content, "allowed_mentions": {"parse": []}},
            ensure_ascii=False,
        ).encode("utf-8")
        safe_name = upload_name.replace("\\", "_").replace('"', "_")
        safe_name = safe_name.replace("\r", "_").replace("\n", "_")
        body = b"".join(
            (
                f"--{boundary}\r\n".encode(),
                b'Content-Disposition: form-data; name="payload_json"\r\n',
                b"Content-Type: application/json\r\n\r\n",
                payload,
                b"\r\n",
                f"--{boundary}\r\n".encode(),
                f'Content-Disposition: form-data; name="files[0]"; filename="{safe_name}"\r\n'.encode("utf-8"),
                b"Content-Type: application/octet-stream\r\n\r\n",
                data,
                b"\r\n",
                f"--{boundary}--\r\n".encode(),
            )
        )
        response = self._request(
            "POST",
            f"/channels/{self.channel_id}/messages",
            body,
            {"Content-Type": f"multipart/form-data; boundary={boundary}"},
        )
        try:
            result = json.loads(response)
            attachment = result["attachments"][0]
            return {
                "message_id": str(result["id"]),
                "attachment_id": str(attachment["id"]),
            }
        except (ValueError, KeyError, IndexError, TypeError) as error:
            raise RuntimeError("Discord ha accettato una risposta non valida durante l'upload.") from error

    def get_message(self, message_id: str) -> dict[str, Any]:
        response = self._request(
            "GET",
            f"/channels/{self.channel_id}/messages/{urllib.parse.quote(message_id)}",
        )
        try:
            result = json.loads(response)
        except (ValueError, UnicodeDecodeError) as error:
            raise RuntimeError("Discord ha restituito un messaggio non valido.") from error
        if not isinstance(result, dict):
            raise RuntimeError("Discord ha restituito un messaggio non valido.")
        return result

    def delete_message(self, message_id: str) -> None:
        self._request(
            "DELETE",
            f"/channels/{self.channel_id}/messages/{urllib.parse.quote(message_id)}",
        )

    def get_channel_name(self) -> str:
        response = self._request("GET", f"/channels/{self.channel_id}")
        try:
            channel = json.loads(response)
        except (ValueError, UnicodeDecodeError) as error:
            raise RuntimeError(
                "Discord ha restituito informazioni sul canale non valide."
            ) from error
        if not isinstance(channel, dict) or not isinstance(channel.get("name"), str):
            raise RuntimeError("Discord non ha restituito il nome del canale.")
        name = channel["name"].strip()
        if not name:
            raise RuntimeError("Discord non ha restituito il nome del canale.")
        return name

    def get_bot_user_id(self) -> str:
        response = self._request("GET", "/users/@me")
        try:
            result = json.loads(response)
            user_id = result["id"]
        except (ValueError, KeyError, TypeError) as error:
            raise RuntimeError("Discord non ha restituito l'identità del bot.") from error
        if not isinstance(user_id, (str, int)):
            raise RuntimeError("Discord non ha restituito l'identità del bot.")
        return str(user_id)

    def iter_messages(
        self,
        on_page: Callable[[int, int], None] | None = None,
    ) -> Iterator[dict[str, Any]]:
        before: str | None = None
        page_number = 0
        fetched = 0
        while True:
            path = f"/channels/{self.channel_id}/messages?limit=100"
            if before is not None:
                path += f"&before={urllib.parse.quote(before)}"
            response = self._request("GET", path)
            try:
                messages = json.loads(response)
            except (ValueError, UnicodeDecodeError) as error:
                raise RuntimeError("Discord ha restituito una pagina di messaggi non valida.") from error
            if not isinstance(messages, list):
                raise RuntimeError("Discord ha restituito una pagina di messaggi non valida.")
            if not messages:
                return

            page_number += 1
            fetched += len(messages)
            if on_page:
                on_page(page_number, fetched)
            for message in messages:
                if isinstance(message, dict):
                    yield message

            if len(messages) < 100:
                return
            next_before = messages[-1].get("id")
            if not isinstance(next_before, (str, int)) or str(next_before) == before:
                raise RuntimeError("Discord non ha restituito un cursore valido per la sincronizzazione.")
            before = str(next_before)

    def download_attachment(
        self,
        url: str,
        destination: Path,
        progress: Callable[[int], None] | None = None,
    ) -> int:
        parsed = urllib.parse.urlsplit(url)
        hostname = parsed.hostname or ""
        if (
            parsed.scheme != "https"
            or not hostname
            or not (hostname == "discordapp.com" or hostname.endswith(".discordapp.com"))
        ):
            raise RuntimeError("URL allegato Discord non valido.")
        request = urllib.request.Request(url, headers={"User-Agent": "Lollipop/0.1"})
        downloaded = 0
        with urllib.request.urlopen(request, timeout=90) as response, destination.open("wb") as output:
            while True:
                block = response.read(1024 * 1024)
                if not block:
                    break
                output.write(block)
                downloaded += len(block)
                if progress:
                    progress(len(block))
        return downloaded
