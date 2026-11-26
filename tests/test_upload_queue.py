import tempfile
import unittest
from collections import deque
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from lollipop.ui import LollipopApp


class FakeVariable:
    def __init__(self, value: str = "") -> None:
        self.value = value

    def get(self) -> str:
        return self.value

    def set(self, value: str) -> None:
        self.value = value


class UploadQueueTests(unittest.TestCase):
    def test_upload_batches_are_queued_in_order_with_captured_destination(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            first_path = Path(directory) / "first.bin"
            second_path = Path(directory) / "second.bin"
            first_path.write_bytes(b"first")
            second_path.write_bytes(b"second")

            first_client = object()
            second_client = object()
            app = LollipopApp.__new__(LollipopApp)
            app.language = "it"
            app.busy = True
            app.upload_queue = deque()
            app.upload_queue_var = FakeVariable()
            app.status_var = FakeVariable()
            app.tag_var = FakeVariable("first-tag")
            app.current_folder = "Projects"
            app._client = Mock(side_effect=[first_client, second_client])

            self.assertTrue(app._start_upload([first_path]))
            app.tag_var.set("second-tag")
            app.current_folder = "Projects/Reports"
            self.assertTrue(app._start_upload([second_path]))

            self.assertEqual(len(app.upload_queue), 2)
            self.assertEqual(app.upload_queue_var.get(), "Upload in coda: 2")

            app.cancel_button = Mock()
            app._reset_progress = Mock()
            with patch("lollipop.ui.threading.Thread") as thread_factory:
                app.busy = False
                app._start_next_upload()
                app.busy = False
                app._start_next_upload()

            first_args = thread_factory.call_args_list[0].kwargs["args"]
            second_args = thread_factory.call_args_list[1].kwargs["args"]
            self.assertIs(first_args[0], first_client)
            self.assertEqual(first_args[1], [first_path])
            self.assertEqual(first_args[2], "first-tag")
            self.assertEqual(first_args[5], "Projects")
            self.assertIs(second_args[0], second_client)
            self.assertEqual(second_args[1], [second_path])
            self.assertEqual(second_args[2], "second-tag")
            self.assertEqual(second_args[5], "Projects/Reports")
            self.assertEqual(app.upload_queue_var.get(), "Upload in coda: 0")

    def test_right_clicking_empty_archive_shows_create_folder_menu(self) -> None:
        app = LollipopApp.__new__(LollipopApp)
        app.tree = Mock()
        app.tree.identify_row.return_value = ""
        app.tree.selection.return_value = ("file-1",)
        app.empty_context_menu = object()
        app._popup_context_menu = Mock()
        event = SimpleNamespace(y=10)

        app._show_archive_context_menu(event)

        app.tree.selection_remove.assert_called_once_with("file-1")
        app._popup_context_menu.assert_called_once_with(event, app.empty_context_menu)


if __name__ == "__main__":
    unittest.main()
