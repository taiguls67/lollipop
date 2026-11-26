import unittest
from unittest.mock import Mock

from lollipop.ui import LollipopApp


class ArchiveKeyboardTests(unittest.TestCase):
    def make_app(self, selection: tuple[str, ...]) -> LollipopApp:
        app = LollipopApp.__new__(LollipopApp)
        app.tree = Mock()
        app.tree.selection.return_value = selection
        app.open_selected_folder = Mock()
        return app

    def test_enter_opens_selected_folder_and_stops_default_handling(self) -> None:
        app = self.make_app(("folder::Projects",))

        result = app._handle_archive_return(None)

        app.open_selected_folder.assert_called_once_with()
        self.assertEqual(result, "break")

    def test_enter_does_not_open_selected_file(self) -> None:
        app = self.make_app(("file-1",))

        result = app._handle_archive_return(None)

        app.open_selected_folder.assert_not_called()
        self.assertIsNone(result)


if __name__ == "__main__":
    unittest.main()
