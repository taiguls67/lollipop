import sqlite3
import tempfile
import unittest
from pathlib import Path

from lollipop.storage import Archive


class ArchiveTests(unittest.TestCase):
    def test_file_and_parts_are_stored_and_searchable(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            archive = Archive(Path(directory) / "archive.sqlite3")
            archive.create_file("abc", "video.mkv", 123, "series", "f" * 64, 2)
            archive.add_part("abc", 1, "message-1", "attachment-1", 100)
            archive.add_part("abc", 2, "message-2", "attachment-2", 23)
            archive.complete_file("abc")

            listed = archive.list_files("series")[0]
            self.assertEqual(listed["name"], "video.mkv")
            self.assertEqual(listed["first_message_id"], "message-1")
            self.assertGreater(listed["row_number"], 0)
            file_record = archive.get_file("abc")
            self.assertIsNotNone(file_record)
            self.assertEqual([part["part_index"] for part in file_record["parts"]], [1, 2])
            self.assertEqual(file_record["status"], "complete")

    def test_failed_upload_is_visible_in_archive(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            archive = Archive(Path(directory) / "archive.sqlite3")
            archive.create_file("abc", "large.bin", 50, "", "a" * 64, 1)
            archive.fail_file("abc", "Discord unavailable")

            record = archive.list_files()[0]
            self.assertEqual(record["status"], "incomplete")
            self.assertEqual(record["error"], "Discord unavailable")

    def test_discord_sync_restores_files_and_marks_missing_parts(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            archive = Archive(Path(directory) / "archive.sqlite3")
            archive.create_file(
                "stale", "old.bin", 1, "", "a" * 64, 1, "C:/old.bin"
            )
            archive.add_part("stale", 1, "old-message", "old-attachment", 1)

            synced = [
                {
                    "file_id": "restored",
                    "name": "new.bin",
                    "size": 1,
                    "tag": "tag",
                    "sha256": "b" * 64,
                    "total_parts": 1,
                    "part_index": 1,
                    "message_id": "message-1",
                    "attachment_id": "attachment-1",
                    "part_size": 1,
                },
                {
                    "file_id": "partial",
                    "name": "partial.bin",
                    "size": 9,
                    "tag": "",
                    "sha256": "c" * 64,
                    "total_parts": 2,
                    "part_index": 1,
                    "message_id": "message-2",
                    "attachment_id": "attachment-2",
                    "part_size": 8,
                },
            ]

            self.assertEqual(archive.sync_from_discord(synced), (1, 2))
            restored = archive.get_file("restored")
            partial = archive.get_file("partial")
            stale = archive.get_file("stale")
            self.assertEqual(restored["status"], "complete")
            self.assertEqual(partial["status"], "incomplete")
            self.assertEqual(partial["error"], "Indice Discord incompleto: mancano 1 parti")
            self.assertEqual(stale["status"], "incomplete")
            self.assertEqual(stale["source_path"], "C:/old.bin")
            self.assertEqual(stale["parts"], [])

    def test_upload_history_keeps_progress_and_error_details(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            archive = Archive(Path(directory) / "archive.sqlite3")
            archive.create_upload("upload-1", "file-1", "video.mkv", 100)
            archive.update_upload_progress("upload-1", 40, 20.5)
            archive.finish_upload("upload-1", "failed", "Network error")

            record = archive.list_upload_history()[0]
            self.assertEqual(record["uploaded_bytes"], 40)
            self.assertEqual(record["speed_bps"], 20.5)
            self.assertEqual(record["status"], "failed")
            self.assertEqual(record["error"], "Network error")

    def test_folder_assignment_color_and_uploaded_bytes(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            archive = Archive(Path(directory) / "archive.sqlite3")
            archive.create_file("abc", "video.mkv", 123, "", "f" * 64, 2)
            archive.add_part("abc", 1, "message-1", "attachment-1", 100)
            archive.add_part("abc", 2, "message-2", "attachment-2", 23)
            archive.create_file("child", "report.pdf", 45, "", "a" * 64, 1)
            folder = archive.create_folder("Projects")
            child_folder = archive.create_folder("2026", folder)
            archive.assign_file_to_folder("abc", folder)
            archive.assign_file_to_folder("child", child_folder)
            archive.set_folder_color(folder, "#AABBCC")
            archive.set_file_color("abc", "#123456")

            listed = archive.list_files(folder=folder)[0]
            record = archive.get_file("abc")

            self.assertEqual(listed["folder"], "Projects")
            self.assertEqual(listed["folder_color"], "#AABBCC")
            self.assertEqual(listed["file_color"], "#123456")
            self.assertEqual(record["folder"], "Projects")
            self.assertEqual(record["file_color"], "#123456")
            self.assertEqual(archive.get_uploaded_bytes(), 123)
            self.assertEqual(
                len(archive.list_files(folder=folder, recursive=True)),
                2,
            )
            self.assertEqual(
                archive.list_folders(),
                [
                    {"name": "Projects", "color": "#AABBCC"},
                    {"name": "Projects/2026", "color": "#E8F0FE"},
                ],
            )
            self.assertEqual(
                archive.list_child_folders(folder),
                [
                    {
                        "name": "2026",
                        "path": child_folder,
                        "color": "#E8F0FE",
                        "size": 45,
                    }
                ],
            )
            self.assertEqual(
                archive.list_child_folders(""),
                [
                    {
                        "name": "Projects",
                        "path": "Projects",
                        "color": "#AABBCC",
                        "size": 168,
                    }
                ],
            )

    def test_sync_preserves_encryption_metadata_and_local_protected_password(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            archive = Archive(Path(directory) / "archive.sqlite3")
            file_id = "f" * 32
            salt = b"s" * 16
            nonce = b"n" * 12
            protected_password = b"dpapi-protected-value"
            archive.create_file(
                file_id,
                "secret.bin",
                7,
                "",
                "a" * 64,
                1,
                remote_size=23,
                encrypted=True,
                encryption_salt=salt,
                encryption_nonce=nonce,
                protected_password=protected_password,
            )

            archive.sync_from_discord(
                [
                    {
                        "file_id": file_id,
                        "name": "secret.bin",
                        "size": 7,
                        "remote_size": 23,
                        "encrypted": True,
                        "salt": salt,
                        "nonce": nonce,
                        "tag": "",
                        "sha256": "a" * 64,
                        "total_parts": 1,
                        "part_index": 1,
                        "message_id": "message",
                        "attachment_id": "attachment",
                        "part_size": 23,
                    }
                ]
            )

            record = archive.get_file(file_id)
            self.assertEqual(record["remote_size"], 23)
            self.assertEqual(record["encrypted"], 1)
            self.assertEqual(record["encryption_salt"], salt)
            self.assertEqual(record["encryption_nonce"], nonce)
            self.assertEqual(record["protected_password"], protected_password)

    def test_folder_assignment_survives_discord_sync(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            archive = Archive(Path(directory) / "archive.sqlite3")
            file_id = "a" * 32
            archive.create_file(file_id, "original.bin", 1, "", "a" * 64, 1)
            folder = archive.create_folder("Work")
            archive.assign_file_to_folder(file_id, folder)
            archive.sync_from_discord(
                [
                    {
                        "file_id": file_id,
                        "name": "original.bin",
                        "size": 1,
                        "tag": "",
                        "sha256": "a" * 64,
                        "total_parts": 1,
                        "part_index": 1,
                        "message_id": "message",
                        "attachment_id": "attachment",
                        "part_size": 1,
                    }
                ]
            )

            self.assertEqual(archive.get_file(file_id)["folder"], "Work")

    def test_channel_name_is_cached_by_channel_id(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            archive = Archive(Path(directory) / "archive.sqlite3")

            archive.set_channel_name("123", "project-files")

            self.assertEqual(archive.get_channel_name("123"), "project-files")
            self.assertIsNone(archive.get_channel_name("456"))

    def test_nested_folder_paths_are_created_and_listed_by_parent(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            archive = Archive(Path(directory) / "archive.sqlite3")

            path = archive.ensure_folder_path("Projects/2026/Reports")

            self.assertEqual(path, "Projects/2026/Reports")
            self.assertEqual(
                archive.list_child_folders("Projects/2026"),
                [
                    {
                        "name": "Reports",
                        "path": path,
                        "color": "#E8F0FE",
                        "size": 0,
                    }
                ],
            )

    def test_renaming_and_moving_folder_subtrees_preserves_files_and_colors(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            archive = Archive(Path(directory) / "archive.sqlite3")
            source = archive.create_folder("Drafts")
            child = archive.create_folder("Notes", source)
            archive.set_folder_color(child, "#AABBCC")
            archive.create_file("file-1", "note.txt", 5, "", "a" * 64, 1)
            archive.assign_file_to_folder("file-1", child)

            renamed = archive.rename_folder(source, "Final")
            archive.create_folder("Archive")
            moved = archive.move_folder(renamed, "Archive")

            self.assertEqual(moved, "Archive/Final")
            self.assertEqual(archive.get_file("file-1")["folder"], "Archive/Final/Notes")
            self.assertEqual(
                archive.list_child_folders("Archive/Final"),
                [
                    {
                        "name": "Notes",
                        "path": "Archive/Final/Notes",
                        "color": "#AABBCC",
                        "size": 5,
                    }
                ],
            )

    def test_deleting_folder_moves_files_and_child_folders_to_parent(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            archive = Archive(Path(directory) / "archive.sqlite3")
            archive.create_folder("Parent")
            folder = archive.create_folder("Old", "Parent")
            child = archive.create_folder("Keep", folder)
            nested = archive.create_folder("Nested", child)
            archive.set_folder_color(child, "#AABBCC")
            archive.create_file("direct", "direct.txt", 3, "", "a" * 64, 1)
            archive.assign_file_to_folder("direct", folder)
            archive.create_file("nested", "nested.txt", 7, "", "b" * 64, 1)
            archive.assign_file_to_folder("nested", nested)

            archive.delete_folder_keep_contents(folder)

            self.assertEqual(archive.get_file("direct")["folder"], "Parent")
            self.assertEqual(archive.get_file("nested")["folder"], "Parent/Keep/Nested")
            self.assertEqual(
                archive.list_child_folders("Parent"),
                [
                    {
                        "name": "Keep",
                        "path": "Parent/Keep",
                        "color": "#AABBCC",
                        "size": 7,
                    }
                ],
            )

    def test_folder_relocation_collision_rolls_back_without_losing_contents(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            archive = Archive(Path(directory) / "archive.sqlite3")
            archive.create_folder("Parent")
            folder = archive.create_folder("Old", "Parent")
            child = archive.create_folder("Keep", folder)
            archive.create_folder("Keep", "Parent")
            archive.create_file("file-1", "file.txt", 2, "", "a" * 64, 1)
            archive.assign_file_to_folder("file-1", child)

            with self.assertRaises(ValueError):
                archive.delete_folder_keep_contents(folder)

            self.assertEqual(archive.get_file("file-1")["folder"], child)
            self.assertIn(folder, [item["name"] for item in archive.list_folders()])
            self.assertIn(child, [item["name"] for item in archive.list_folders()])

    def test_local_rename_survives_discord_sync(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            archive = Archive(Path(directory) / "archive.sqlite3")
            file_id = "a" * 32
            archive.create_file(file_id, "original.bin", 1, "", "a" * 64, 1)
            archive.rename_file(file_id, "friendly-name.bin")
            archive.sync_from_discord(
                [
                    {
                        "file_id": file_id,
                        "name": "original.bin",
                        "size": 1,
                        "tag": "",
                        "sha256": "a" * 64,
                        "total_parts": 1,
                        "part_index": 1,
                        "message_id": "message",
                        "attachment_id": "attachment",
                        "part_size": 1,
                    }
                ]
            )

            self.assertEqual(archive.list_files()[0]["name"], "friendly-name.bin")
            self.assertEqual(archive.get_file(file_id)["name"], "original.bin")

    def test_existing_archive_is_migrated_without_losing_files(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "archive.sqlite3"
            connection = sqlite3.connect(path)
            try:
                connection.executescript(
                    """
                    CREATE TABLE files (
                        id TEXT PRIMARY KEY, name TEXT NOT NULL, size INTEGER NOT NULL,
                        tag TEXT NOT NULL, sha256 TEXT NOT NULL, total_parts INTEGER NOT NULL,
                        uploaded_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                        status TEXT NOT NULL DEFAULT 'uploading', error TEXT
                    );
                    CREATE TABLE parts (
                        file_id TEXT NOT NULL, part_index INTEGER NOT NULL,
                        message_id TEXT NOT NULL, attachment_id TEXT NOT NULL,
                        size INTEGER NOT NULL, PRIMARY KEY (file_id, part_index)
                    );
                    INSERT INTO files (id, name, size, tag, sha256, total_parts, status)
                    VALUES ('old', 'old.bin', 4, '', 'd', 1, 'complete');
                    """
                )
            finally:
                connection.close()

            archive = Archive(path)
            record = archive.get_file("old")

            self.assertEqual(record["name"], "old.bin")
            self.assertIsNone(record["source_path"])
            self.assertEqual(record["remote_size"], 4)
            self.assertFalse(record["encrypted"])
            self.assertEqual(archive.list_upload_history(), [])
