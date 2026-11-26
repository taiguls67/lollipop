import unittest

from lollipop.localization import translate


class LocalizationTests(unittest.TestCase):
    def test_translates_formatted_ui_messages(self) -> None:
        self.assertEqual(
            translate("Download: {name}", "en", name="report.pdf"),
            "Downloading: report.pdf",
        )

    def test_italian_translation_is_available(self) -> None:
        self.assertEqual(translate("Pronto", "it"), "Pronto")

    def test_folder_actions_have_english_labels(self) -> None:
        self.assertEqual(translate("Rinomina cartella…", "en"), "Rename folder…")
        self.assertEqual(translate("Elimina cartella…", "en"), "Delete folder…")

    def test_encryption_controls_have_english_labels(self) -> None:
        self.assertEqual(translate("Cifratura per file", "en"), "Per-file encryption")
        self.assertEqual(translate("File cifrato", "en"), "Encrypted file")

    def test_extra_languages_are_available_with_core_translations(self) -> None:
        self.assertEqual(translate("Nuova cartella", "es"), "Nueva carpeta")
        self.assertEqual(translate("Nuova cartella", "fr"), "Nouveau dossier")
        self.assertEqual(translate("Nuova cartella", "de"), "Neuer Ordner")
        self.assertEqual(translate("Nuova cartella", "pt"), "Nova pasta")


if __name__ == "__main__":
    unittest.main()
