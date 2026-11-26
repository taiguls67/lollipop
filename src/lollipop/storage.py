import os
import re
import sqlite3
import uuid
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator


def default_data_dir() -> Path:
    if os.name == "nt":
        base = os.environ.get("LOCALAPPDATA")
        if base:
            return Path(base) / "Lollipop"
    return Path.home() / ".local" / "share" / "Lollipop"


class Archive:
    def __init__(self, path: str | Path | None = None) -> None:
        self.path = Path(path) if path is not None else default_data_dir() / "archive.sqlite3"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS files (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    size INTEGER NOT NULL,
                    tag TEXT NOT NULL,
                    sha256 TEXT NOT NULL,
                    total_parts INTEGER NOT NULL,
                    uploaded_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    status TEXT NOT NULL DEFAULT 'uploading',
                    error TEXT,
                    source_path TEXT,
                    display_name TEXT,
                    remote_size INTEGER NOT NULL DEFAULT 0,
                    encrypted INTEGER NOT NULL DEFAULT 0,
                    encryption_salt BLOB,
                    encryption_nonce BLOB,
                    protected_password BLOB
                );
                CREATE TABLE IF NOT EXISTS parts (
                    file_id TEXT NOT NULL REFERENCES files(id) ON DELETE CASCADE,
                    part_index INTEGER NOT NULL,
                    message_id TEXT NOT NULL,
                    attachment_id TEXT NOT NULL,
                    size INTEGER NOT NULL,
                    PRIMARY KEY (file_id, part_index)
                );
                CREATE TABLE IF NOT EXISTS upload_history (
                    id TEXT PRIMARY KEY,
                    file_id TEXT NOT NULL,
                    name TEXT NOT NULL,
                    started_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    finished_at TEXT,
                    status TEXT NOT NULL DEFAULT 'uploading',
                    total_bytes INTEGER NOT NULL,
                    uploaded_bytes INTEGER NOT NULL DEFAULT 0,
                    speed_bps REAL NOT NULL DEFAULT 0,
                    error TEXT
                );
                CREATE TABLE IF NOT EXISTS folders (
                    name TEXT PRIMARY KEY COLLATE NOCASE,
                    color TEXT NOT NULL DEFAULT '#E8F0FE'
                );
                CREATE TABLE IF NOT EXISTS channel_names (
                    channel_id TEXT PRIMARY KEY,
                    name TEXT NOT NULL
                );
                """
            )
            file_columns = {
                row["name"] for row in connection.execute("PRAGMA table_info(files)")
            }
            if "source_path" not in file_columns:
                connection.execute("ALTER TABLE files ADD COLUMN source_path TEXT")
            if "display_name" not in file_columns:
                connection.execute("ALTER TABLE files ADD COLUMN display_name TEXT")
            if "folder" not in file_columns:
                connection.execute(
                    "ALTER TABLE files ADD COLUMN folder TEXT NOT NULL DEFAULT ''"
                )
            if "file_color" not in file_columns:
                connection.execute("ALTER TABLE files ADD COLUMN file_color TEXT")
            for column, definition in (
                ("remote_size", "INTEGER NOT NULL DEFAULT 0"),
                ("encrypted", "INTEGER NOT NULL DEFAULT 0"),
                ("encryption_salt", "BLOB"),
                ("encryption_nonce", "BLOB"),
                ("protected_password", "BLOB"),
            ):
                if column not in file_columns:
                    connection.execute(f"ALTER TABLE files ADD COLUMN {column} {definition}")
            connection.execute(
                "UPDATE files SET remote_size = size WHERE remote_size = 0 AND size > 0"
            )
            connection.execute(
                """
                UPDATE upload_history
                SET status = 'interrupted', finished_at = CURRENT_TIMESTAMP,
                    error = 'App chiusa prima del completamento'
                WHERE status = 'uploading'
                """
            )
            connection.execute(
                "UPDATE files SET status = 'incomplete', error = 'Upload interrotto' "
                "WHERE status = 'uploading'"
            )

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(self.path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def create_file(
        self,
        file_id: str,
        name: str,
        size: int,
        tag: str,
        sha256: str,
        total_parts: int,
        source_path: str | None = None,
        remote_size: int | None = None,
        encrypted: bool = False,
        encryption_salt: bytes | None = None,
        encryption_nonce: bytes | None = None,
        protected_password: bytes | None = None,
    ) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO files (
                    id, name, size, tag, sha256, total_parts, source_path,
                    remote_size, encrypted, encryption_salt, encryption_nonce,
                    protected_password
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    file_id,
                    name,
                    size,
                    tag,
                    sha256,
                    total_parts,
                    source_path,
                    size if remote_size is None else remote_size,
                    int(encrypted),
                    encryption_salt,
                    encryption_nonce,
                    protected_password,
                ),
            )

    def set_encryption_password(self, file_id: str, protected_password: bytes) -> None:
        with self._connect() as connection:
            cursor = connection.execute(
                "UPDATE files SET protected_password = ? WHERE id = ?",
                (protected_password, file_id),
            )
            if cursor.rowcount == 0:
                raise ValueError("Il file selezionato non esiste.")

    def add_part(
        self,
        file_id: str,
        part_index: int,
        message_id: str,
        attachment_id: str,
        size: int,
    ) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO parts (file_id, part_index, message_id, attachment_id, size)
                VALUES (?, ?, ?, ?, ?)
                """,
                (file_id, part_index, message_id, attachment_id, size),
            )

    def complete_file(self, file_id: str) -> None:
        with self._connect() as connection:
            connection.execute(
                "UPDATE files SET status = 'complete', error = NULL WHERE id = ?",
                (file_id,),
            )

    def set_source_path(self, file_id: str, source_path: str) -> None:
        with self._connect() as connection:
            connection.execute(
                "UPDATE files SET source_path = ? WHERE id = ?",
                (source_path, file_id),
            )

    def rename_file(self, file_id: str, display_name: str) -> None:
        with self._connect() as connection:
            connection.execute(
                "UPDATE files SET display_name = ? WHERE id = ?",
                (display_name, file_id),
            )

    @staticmethod
    def _normalize_folder_name(name: str) -> str:
        normalized = name.strip()
        if (
            not normalized
            or len(normalized) > 80
            or normalized in {".", ".."}
            or "/" in normalized
            or "\\" in normalized
            or any(ord(character) < 32 for character in normalized)
        ):
            raise ValueError("Il nome della cartella non è valido.")
        return normalized

    def create_folder(self, name: str, parent: str = "") -> str:
        normalized = self._normalize_folder_name(name)
        parent_path = parent.replace("\\", "/").strip("/")
        with self._connect() as connection:
            if parent_path:
                parent_row = connection.execute(
                    "SELECT name FROM folders WHERE name = ? COLLATE NOCASE",
                    (parent_path,),
                ).fetchone()
                if parent_row is None:
                    raise ValueError("La cartella principale non esiste.")
                parent_path = str(parent_row["name"])
            full_path = f"{parent_path}/{normalized}" if parent_path else normalized
            connection.execute("INSERT OR IGNORE INTO folders (name) VALUES (?)", (full_path,))
            row = connection.execute(
                "SELECT name FROM folders WHERE name = ? COLLATE NOCASE",
                (full_path,),
            ).fetchone()
        if row is None:
            raise RuntimeError("Impossibile creare la cartella.")
        return str(row["name"])

    @staticmethod
    def _relocate_folder_subtree(
        connection: sqlite3.Connection,
        source_path: str,
        destination_path: str,
    ) -> None:
        rows = connection.execute(
            """
            SELECT name FROM folders
            WHERE name = ? COLLATE NOCASE
               OR (substr(name, 1, length(?) + 1) COLLATE NOCASE)
              = (? || '/') COLLATE NOCASE
            ORDER BY length(name)
            """,
            (source_path, source_path, source_path),
        ).fetchall()
        if not rows:
            raise ValueError("La cartella selezionata non esiste.")

        source_names = [str(row["name"]) for row in rows]
        mapping = {
            name: destination_path + name[len(source_path):]
            for name in source_names
        }
        for target_path in mapping.values():
            if (
                len(target_path) > 240
                or any(len(part) > 80 for part in target_path.split("/"))
            ):
                raise ValueError("Il percorso della cartella non è valido.")
            existing = connection.execute(
                "SELECT name FROM folders WHERE name = ? COLLATE NOCASE",
                (target_path,),
            ).fetchone()
            if existing and existing["name"] not in source_names:
                raise ValueError(
                    "La cartella di destinazione contiene già una cartella con lo stesso nome."
                )

        temporary_names = {
            name: f"__lollipop_tmp_{uuid.uuid4().hex}_{index}"
            for index, name in enumerate(source_names)
        }
        for old_name, temporary_name in temporary_names.items():
            connection.execute(
                "UPDATE folders SET name = ? WHERE name = ?",
                (temporary_name, old_name),
            )
        for old_name, new_name in mapping.items():
            connection.execute(
                "UPDATE files SET folder = ? WHERE folder = ?",
                (new_name, old_name),
            )
        for old_name, temporary_name in temporary_names.items():
            connection.execute(
                "UPDATE folders SET name = ? WHERE name = ?",
                (mapping[old_name], temporary_name),
            )

    def rename_folder(self, folder_path: str, new_name: str) -> str:
        normalized_name = self._normalize_folder_name(new_name)
        source_path = folder_path.replace("\\", "/").strip("/")
        if not source_path:
            raise ValueError("La cartella selezionata non esiste.")
        parent_path = source_path.rsplit("/", 1)[0] if "/" in source_path else ""
        with self._connect() as connection:
            source = connection.execute(
                "SELECT name FROM folders WHERE name = ? COLLATE NOCASE",
                (source_path,),
            ).fetchone()
            if source is None:
                raise ValueError("La cartella selezionata non esiste.")
            source_path = str(source["name"])
            parent_path = source_path.rsplit("/", 1)[0] if "/" in source_path else ""
            destination_path = (
                f"{parent_path}/{normalized_name}" if parent_path else normalized_name
            )
            if destination_path == source_path:
                return source_path
            self._relocate_folder_subtree(connection, source_path, destination_path)
        return destination_path

    def move_folder(self, folder_path: str, new_parent: str) -> str:
        source_path = folder_path.replace("\\", "/").strip("/")
        parent_path = new_parent.replace("\\", "/").strip("/")
        with self._connect() as connection:
            source = connection.execute(
                "SELECT name FROM folders WHERE name = ? COLLATE NOCASE",
                (source_path,),
            ).fetchone()
            if source is None:
                raise ValueError("La cartella selezionata non esiste.")
            source_path = str(source["name"])
            if parent_path:
                parent = connection.execute(
                    "SELECT name FROM folders WHERE name = ? COLLATE NOCASE",
                    (parent_path,),
                ).fetchone()
                if parent is None:
                    raise ValueError("La cartella principale non esiste.")
                parent_path = str(parent["name"])
                if (
                    parent_path.casefold() == source_path.casefold()
                    or parent_path.casefold().startswith(source_path.casefold() + "/")
                ):
                    raise ValueError("Non puoi spostare una cartella al suo interno.")

            folder_name = source_path.rsplit("/", 1)[-1]
            destination_path = (
                f"{parent_path}/{folder_name}" if parent_path else folder_name
            )
            if destination_path == source_path:
                return source_path
            self._relocate_folder_subtree(connection, source_path, destination_path)
        return destination_path

    def delete_folder_keep_contents(self, folder_path: str) -> None:
        source_path = folder_path.replace("\\", "/").strip("/")
        if not source_path:
            raise ValueError("La cartella selezionata non esiste.")
        parent_path = source_path.rsplit("/", 1)[0] if "/" in source_path else ""
        with self._connect() as connection:
            source = connection.execute(
                "SELECT name FROM folders WHERE name = ? COLLATE NOCASE",
                (source_path,),
            ).fetchone()
            if source is None:
                raise ValueError("La cartella selezionata non esiste.")
            source_path = str(source["name"])
            parent_path = source_path.rsplit("/", 1)[0] if "/" in source_path else ""
            parent_prefix = f"{source_path}/"
            child_rows = connection.execute(
                """
                SELECT name FROM folders
                WHERE (substr(name, 1, ?) COLLATE NOCASE) = ? COLLATE NOCASE
                  AND instr(substr(name, ?), '/') = 0
                ORDER BY name COLLATE NOCASE
                """,
                (len(parent_prefix), parent_prefix, len(parent_prefix) + 1),
            ).fetchall()
            for child_row in child_rows:
                child_path = str(child_row["name"])
                child_name = child_path[len(parent_prefix):]
                destination_path = (
                    f"{parent_path}/{child_name}" if parent_path else child_name
                )
                self._relocate_folder_subtree(
                    connection,
                    child_path,
                    destination_path,
                )
            connection.execute(
                "UPDATE files SET folder = ? WHERE folder = ?",
                (parent_path, source_path),
            )
            connection.execute(
                "DELETE FROM folders WHERE name = ? COLLATE NOCASE",
                (source_path,),
            )

    def ensure_folder_path(self, folder_path: str) -> str:
        segments = folder_path.replace("\\", "/").strip("/").split("/")
        if not segments or segments == [""]:
            return ""
        parent = ""
        for segment in segments:
            parent = self.create_folder(segment, parent)
        return parent

    def list_folders(self) -> list[dict[str, str]]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT name, color FROM folders ORDER BY name COLLATE NOCASE"
            ).fetchall()
        return [dict(row) for row in rows]

    def list_child_folders(self, parent: str = "") -> list[dict[str, Any]]:
        parent_path = parent.strip("/")
        prefix = f"{parent_path}/" if parent_path else ""
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT folders.name, folders.color,
                       COALESCE(SUM(files.size), 0) AS size
                FROM folders
                LEFT JOIN files
                  ON files.folder = folders.name
                  OR substr(files.folder, 1, length(folders.name) + 1)
                     = folders.name || '/'
                WHERE (substr(folders.name, 1, ?) COLLATE NOCASE) = ? COLLATE NOCASE
                  AND instr(substr(folders.name, ?), '/') = 0
                GROUP BY folders.name
                ORDER BY folders.name COLLATE NOCASE
                """,
                (len(prefix), prefix, len(prefix) + 1),
            ).fetchall()
        return [
            {
                "name": row["name"][len(prefix):],
                "path": row["name"],
                "color": row["color"],
                "size": int(row["size"]),
            }
            for row in rows
        ]

    def assign_file_to_folder(self, file_id: str, folder_path: str) -> None:
        normalized = folder_path.strip()
        with self._connect() as connection:
            if normalized:
                folder = connection.execute(
                    "SELECT name FROM folders WHERE name = ? COLLATE NOCASE",
                    (normalized,),
                ).fetchone()
                if folder is None:
                    raise ValueError("La cartella selezionata non esiste.")
                normalized = str(folder["name"])
            connection.execute(
                "UPDATE files SET folder = ? WHERE id = ?",
                (normalized, file_id),
            )

    def set_folder_color(self, folder_name: str, color: str) -> None:
        normalized_color = color.upper()
        if not re.fullmatch(r"#[0-9A-F]{6}", normalized_color):
            raise ValueError("Il colore della cartella non è valido.")
        with self._connect() as connection:
            cursor = connection.execute(
                "UPDATE folders SET color = ? WHERE name = ? COLLATE NOCASE",
                (normalized_color, folder_name.strip()),
            )
            if cursor.rowcount == 0:
                raise ValueError("La cartella selezionata non esiste.")

    def set_file_color(self, file_id: str, color: str | None) -> None:
        normalized_color = color.upper() if color else None
        if normalized_color is not None and not re.fullmatch(r"#[0-9A-F]{6}", normalized_color):
            raise ValueError("Il colore del file non è valido.")
        with self._connect() as connection:
            cursor = connection.execute(
                "UPDATE files SET file_color = ? WHERE id = ?",
                (normalized_color, file_id),
            )
            if cursor.rowcount == 0:
                raise ValueError("Il file selezionato non esiste.")

    def get_channel_name(self, channel_id: str) -> str | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT name FROM channel_names WHERE channel_id = ?",
                (channel_id,),
            ).fetchone()
        return str(row["name"]) if row else None

    def set_channel_name(self, channel_id: str, name: str) -> None:
        normalized_name = name.strip()
        if not normalized_name:
            raise ValueError("Il nome del canale non può essere vuoto.")
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO channel_names (channel_id, name) VALUES (?, ?)
                ON CONFLICT(channel_id) DO UPDATE SET name = excluded.name
                """,
                (channel_id, normalized_name),
            )

    def get_uploaded_bytes(self) -> int:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT COALESCE(SUM(size), 0) AS total FROM parts"
            ).fetchone()
        return int(row["total"])

    def fail_file(self, file_id: str, error: str) -> None:
        with self._connect() as connection:
            connection.execute(
                "UPDATE files SET status = 'incomplete', error = ? WHERE id = ?",
                (error[:1000], file_id),
            )

    def create_upload(
        self,
        upload_id: str,
        file_id: str,
        name: str,
        total_bytes: int,
    ) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO upload_history (id, file_id, name, total_bytes)
                VALUES (?, ?, ?, ?)
                """,
                (upload_id, file_id, name, total_bytes),
            )

    def update_upload_progress(
        self,
        upload_id: str,
        uploaded_bytes: int,
        speed_bps: float,
    ) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                UPDATE upload_history
                SET uploaded_bytes = ?, speed_bps = ?
                WHERE id = ?
                """,
                (uploaded_bytes, speed_bps, upload_id),
            )

    def finish_upload(self, upload_id: str, status: str, error: str | None = None) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                UPDATE upload_history
                SET status = ?, error = ?, finished_at = CURRENT_TIMESTAMP
                WHERE id = ?
                """,
                (status, error[:1000] if error else None, upload_id),
            )

    def list_upload_history(self, query: str = "") -> list[dict[str, Any]]:
        search = f"%{query.strip()}%"
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT id, file_id, name, started_at, finished_at, status,
                       total_bytes, uploaded_bytes, speed_bps, error
                FROM upload_history
                WHERE ? = '%%' OR name LIKE ? OR status LIKE ? OR error LIKE ?
                ORDER BY started_at DESC, rowid DESC
                """,
                (search, search, search, search),
            ).fetchall()
        return [dict(row) for row in rows]

    def remove_file(self, file_id: str) -> None:
        with self._connect() as connection:
            connection.execute("DELETE FROM files WHERE id = ?", (file_id,))

    def clear_files(self) -> None:
        with self._connect() as connection:
            connection.execute("DELETE FROM files")

    def remove_upload_history(self, upload_id: str) -> None:
        with self._connect() as connection:
            connection.execute("DELETE FROM upload_history WHERE id = ?", (upload_id,))

    def clear_upload_history(self) -> None:
        with self._connect() as connection:
            connection.execute("DELETE FROM upload_history")

    def sync_from_discord(self, records: list[dict[str, Any]]) -> tuple[int, int]:
        grouped: dict[str, dict[str, Any]] = {}
        for record in records:
            file_id = record["file_id"]
            metadata = {
                "name": record["name"],
                "size": record["size"],
                "remote_size": record.get("remote_size", record["size"]),
                "encrypted": record.get("encrypted", False),
                "encryption_salt": record.get("salt"),
                "encryption_nonce": record.get("nonce"),
                "tag": record["tag"],
                "sha256": record["sha256"],
                "total_parts": record["total_parts"],
            }
            group = grouped.setdefault(
                file_id,
                {"metadata": metadata, "parts": {}, "conflict": False},
            )
            if group["metadata"] != metadata:
                group["conflict"] = True
                continue
            group["parts"].setdefault(record["part_index"], record)

        complete_count = 0
        incomplete_count = 0
        with self._connect() as connection:
            known_ids = {
                row["id"] for row in connection.execute("SELECT id FROM files")
            }
            missing_ids = known_ids - grouped.keys()
            for file_id in missing_ids:
                connection.execute("DELETE FROM parts WHERE file_id = ?", (file_id,))
                connection.execute(
                    """
                    UPDATE files
                    SET status = 'incomplete',
                        error = 'File non trovato nel canale Discord durante la sincronizzazione'
                    WHERE id = ?
                    """,
                    (file_id,),
                )
                incomplete_count += 1

            for file_id, group in grouped.items():
                metadata = group["metadata"]
                indexed_parts = set(group["parts"])
                complete = (
                    not group["conflict"]
                    and len(indexed_parts) == metadata["total_parts"]
                )
                if complete:
                    error = None
                    complete_count += 1
                else:
                    missing_count = max(0, metadata["total_parts"] - len(indexed_parts))
                    error = (
                        f"Indice Discord incompleto: mancano {missing_count} parti"
                        if not group["conflict"]
                        else "Metadati Discord discordanti tra le parti"
                    )
                    incomplete_count += 1

                connection.execute(
                    """
                    INSERT INTO files (
                        id, name, size, tag, sha256, total_parts, status, error,
                        remote_size, encrypted, encryption_salt, encryption_nonce
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(id) DO UPDATE SET
                        name = excluded.name,
                        size = excluded.size,
                        tag = excluded.tag,
                        sha256 = excluded.sha256,
                        total_parts = excluded.total_parts,
                        remote_size = excluded.remote_size,
                        encrypted = excluded.encrypted,
                        encryption_salt = excluded.encryption_salt,
                        encryption_nonce = excluded.encryption_nonce,
                        protected_password = CASE
                            WHEN files.encrypted = excluded.encrypted
                             AND files.encryption_salt IS excluded.encryption_salt
                             AND files.encryption_nonce IS excluded.encryption_nonce
                            THEN files.protected_password
                            ELSE NULL
                        END,
                        status = excluded.status,
                        error = excluded.error
                    """,
                    (
                        file_id,
                        metadata["name"],
                        metadata["size"],
                        metadata["tag"],
                        metadata["sha256"],
                        metadata["total_parts"],
                        "complete" if complete else "incomplete",
                        error,
                        metadata["remote_size"],
                        int(metadata["encrypted"]),
                        metadata["encryption_salt"],
                        metadata["encryption_nonce"],
                    ),
                )
                connection.execute("DELETE FROM parts WHERE file_id = ?", (file_id,))
                connection.executemany(
                    """
                    INSERT INTO parts (file_id, part_index, message_id, attachment_id, size)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    [
                        (
                            file_id,
                            part_index,
                            part["message_id"],
                            part["attachment_id"],
                            part["part_size"],
                        )
                        for part_index, part in group["parts"].items()
                    ],
                )
        return complete_count, incomplete_count

    def list_files(
        self,
        query: str = "",
        folder: str | None = None,
        recursive: bool = False,
    ) -> list[dict[str, Any]]:
        search = f"%{query.strip()}%"
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT files.rowid AS row_number, files.id,
                       COALESCE(files.display_name, files.name) AS name,
                       files.size, files.tag, files.sha256, files.total_parts,
                       files.uploaded_at, files.status, files.error, files.source_path,
                       files.folder, folders.color AS folder_color, files.file_color,
                       files.remote_size, files.encrypted,
                       (SELECT message_id FROM parts
                        WHERE parts.file_id = files.id
                        ORDER BY part_index LIMIT 1) AS first_message_id
                FROM files
                LEFT JOIN folders ON folders.name = files.folder
                WHERE (? = '%%' OR files.name LIKE ?
                       OR COALESCE(files.display_name, '') LIKE ? OR files.tag LIKE ?)
                  AND (
                      ? IS NULL OR files.folder = ? COLLATE NOCASE
                      OR (
                          ? = 1
                          AND (substr(files.folder, 1, length(?) + 1) COLLATE NOCASE)
                              = (? || '/') COLLATE NOCASE
                      )
                  )
                ORDER BY files.uploaded_at DESC, files.rowid DESC
                """,
                (
                    search,
                    search,
                    search,
                    search,
                    folder,
                    folder,
                    int(recursive),
                    folder,
                    folder,
                ),
            ).fetchall()
        return [dict(row) for row in rows]

    def get_file(self, file_id: str) -> dict[str, Any] | None:
        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT files.id, files.name, files.display_name, files.size, files.tag,
                       files.sha256, files.total_parts, files.uploaded_at, files.status,
                       files.error, files.source_path, files.folder, folders.color AS folder_color,
                       files.file_color, files.remote_size, files.encrypted,
                       files.encryption_salt, files.encryption_nonce,
                       files.protected_password
                FROM files
                LEFT JOIN folders ON folders.name = files.folder
                WHERE files.id = ?
                """,
                (file_id,),
            ).fetchone()
            if row is None:
                return None
            result = dict(row)
            parts = connection.execute(
                """
                SELECT part_index, message_id, attachment_id, size
                FROM parts WHERE file_id = ? ORDER BY part_index
                """,
                (file_id,),
            ).fetchall()
            result["parts"] = [dict(part) for part in parts]
            return result
