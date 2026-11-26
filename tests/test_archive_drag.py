import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from lollipop.ui import LollipopApp


class ArchiveDragTests(unittest.TestCase):
    def make_app(self, rows: dict[int, str]) -> LollipopApp:
        app = LollipopApp.__new__(LollipopApp)
        app.tree = Mock()
        app.tree.identify_row.side_effect = lambda y: rows.get(y, "")
        app.busy = False
        app.archive = Mock()
        app._refresh_views = Mock()
        app._set_status = Mock()
        app._t = lambda text, **values: text.format(**values) if values else text
        return app

    def test_small_pointer_motion_does_not_move_file(self) -> None:
        app = self.make_app({10: "file-1", 11: "folder::Target"})

        app._begin_archive_drag(SimpleNamespace(x=20, y=10))
        app._track_archive_drag(SimpleNamespace(x=39, y=10))
        app._finish_archive_drag(SimpleNamespace(x=20, y=11))

        app.archive.assign_file_to_folder.assert_not_called()
        app.archive.move_folder.assert_not_called()
        app._refresh_views.assert_not_called()

    def test_dragging_folder_to_its_parent_is_ignored(self) -> None:
        app = self.make_app({10: "folder::Parent/Child", 50: "folder::Parent"})

        app._begin_archive_drag(SimpleNamespace(x=20, y=10))
        app._track_archive_drag(SimpleNamespace(x=40, y=10))
        app._finish_archive_drag(SimpleNamespace(x=20, y=50))

        app.archive.move_folder.assert_not_called()
        app._refresh_views.assert_not_called()

    def test_deliberately_dragged_file_moves_only_to_target_folder(self) -> None:
        app = self.make_app({10: "file-1", 50: "folder::Target"})
        app.archive.get_file.return_value = {
            "id": "file-1",
            "folder": "Source",
        }

        app._begin_archive_drag(SimpleNamespace(x=20, y=10))
        app._track_archive_drag(SimpleNamespace(x=45, y=10))
        app._finish_archive_drag(SimpleNamespace(x=20, y=50))

        app.archive.assign_file_to_folder.assert_called_once_with("file-1", "Target")
        app.archive.move_folder.assert_not_called()
        app._refresh_views.assert_called_once()

    def test_dragging_folder_into_itself_or_descendant_is_ignored(self) -> None:
        app = self.make_app({10: "folder::Source", 50: "folder::Source/Child"})

        app._begin_archive_drag(SimpleNamespace(x=20, y=10))
        app._track_archive_drag(SimpleNamespace(x=35, y=10))
        app._finish_archive_drag(SimpleNamespace(x=20, y=50))

        app.archive.move_folder.assert_not_called()
        app._refresh_views.assert_not_called()


if __name__ == "__main__":
    unittest.main()
