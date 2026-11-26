import base64
import ctypes
import json
import os
from ctypes import wintypes
from pathlib import Path
from typing import Any

from lollipop.localization import SUPPORTED_LANGUAGES
from lollipop.storage import default_data_dir


class _DataBlob(ctypes.Structure):
    _fields_ = [
        ("cbData", wintypes.DWORD),
        ("pbData", ctypes.POINTER(ctypes.c_byte)),
    ]


def _protect_windows(data: bytes) -> bytes:
    if os.name != "nt":
        raise RuntimeError("Salvare i segreti in modo protetto è supportato solo su Windows.")
    crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    crypt32.CryptProtectData.argtypes = [
        ctypes.POINTER(_DataBlob),
        wintypes.LPCWSTR,
        ctypes.POINTER(_DataBlob),
        ctypes.c_void_p,
        ctypes.c_void_p,
        wintypes.DWORD,
        ctypes.POINTER(_DataBlob),
    ]
    crypt32.CryptProtectData.restype = wintypes.BOOL
    kernel32.LocalFree.argtypes = [ctypes.c_void_p]
    kernel32.LocalFree.restype = ctypes.c_void_p

    input_buffer = ctypes.create_string_buffer(data, len(data))
    input_blob = _DataBlob(
        len(data),
        ctypes.cast(input_buffer, ctypes.POINTER(ctypes.c_byte)),
    )
    output_blob = _DataBlob()
    if not crypt32.CryptProtectData(
        ctypes.byref(input_blob),
        "Lollipop",
        None,
        None,
        None,
        0x1,
        ctypes.byref(output_blob),
    ):
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        return ctypes.string_at(output_blob.pbData, output_blob.cbData)
    finally:
        kernel32.LocalFree(ctypes.cast(output_blob.pbData, ctypes.c_void_p))


def _unprotect_windows(data: bytes) -> bytes:
    if os.name != "nt":
        raise RuntimeError("Leggere i segreti protetti è supportato solo su Windows.")
    crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    crypt32.CryptUnprotectData.argtypes = [
        ctypes.POINTER(_DataBlob),
        ctypes.POINTER(wintypes.LPWSTR),
        ctypes.POINTER(_DataBlob),
        ctypes.c_void_p,
        ctypes.c_void_p,
        wintypes.DWORD,
        ctypes.POINTER(_DataBlob),
    ]
    crypt32.CryptUnprotectData.restype = wintypes.BOOL
    kernel32.LocalFree.argtypes = [ctypes.c_void_p]
    kernel32.LocalFree.restype = ctypes.c_void_p

    input_buffer = ctypes.create_string_buffer(data, len(data))
    input_blob = _DataBlob(
        len(data),
        ctypes.cast(input_buffer, ctypes.POINTER(ctypes.c_byte)),
    )
    output_blob = _DataBlob()
    if not crypt32.CryptUnprotectData(
        ctypes.byref(input_blob),
        None,
        None,
        None,
        None,
        0x1,
        ctypes.byref(output_blob),
    ):
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        return ctypes.string_at(output_blob.pbData, output_blob.cbData)
    finally:
        kernel32.LocalFree(ctypes.cast(output_blob.pbData, ctypes.c_void_p))


class SettingsStore:
    def __init__(self, path: str | Path | None = None) -> None:
        self.path = Path(path) if path is not None else default_data_dir() / "settings.json"
        self.language_path = self.path.with_name("preferences.json")

    @staticmethod
    def protect_secret(secret: bytes) -> bytes:
        return _protect_windows(secret)

    @staticmethod
    def unprotect_secret(secret: bytes) -> bytes:
        return _unprotect_windows(secret)

    def load_language(self) -> str:
        if not self.language_path.exists():
            return "en"
        try:
            data = json.loads(self.language_path.read_text(encoding="utf-8"))
            language = data["language"]
        except (OSError, ValueError, KeyError, TypeError) as error:
            raise RuntimeError(
                f"Impossibile leggere la lingua salvata in {self.language_path}: {error}"
            ) from error
        if not isinstance(language, str) or language not in SUPPORTED_LANGUAGES:
            raise RuntimeError(f"Lingua non supportata nelle impostazioni: {language}")
        return language

    def save_language(self, language: str) -> None:
        if language not in SUPPORTED_LANGUAGES:
            raise ValueError(f"Lingua non supportata: {language}")
        self.language_path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.language_path.with_name(f".{self.language_path.name}.tmp")
        try:
            temporary.write_text(
                json.dumps({"language": language}, indent=2),
                encoding="utf-8",
            )
            os.replace(temporary, self.language_path)
        except OSError:
            temporary.unlink(missing_ok=True)
            raise

    def load(self) -> dict[str, str] | None:
        if not self.path.exists():
            return None
        try:
            data: dict[str, Any] = json.loads(self.path.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                raise ValueError("Formato impostazioni non riconosciuto.")
            if data.get("version") != 1 or not isinstance(data.get("channel_id"), str):
                raise ValueError("Formato impostazioni non riconosciuto.")
            protected_token = base64.b64decode(data["protected_token"], validate=True)
            token = _unprotect_windows(protected_token).decode("utf-8")
        except (OSError, ValueError, KeyError, TypeError, RuntimeError) as error:
            raise RuntimeError(
                f"Impossibile leggere le impostazioni salvate in {self.path}: {error}"
            ) from error
        return {"token": token, "channel_id": data["channel_id"]}

    def save(self, token: str, channel_id: str) -> None:
        if not token:
            raise ValueError("Il token del bot non può essere vuoto.")
        if not channel_id.isdigit():
            raise ValueError("L'ID del canale Discord deve contenere solo cifre.")
        protected_token = _protect_windows(token.encode("utf-8"))
        self.path.parent.mkdir(parents=True, exist_ok=True)
        data = {
            "version": 1,
            "channel_id": channel_id,
            "protected_token": base64.b64encode(protected_token).decode("ascii"),
        }
        temporary = self.path.with_name(f".{self.path.name}.tmp")
        try:
            temporary.write_text(
                json.dumps(data, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            os.replace(temporary, self.path)
        except OSError:
            temporary.unlink(missing_ok=True)
            raise
