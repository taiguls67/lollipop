import os
import tempfile
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QCoreApplication, QEvent
from PySide6.QtWidgets import QApplication, QPushButton

from lollipop.qt_ui import QtLollipopApp, _file_icon_for_name, _folder_icon


class QtUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.application = QApplication.instance() or QApplication([])

    def setUp(self) -> None:
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.environment = patch.dict(
            os.environ,
            {"LOCALAPPDATA": self.temporary_directory.name},
        )
        self.environment.start()
        self.window = QtLollipopApp()

    def tearDown(self) -> None:
        self.window.close()
        self.window.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        self.application.processEvents()
        self.window = None
        self.environment.stop()
        self.temporary_directory.cleanup()

    def test_folder_navigation_shows_nested_folder_and_aggregate_size(self) -> None:
        self.window.archive.create_folder("Projects")
        self.window.archive.create_folder("Reports", "Projects")
        self.window.archive.create_file(
            "file-1",
            "summary.txt",
            7,
            "",
            "0" * 64,
            1,
        )
        self.window.archive.assign_file_to_folder("file-1", "Projects/Reports")

        self.window.refresh_archive()
        projects = self.window.tree.topLevelItem(0)
        self.assertEqual(projects.text(3), "Projects")
        self.assertEqual(projects.text(5), "7 B")

        self.window.tree.setCurrentItem(projects)
        self.window.open_selected_folder()
        reports = self.window.tree.topLevelItem(0)
        self.assertEqual(reports.text(3), "Reports")
        self.assertEqual(reports.text(5), "7 B")

        self.window.tree.setCurrentItem(reports)
        self.window.open_selected_folder()
        self.assertEqual(self.window.tree.topLevelItem(0).text(3), "summary.txt")

    def test_drop_signal_moves_file_only_to_explicit_folder_target(self) -> None:
        self.window.archive.create_folder("Target")
        self.window.archive.create_file(
            "file-2",
            "document.pdf",
            10,
            "",
            "1" * 64,
            1,
        )

        self.window._move_dropped_item("file-2", "folder::Target")

        record = self.window.archive.get_file("file-2")
        self.assertIsNotNone(record)
        self.assertEqual(record["folder"], "Target")

    def test_language_switch_rebuilds_ui_and_preserves_search(self) -> None:
        self.window.search_edit.setText("annual report")
        old_timer = self.window.search_timer

        self.assertEqual(
            self.window.windowTitle(),
            "Lollipop - Discord file manager",
        )

        self.window.change_language("Español")
        self.application.processEvents()

        self.assertEqual(self.window.language, "es")
        self.assertEqual(
            self.window.windowTitle(),
            "Lollipop - Discord file manager",
        )
        self.assertEqual(self.window.tabs.tabText(0), "Archivo")
        self.assertEqual(self.window.search_edit.text(), "annual report")
        self.assertIsNot(self.window.search_timer, old_timer)

    def test_ctrl_f_focuses_search_and_selects_text(self) -> None:
        self.window.search_edit.setText("report")

        self.window._focus_search()

        self.assertEqual(self.window.search_edit.text(), "report")
        self.assertEqual(
            self.window.search_edit.selectedText(),
            "report",
        )

    def test_topbar_language_menu_contains_extra_languages(self) -> None:
        language_menu = next(
            action.menu()
            for action in self.window.menuBar().actions()
            if action.text() == "Language"
        )
        languages = [action.text() for action in language_menu.actions()]
        self.assertEqual(
            languages,
            ["Italiano", "English", "Español", "Français", "Deutsch", "Português"],
        )
        topbar_labels = [action.text() for action in self.window.menuBar().actions()]
        self.assertNotIn("Impostazioni bot", topbar_labels)

    def test_channel_lookup_reenables_refresh_button(self) -> None:
        button = QPushButton(self.window)
        button.setEnabled(False)
        self.window.channel_lookup_button = button
        self.window.events.put(
            ("channel_name_lookup_done", ("123456789", "projects", None))
        )

        self.window._process_events()

        self.assertTrue(button.isEnabled())

    def test_file_icons_are_custom_and_grouped_by_type(self) -> None:
        video_icon = _file_icon_for_name("clip.mp4")

        self.assertEqual(video_icon.cacheKey(), _file_icon_for_name("clip.mkv").cacheKey())
        self.assertNotEqual(video_icon.cacheKey(), _file_icon_for_name("archive.zip").cacheKey())
        self.assertNotEqual(video_icon.cacheKey(), _file_icon_for_name("setup.exe").cacheKey())
        self.assertNotEqual(
            _folder_icon().cacheKey(),
            _file_icon_for_name("unknown-file").cacheKey(),
        )


if __name__ == "__main__":
    unittest.main()
