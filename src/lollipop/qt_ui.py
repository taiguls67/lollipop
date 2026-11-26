import os
import queue
import threading
from collections import deque
from pathlib import Path
from typing import Any

from PySide6.QtCore import QTimer, Qt, Signal
from PySide6.QtGui import (
    QAction,
    QBrush,
    QColor,
    QFont,
    QFontDatabase,
    QIcon,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QKeySequence,
)
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMenu,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QStatusBar,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
    QFileDialog,
)

from lollipop.discord_client import DiscordClient
from lollipop.localization import LANGUAGE_NAMES, SUPPORTED_LANGUAGES, language_name, translate
from lollipop.settings import SettingsStore
from lollipop.storage import Archive
from lollipop.ui import LollipopApp, UploadJob


PROGRAM_TITLE = "Lollipop - Discord file manager"
_FOLDER_PREFIX = "folder::"
_USER_ROLE = int(Qt.ItemDataRole.UserRole)
_PALETTE = {
    "canvas": "#F6F4F6",
    "surface": "#FFFFFF",
    "surface_alt": "#FBF9FA",
    "ink": "#29232A",
    "muted": "#786E77",
    "line": "#E8E2E7",
    "accent": "#B84478",
    "accent_hover": "#A63B6D",
    "accent_soft": "#F8EAF1",
    "danger": "#B64242",
    "success": "#35765A",
}
_FILE_ICON_COLORS = {
    "video": ("#7158C8", "#F0EDFC"),
    "application": ("#367A5A", "#EAF4EE"),
    "archive": ("#BD7835", "#FBF1E5"),
    "image": ("#238A8B", "#E6F4F2"),
    "audio": ("#BA4779", "#F9EAF1"),
    "code": ("#4774A7", "#EAF0F8"),
    "document": ("#4F75B5", "#EAF0F9"),
    "generic": ("#817780", "#F2EFF1"),
}
_FILE_ICON_EXTENSIONS = {
    "video": {".3gp", ".avi", ".m4v", ".mkv", ".mov", ".mp4", ".mpeg", ".mpg", ".webm", ".wmv"},
    "application": {".apk", ".app", ".bat", ".cmd", ".deb", ".dmg", ".exe", ".msi", ".ps1", ".rpm"},
    "archive": {".7z", ".bz2", ".gz", ".rar", ".tar", ".tgz", ".xz", ".zip", ".zst"},
    "image": {".avif", ".bmp", ".gif", ".heic", ".jpeg", ".jpg", ".png", ".svg", ".tif", ".tiff", ".webp"},
    "audio": {".aac", ".flac", ".m4a", ".mp3", ".oga", ".ogg", ".opus", ".wav", ".wma"},
    "code": {
        ".c", ".cc", ".cpp", ".cs", ".css", ".go", ".h", ".hpp", ".html",
        ".java", ".js", ".json", ".jsx", ".kt", ".lua", ".php", ".py", ".rb",
        ".rs", ".scss", ".sh", ".sql", ".ts", ".tsx", ".xml", ".yaml", ".yml",
    },
    "document": {
        ".csv", ".doc", ".docx", ".md", ".odt", ".pdf", ".ppt", ".pptx",
        ".rtf", ".txt", ".xls", ".xlsx",
    },
}
_FILE_ICON_CACHE: dict[str, QIcon] = {}
_FOLDER_ICON: QIcon | None = None


def _file_icon_for_name(name: str) -> QIcon:
    extension = Path(name).suffix.casefold()
    category = next(
        (
            icon_category
            for icon_category, extensions in _FILE_ICON_EXTENSIONS.items()
            if extension in extensions
        ),
        "generic",
    )
    if category in _FILE_ICON_CACHE:
        return _FILE_ICON_CACHE[category]

    color, tint = _FILE_ICON_COLORS[category]
    pixmap = QPixmap(24, 24)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(QPen(QColor(color), 1.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    page = QPainterPath()
    page.moveTo(5, 2.5)
    page.lineTo(14, 2.5)
    page.lineTo(19, 7.5)
    page.lineTo(19, 21.5)
    page.quadTo(19, 22.5, 18, 22.5)
    page.lineTo(6, 22.5)
    page.quadTo(5, 22.5, 5, 21.5)
    page.closeSubpath()
    painter.setBrush(QColor(tint))
    painter.drawPath(page)
    fold = QPainterPath()
    fold.moveTo(14, 2.5)
    fold.lineTo(14, 7.5)
    fold.lineTo(19, 7.5)
    painter.setBrush(QColor("#FFFFFF"))
    painter.drawPath(fold)

    glyph = QPainterPath()
    if category == "video":
        painter.drawRoundedRect(8, 12, 9, 7, 1, 1)
        glyph.moveTo(11, 13.5)
        glyph.lineTo(15, 15.5)
        glyph.lineTo(11, 17.5)
        glyph.closeSubpath()
        painter.setBrush(QColor(color))
        painter.drawPath(glyph)
    elif category == "application":
        painter.drawRoundedRect(8, 12.5, 9, 6.5, 1, 1)
        painter.drawLine(8, 14.5, 17, 14.5)
        painter.drawPoint(10, 13.5)
        painter.drawPoint(12, 13.5)
        painter.drawLine(10, 16.5, 15, 16.5)
    elif category == "archive":
        painter.drawRect(8, 12.5, 9, 7)
        painter.drawLine(8, 15, 17, 15)
        painter.drawLine(12.5, 12.5, 12.5, 15)
        painter.drawLine(11, 17, 14, 17)
    elif category == "image":
        painter.drawRect(8, 12.5, 9, 7)
        painter.drawEllipse(14, 13.5, 1.5, 1.5)
        glyph.moveTo(9, 18.5)
        glyph.lineTo(11.5, 15.5)
        glyph.lineTo(13, 17)
        glyph.lineTo(14.5, 15.5)
        glyph.lineTo(17, 18.5)
        painter.drawPath(glyph)
    elif category == "audio":
        painter.drawLine(14, 12.5, 14, 18)
        painter.drawLine(14, 12.5, 17, 13.5)
        painter.drawEllipse(10, 17, 4, 2.5)
        painter.drawEllipse(13, 17, 4, 2.5)
    elif category == "code":
        glyph.moveTo(12, 13)
        glyph.lineTo(10, 15.5)
        glyph.lineTo(12, 18)
        glyph.moveTo(14, 13)
        glyph.lineTo(16, 15.5)
        glyph.lineTo(14, 18)
        painter.drawPath(glyph)
    else:
        painter.drawLine(8.5, 13.5, 15.5, 13.5)
        painter.drawLine(8.5, 16, 15.5, 16)
        painter.drawLine(8.5, 18.5, 13.5, 18.5)
    painter.end()
    icon = QIcon(pixmap)
    _FILE_ICON_CACHE[category] = icon
    return icon


def _folder_icon() -> QIcon:
    global _FOLDER_ICON
    if _FOLDER_ICON is not None:
        return _FOLDER_ICON
    pixmap = QPixmap(24, 24)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(QPen(QColor(_PALETTE["accent"]), 1.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    body = QPainterPath()
    body.moveTo(2.5, 6.5)
    body.lineTo(9, 6.5)
    body.lineTo(11, 9)
    body.lineTo(21.5, 9)
    body.lineTo(20.5, 19.5)
    body.quadTo(20.4, 20.5, 19.4, 20.5)
    body.lineTo(3.5, 20.5)
    body.quadTo(2.5, 20.5, 2.5, 19.5)
    body.closeSubpath()
    painter.setBrush(QColor(_PALETTE["accent_soft"]))
    painter.drawPath(body)
    painter.setBrush(QColor("#FFFFFF"))
    painter.drawRoundedRect(3.5, 10.5, 16.5, 2, 0.8, 0.8)
    painter.end()
    _FOLDER_ICON = QIcon(pixmap)
    return _FOLDER_ICON


class ArchiveTreeWidget(QTreeWidget):
    folderReturnPressed = Signal()
    itemDroppedOnFolder = Signal(str, str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setColumnCount(9)
        self.setHeaderLabels(
            [
                "Canale",
                "Tipo",
                "ID",
                "Nome file",
                "Percorso",
                "Dimensione",
                "Estensione",
                "Tag",
                "Messaggio",
            ]
        )
        self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.setRootIsDecorated(False)
        self.setAlternatingRowColors(True)
        self.setSortingEnabled(False)
        self.setDragEnabled(True)
        self.setAcceptDrops(True)
        self.setDropIndicatorShown(True)
        self.setDragDropMode(QAbstractItemView.DragDropMode.DragDrop)
        self.setDefaultDropAction(Qt.DropAction.MoveAction)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.header().setStretchLastSection(False)
        self.header().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self.header().setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)
        self.header().setSectionResizeMode(7, QHeaderView.ResizeMode.Stretch)
        self.setColumnWidth(0, 130)
        self.setColumnWidth(1, 100)
        self.setColumnWidth(2, 60)
        self.setColumnWidth(5, 110)
        self.setColumnWidth(6, 90)
        self.setColumnWidth(8, 160)

    def keyPressEvent(self, event: Any) -> None:
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            item = self.currentItem()
            item_id = item.data(0, _USER_ROLE) if item else None
            if isinstance(item_id, str) and item_id.startswith(_FOLDER_PREFIX):
                self.folderReturnPressed.emit()
                event.accept()
                return
        super().keyPressEvent(event)

    def dragMoveEvent(self, event: Any) -> None:
        target = self.itemAt(event.position().toPoint())
        target_id = target.data(0, _USER_ROLE) if target else None
        source = self.currentItem()
        source_id = source.data(0, _USER_ROLE) if source else None
        if (
            isinstance(target_id, str)
            and target_id.startswith(_FOLDER_PREFIX)
            and isinstance(source_id, str)
            and source_id != target_id
        ):
            event.acceptProposedAction()
            return
        event.ignore()

    def dropEvent(self, event: Any) -> None:
        target = self.itemAt(event.position().toPoint())
        source = self.currentItem()
        target_id = target.data(0, _USER_ROLE) if target else None
        source_id = source.data(0, _USER_ROLE) if source else None
        if (
            isinstance(source_id, str)
            and isinstance(target_id, str)
            and target_id.startswith(_FOLDER_PREFIX)
            and source_id != target_id
        ):
            self.itemDroppedOnFolder.emit(source_id, target_id)
            event.acceptProposedAction()
            return
        event.ignore()


class QtLollipopApp(LollipopApp, QMainWindow):
    """Qt desktop window; worker operations are shared with the existing controller."""

    def __init__(self) -> None:
        QMainWindow.__init__(self)
        self.settings_store = SettingsStore()
        try:
            self.language = self.settings_store.load_language()
        except RuntimeError as error:
            self.language = "en"
            self._show_error("Impostazioni lingua", self._translate_detail(str(error)))

        self.archive = Archive()
        self.events: queue.Queue[tuple[str, Any]] = queue.Queue()
        self.busy = False
        self.cancel_event: threading.Event | None = None
        self.selected_paths: list[Path] = []
        self.upload_queue: deque[UploadJob] = deque()
        self.session_encryption_passwords: dict[str, bytes] = {}
        self.current_folder = ""
        self.channel_name: str | None = None
        self.settings_dialog: QDialog | None = None
        self.channel_status_label: QLabel | None = None
        self.channel_lookup_button: QPushButton | None = None

        try:
            saved_settings = self.settings_store.load() or {}
        except RuntimeError as error:
            saved_settings = {}
            self._show_error("Impostazioni Discord", self._translate_detail(str(error)))

        self.token = os.environ.get(
            "LOLLIPOP_DISCORD_TOKEN",
            saved_settings.get("token", ""),
        )
        self.channel_id = os.environ.get(
            "LOLLIPOP_CHANNEL_ID",
            saved_settings.get("channel_id", ""),
        )
        self.channel_name = (
            self.archive.get_channel_name(self.channel_id)
            if self.channel_id
            else None
        )

        self.setWindowTitle(PROGRAM_TITLE)
        self.setMinimumSize(980, 700)
        self.resize(1280, 850)
        self.setWindowIcon(self._brand_icon())
        QApplication.setFont(QFont("Segoe UI", 9))
        QApplication.setStartDragDistance(18)
        self.setStyleSheet(self._style_sheet())
        self._build_window()

        self.event_timer = QTimer(self)
        self.event_timer.timeout.connect(self._process_events)
        self.event_timer.start(100)

    def _t(self, text: str, **values: Any) -> str:
        return translate(text, self.language, **values)

    def _translate_detail(self, text: str) -> str:
        if ": " not in text:
            return self._t(text)
        name, detail = text.split(": ", 1)
        return f"{name}: {self._t(detail)}"

    @staticmethod
    def _brand_icon() -> QIcon:
        pixmap = QPixmap(48, 48)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(QColor("#754052"), 3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawLine(28, 29, 39, 41)
        painter.setPen(QPen(QColor("#FFFFFF"), 2))
        painter.setBrush(QColor("#E66A9B"))
        painter.drawEllipse(6, 5, 29, 29)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(QColor("#FFF5F9"), 2))
        painter.drawArc(13, 12, 14, 14, 20 * 16, 280 * 16)
        painter.end()
        return QIcon(pixmap)

    @staticmethod
    def _style_sheet() -> str:
        p = _PALETTE
        return f"""
            QMainWindow, QWidget#centralWidget {{ background: {p['canvas']}; color: {p['ink']}; }}
            QWidget {{ font-family: "Segoe UI"; font-size: 9pt; color: {p['ink']}; }}
            QFrame#card {{ background: {p['surface']}; border: 1px solid {p['line']}; border-radius: 12px; }}
            QLabel#pageTitle {{ font-size: 17pt; font-weight: 650; color: {p['ink']}; }}
            QLabel#eyebrow {{ color: {p['muted']}; font-size: 9pt; }}
            QLabel#brand {{ color: {p['accent']}; font-size: 20pt; font-weight: 800; letter-spacing: 2px; }}
            QLabel#muted {{ color: {p['muted']}; }}
            QPushButton {{
                background: {p['surface']}; border: 1px solid {p['line']};
                border-radius: 7px; padding: 8px 13px; min-height: 18px;
            }}
            QPushButton:hover {{ background: {p['accent_soft']}; border-color: #E4B7CA; }}
            QPushButton:pressed {{ background: #F1D8E3; }}
            QPushButton:disabled {{ color: #A9A1A7; background: #F4F1F3; }}
            QPushButton#primaryButton {{
                background: {p['accent']}; color: white; border: 1px solid {p['accent']};
                font-weight: 650;
            }}
            QPushButton#primaryButton:hover {{ background: {p['accent_hover']}; }}
            QPushButton#dangerButton {{ color: {p['danger']}; }}
            QLineEdit, QComboBox {{
                background: white; border: 1px solid {p['line']}; border-radius: 7px;
                padding: 7px 9px; selection-background-color: {p['accent']};
            }}
            QLineEdit:focus, QComboBox:focus {{ border: 1px solid {p['accent']}; }}
            QDialog {{ background: {p['canvas']}; color: {p['ink']}; }}
            QDialog QLabel {{ background: transparent; color: {p['ink']}; }}
            QScrollArea {{ background: white; border: 1px solid {p['line']}; border-radius: 8px; }}
            QScrollArea QWidget {{ background: white; color: {p['ink']}; }}
            QCheckBox {{ background: white; color: {p['ink']}; spacing: 9px; padding: 5px; }}
            QCheckBox::indicator {{
                width: 17px; height: 17px; border: 1px solid #CFC5CC;
                border-radius: 4px; background: white;
            }}
            QCheckBox::indicator:checked {{
                background: {p['accent']}; border-color: {p['accent']};
            }}
            QTreeWidget, QTableWidget {{
                background: white; alternate-background-color: {p['surface_alt']};
                border: 1px solid {p['line']}; border-radius: 8px; outline: 0;
                selection-background-color: {p['accent_soft']};
                selection-color: {p['ink']}; gridline-color: {p['line']};
            }}
            QTreeWidget::item, QTableWidget::item {{ height: 31px; padding: 2px 6px; }}
            QHeaderView::section {{
                background: #F8F5F7; color: {p['muted']}; border: none;
                border-bottom: 1px solid {p['line']}; padding: 9px 8px;
                font-weight: 650;
            }}
            QTabWidget::pane {{ background: {p['surface']}; border: 1px solid {p['line']}; border-radius: 9px; }}
            QTabBar::tab {{
                background: transparent; color: {p['muted']}; padding: 10px 18px;
                margin-right: 4px; border-bottom: 2px solid transparent;
            }}
            QTabBar::tab:selected {{ color: {p['accent']}; border-bottom-color: {p['accent']}; font-weight: 650; }}
            QProgressBar {{
                background: #F0EAF0; border: none; border-radius: 5px;
                height: 9px; text-align: center;
            }}
            QProgressBar::chunk {{ background: {p['accent']}; border-radius: 5px; }}
            QStatusBar {{ background: {p['surface']}; color: {p['muted']}; border-top: 1px solid {p['line']}; }}
            QMenu {{ background: white; border: 1px solid {p['line']}; padding: 5px; }}
            QMenu::item {{ padding: 7px 24px; border-radius: 4px; }}
            QMenu::item:selected {{ background: {p['accent_soft']}; color: {p['ink']}; }}
            QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
            QScrollBar::handle:vertical {{ background: #D7CDD4; border-radius: 4px; min-height: 24px; }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
        """

    def _build_window(self) -> None:
        search_text = getattr(self, "search_edit", None)
        search_value = search_text.text() if search_text else ""
        tag_edit = getattr(self, "tag_edit", None)
        tag_value = tag_edit.text() if tag_edit else ""
        active_tab = getattr(self, "tabs", None)
        active_index = active_tab.currentIndex() if active_tab else 0

        self._build_menu()
        central = QWidget(self)
        central.setObjectName("centralWidget")
        outer = QVBoxLayout(central)
        outer.setContentsMargins(22, 16, 22, 10)
        outer.setSpacing(12)
        outer.addWidget(self._build_header())
        outer.addWidget(self._build_upload_card())
        outer.addWidget(self._build_tabs(), 1)
        outer.addWidget(self._build_progress_card())
        self.setCentralWidget(central)
        self.setStatusBar(QStatusBar(self))
        self.statusBar().setSizeGripEnabled(False)
        self._set_status(self._t("Pronto"))

        if hasattr(self, "search_edit"):
            self.search_edit.setText(search_value)
            self.tag_edit.setText(tag_value)
            self.tabs.setCurrentIndex(min(active_index, self.tabs.count() - 1))
        self._update_selection_label()
        self._update_upload_queue_label()
        self._update_folder_path_label()
        self._refresh_views()

    def _build_header(self) -> QWidget:
        header = QFrame()
        header.setObjectName("card")
        layout = QHBoxLayout(header)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(12)
        logo = QLabel()
        logo.setPixmap(self._brand_icon().pixmap(38, 38))
        layout.addWidget(logo)
        title_box = QVBoxLayout()
        title_box.setSpacing(1)
        brand = QLabel("LOLLIPOP")
        brand.setObjectName("brand")
        brand_font = QFont(
            next(
                (
                    family
                    for family in (
                        "Arial Rounded MT Bold",
                        "Segoe Print",
                        "Comic Sans MS",
                        "Segoe UI",
                    )
                    if family in set(QFontDatabase.families())
                ),
                "Segoe UI",
            ),
            20,
            QFont.Weight.ExtraBold,
        )
        brand.setFont(brand_font)
        title_box.addWidget(brand)
        subtitle = QLabel(self._t("Gestione archivio Discord"))
        subtitle.setObjectName("eyebrow")
        title_box.addWidget(subtitle)
        layout.addLayout(title_box)
        layout.addStretch(1)

        self.channel_label = QLabel(
            self._t(
                "Canale Discord: {name}",
                name=self.channel_name or self._t("Non sincronizzato"),
            )
        )
        self.channel_label.setObjectName("muted")
        layout.addWidget(self.channel_label)
        settings_button = QPushButton(self._t("Impostazioni bot"))
        settings_button.clicked.connect(self.show_token_settings)
        layout.addWidget(settings_button)
        return header

    def _build_upload_card(self) -> QWidget:
        card = QFrame()
        card.setObjectName("card")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(9)
        title = QLabel(self._t("Carica file o cartella"))
        title.setStyleSheet("font-weight: 650;")
        layout.addWidget(title)

        row = QHBoxLayout()
        row.setSpacing(8)
        self.choose_files_button = QPushButton(self._t("Scegli file"))
        self.choose_files_button.clicked.connect(self.choose_files)
        row.addWidget(self.choose_files_button)
        self.choose_folder_button = QPushButton(self._t("SCEGLI CARTELLA"))
        self.choose_folder_button.clicked.connect(self.choose_folder)
        row.addWidget(self.choose_folder_button)
        self.selection_label = QLabel(self._t("Nessun file selezionato"))
        self.selection_label.setObjectName("muted")
        self.selection_label.setMinimumWidth(140)
        self.selection_label.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Preferred,
        )
        row.addWidget(self.selection_label, 1)
        tag_label = QLabel(self._t("Tag:"))
        row.addWidget(tag_label)
        self.tag_edit = QLineEdit()
        self.tag_edit.setMaximumWidth(180)
        self.tag_edit.setPlaceholderText(self._t("Tag"))
        row.addWidget(self.tag_edit)
        self.upload_button = QPushButton(self._t("Carica"))
        self.upload_button.setObjectName("primaryButton")
        self.upload_button.clicked.connect(self.start_selected_upload)
        row.addWidget(self.upload_button)
        self.cancel_button = QPushButton(self._t("Interrompi upload"))
        self.cancel_button.setEnabled(False)
        self.cancel_button.clicked.connect(self.cancel_upload)
        row.addWidget(self.cancel_button)
        layout.addLayout(row)
        self.queue_label = QLabel()
        self.queue_label.setObjectName("muted")
        layout.addWidget(self.queue_label)
        return card

    def _build_tabs(self) -> QTabWidget:
        old_search_timer = getattr(self, "search_timer", None)
        if old_search_timer is not None:
            old_search_timer.stop()
            old_search_timer.deleteLater()
        self.tabs = QTabWidget()
        self.archive_page = QWidget()
        archive_layout = QVBoxLayout(self.archive_page)
        archive_layout.setContentsMargins(12, 12, 12, 12)
        archive_layout.setSpacing(10)

        controls = QHBoxLayout()
        self.up_button = QPushButton(self._t("Su"))
        self.up_button.clicked.connect(self.navigate_up)
        controls.addWidget(self.up_button)
        self.folder_path_label = QLabel()
        self.folder_path_label.setObjectName("muted")
        controls.addWidget(self.folder_path_label, 1)
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText(self._t("Cerca:"))
        self.search_edit.setClearButtonEnabled(True)
        self.search_edit.setFixedWidth(230)
        controls.addWidget(self.search_edit)
        self.letter_box = QComboBox()
        self.letter_box.addItems(
            [self._t("Tutte"), *list("ABCDEFGHIJKLMNOPQRSTUVWXYZ")]
        )
        self.letter_box.setFixedWidth(100)
        controls.addWidget(self.letter_box)
        show_all_button = QPushButton(self._t("Mostra tutti"))
        show_all_button.clicked.connect(self.show_all)
        controls.addWidget(show_all_button)
        new_folder_button = QPushButton(self._t("Nuova cartella"))
        new_folder_button.clicked.connect(self.create_folder)
        controls.addWidget(new_folder_button)
        archive_layout.addLayout(controls)

        self.tree = ArchiveTreeWidget()
        labels = [
            self._t("Canale"),
            self._t("Tipo"),
            self._t("ID"),
            self._t("Nome file"),
            self._t("Percorso"),
            self._t("Dimensione"),
            self._t("Estensione"),
            self._t("Tag"),
            self._t("Messaggio"),
        ]
        for column, title in enumerate(labels):
            self.tree.headerItem().setText(column, title)
        self.tree.setToolTip(self._t("Trascina file o sottocartelle su una cartella per spostarli."))
        self.tree.itemDoubleClicked.connect(self._open_archive_item)
        self.tree.folderReturnPressed.connect(self.open_selected_folder)
        self.tree.itemDroppedOnFolder.connect(self._move_dropped_item)
        self.tree.customContextMenuRequested.connect(self._show_archive_context_menu)
        archive_layout.addWidget(self.tree, 1)

        action_row = QHBoxLayout()
        action_specs = (
            ("Aggiorna archivio", self.sync_archive),
            ("Scarica selezionato", self.download_selected),
            ("Riprendi", self.resume_selected),
            ("Rimuovi indice", self.remove_selected_index),
            ("Elimina da Discord", self.delete_selected_from_discord),
        )
        for label, callback in action_specs:
            button = QPushButton(self._t(label))
            button.clicked.connect(callback)
            if label == "Aggiorna archivio":
                button.setObjectName("primaryButton")
            action_row.addWidget(button)
        action_row.addStretch(1)
        archive_layout.addLayout(action_row)
        self.tabs.addTab(self.archive_page, self._t("Archivio"))

        self.history_page = QWidget()
        history_layout = QVBoxLayout(self.history_page)
        history_layout.setContentsMargins(12, 12, 12, 12)
        history_layout.setSpacing(10)
        self.history_table = QTableWidget(0, 6)
        self.history_table.setHorizontalHeaderLabels(
            [
                self._t("File"),
                self._t("Trasferito"),
                self._t("Stato"),
                self._t("Avviato"),
                self._t("Velocità"),
                self._t("Dettagli / errore"),
            ]
        )
        self.history_table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )
        self.history_table.setSelectionMode(
            QAbstractItemView.SelectionMode.SingleSelection
        )
        self.history_table.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )
        self.history_table.verticalHeader().setVisible(False)
        self.history_table.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.ResizeMode.Stretch
        )
        self.history_table.horizontalHeader().setSectionResizeMode(
            5, QHeaderView.ResizeMode.Stretch
        )
        self.history_table.setColumnWidth(1, 160)
        self.history_table.setColumnWidth(2, 110)
        self.history_table.setColumnWidth(3, 160)
        self.history_table.setColumnWidth(4, 110)
        history_layout.addWidget(self.history_table, 1)
        history_actions = QHBoxLayout()
        history_actions.addStretch(1)
        remove_history = QPushButton(self._t("Elimina cronologia"))
        remove_history.clicked.connect(self.remove_selected_history)
        history_actions.addWidget(remove_history)
        clear_history = QPushButton(self._t("Svuota cronologia"))
        clear_history.clicked.connect(self.clear_history)
        history_actions.addWidget(clear_history)
        history_layout.addLayout(history_actions)
        self.tabs.addTab(self.history_page, self._t("Cronologia upload"))

        self.search_timer = QTimer(self)
        self.search_timer.setSingleShot(True)
        self.search_timer.setInterval(250)
        self.search_timer.timeout.connect(self.refresh_archive)
        self.search_edit.textChanged.connect(lambda _text: self.search_timer.start())
        self.letter_box.currentTextChanged.connect(self.refresh_archive)
        return self.tabs

    def _build_progress_card(self) -> QWidget:
        card = QFrame()
        card.setObjectName("card")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(16, 10, 16, 10)
        layout.setSpacing(6)
        self.current_file_label = QLabel(self._t("File corrente: —"))
        self.current_file_label.setObjectName("muted")
        layout.addWidget(self.current_file_label)
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setTextVisible(False)
        layout.addWidget(self.progress_bar)
        info = QHBoxLayout()
        self.batch_label = QLabel(self._t("Batch: —"))
        self.batch_label.setObjectName("muted")
        self.speed_label = QLabel(self._t("Velocità: —"))
        self.speed_label.setObjectName("muted")
        self.eta_label = QLabel(self._t("ETA: —"))
        self.eta_label.setObjectName("muted")
        info.addWidget(self.batch_label, 1)
        info.addWidget(self.speed_label)
        info.addSpacing(14)
        info.addWidget(self.eta_label)
        layout.addLayout(info)
        return card

    def _build_menu(self) -> None:
        menu_bar = self.menuBar()
        menu_bar.clear()

        file_menu = menu_bar.addMenu(self._t("File"))
        file_menu.addAction(self._t("Scegli file…"), self.choose_files)
        file_menu.addAction(self._t("Scegli cartella…"), self.choose_folder)
        file_menu.addAction(
            self._t("Cerca"),
            self._focus_search,
            QKeySequence.StandardKey.Find,
        )
        file_menu.addSeparator()
        file_menu.addAction(self._t("Esci"), self.close)

        archive_menu = menu_bar.addMenu(self._t("Archivio"))
        archive_menu.addAction(self._t("Sincronizza archivio"), self.sync_archive)
        archive_menu.addAction(self._t("Nuova cartella"), self.create_folder)
        archive_menu.addAction(self._t("Scarica selezionato"), self.download_selected)
        archive_menu.addAction(self._t("Riprendi upload"), self.resume_selected)
        archive_menu.addSeparator()
        archive_menu.addAction(self._t("Rimuovi indice"), self.remove_selected_index)
        archive_menu.addAction(self._t("Svuota indice"), self.clear_index)
        archive_menu.addAction(
            self._t("Elimina file da Discord…"),
            self.delete_selected_from_discord,
        )

        language_menu = menu_bar.addMenu(self._t("Lingua"))
        for code in SUPPORTED_LANGUAGES:
            action = QAction(LANGUAGE_NAMES[code], self)
            action.setCheckable(True)
            action.setChecked(code == self.language)
            action.triggered.connect(
                lambda _checked=False, selected=code: self.change_language(selected)
            )
            language_menu.addAction(action)

        help_menu = menu_bar.addMenu(self._t("?"))
        help_menu.addAction(self._t("Informazioni su Lollipop"), self.show_about)

    def _show_error(self, title: str, message: str) -> None:
        QMessageBox.critical(self, self._t(title), message)

    def _show_info(self, title: str, message: str) -> None:
        QMessageBox.information(self, self._t(title), message)

    def _show_warning(self, title: str, message: str) -> None:
        QMessageBox.warning(self, self._t(title), message)

    def _focus_search(self) -> None:
        search_edit = getattr(self, "search_edit", None)
        if search_edit is not None:
            self.tabs.setCurrentIndex(0)
            search_edit.setFocus()
            search_edit.selectAll()

    def _client(self) -> DiscordClient:
        return DiscordClient(self.token, self.channel_id)

    def change_language(self, selected: str) -> None:
        language = next(
            (code for code, name in LANGUAGE_NAMES.items() if name == selected),
            selected if selected in SUPPORTED_LANGUAGES else self.language,
        )
        if language == self.language:
            return
        if self.busy:
            return
        try:
            self.settings_store.save_language(language)
        except (OSError, ValueError) as error:
            self._show_error("Impostazioni lingua", self._translate_detail(str(error)))
            return
        self.language = language
        self.setWindowTitle(PROGRAM_TITLE)
        self._build_window()

    def show_about(self) -> None:
        self._show_info(
            "Informazioni su Lollipop",
            self._t(
                "Gestione archivio file Discord\nUpload a parti, sincronizzazione e verifica SHA-256."
            ),
        )

    def show_token_settings(self) -> None:
        dialog = QDialog(self)
        dialog.setWindowTitle(self._t("Impostazioni bot Discord"))
        dialog.setMinimumWidth(560)
        self.settings_dialog = dialog
        layout = QVBoxLayout(dialog)
        form = QFormLayout()
        token_edit = QLineEdit(self.token)
        token_edit.setEchoMode(QLineEdit.EchoMode.Password)
        channel_edit = QLineEdit(self.channel_id)
        form.addRow(self._t("Token del bot"), token_edit)
        form.addRow(self._t("ID del canale"), channel_edit)
        layout.addLayout(form)

        channel_row = QHBoxLayout()
        self.channel_status_label = QLabel(
            self._t(
                "Canale Discord: {name}",
                name=self.archive.get_channel_name(channel_edit.text().strip())
                or self._t("Non sincronizzato"),
            )
        )
        self.channel_status_label.setObjectName("muted")
        channel_row.addWidget(self.channel_status_label, 1)
        lookup_button = QPushButton(self._t("Aggiorna nome canale"))
        self.channel_lookup_button = lookup_button
        channel_row.addWidget(lookup_button)
        layout.addLayout(channel_row)

        total_size = QLabel(
            self._t(
                "Totale caricato su Discord (indice locale): {size}",
                size=self._format_size(self.archive.get_uploaded_bytes()),
            )
        )
        layout.addWidget(total_size)
        note = QLabel(self._t("La stima si basa sulle parti presenti nell'indice locale."))
        note.setObjectName("muted")
        layout.addWidget(note)
        protected_note = QLabel(
            self._t("Il token sarà cifrato per il tuo account Windows.")
        )
        protected_note.setObjectName("muted")
        layout.addWidget(protected_note)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Cancel
            | QDialogButtonBox.StandardButton.Save
        )
        buttons.button(QDialogButtonBox.StandardButton.Save).setText(
            self._t("Salva impostazioni")
        )
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText(
            self._t("Annulla")
        )
        layout.addWidget(buttons)

        def lookup_channel_name() -> None:
            try:
                client = DiscordClient(token_edit.text(), channel_edit.text())
            except ValueError as error:
                self._show_error("Impostazioni non valide", self._t(str(error)))
                return
            lookup_button.setEnabled(False)
            self.channel_status_label.setText(self._t("Recupero nome canale…"))

            def worker() -> None:
                name, error = self._cache_channel_name(client, refresh=True)
                self.events.put(
                    (
                        "channel_name_lookup_done",
                        (client.channel_id, name, error),
                    )
                )

            threading.Thread(target=worker, daemon=True).start()

        def save_settings() -> None:
            try:
                client = DiscordClient(token_edit.text(), channel_edit.text())
                self.settings_store.save(client.token, client.channel_id)
            except (OSError, RuntimeError, ValueError) as error:
                self._show_error("Impostazioni non salvate", self._t(str(error)))
                return
            self.token = client.token
            self.channel_id = client.channel_id
            self.channel_name = self.archive.get_channel_name(client.channel_id)
            self.channel_label.setText(
                self._t(
                    "Canale Discord: {name}",
                    name=self.channel_name or self._t("Non sincronizzato"),
                )
            )
            self._set_status(
                self._t("Impostazioni Discord salvate per questo account Windows.")
            )
            self._refresh_views()
            dialog.accept()

        lookup_button.clicked.connect(lookup_channel_name)
        buttons.rejected.connect(dialog.reject)
        buttons.accepted.connect(save_settings)
        dialog.finished.connect(lambda _result: self._clear_settings_dialog(dialog))
        if token_edit.text().strip() and channel_edit.text().strip():
            if not self.archive.get_channel_name(channel_edit.text().strip()):
                lookup_channel_name()
        dialog.exec()

    def _clear_settings_dialog(self, dialog: QDialog) -> None:
        if self.settings_dialog is dialog:
            self.settings_dialog = None
            self.channel_status_label = None
            self.channel_lookup_button = None

    def choose_files(self) -> None:
        paths, _selected_filter = QFileDialog.getOpenFileNames(
            self,
            self._t("Scegli file da caricare"),
        )
        if paths:
            self.selected_paths = [Path(path) for path in paths]
            self._update_selection_label()

    def choose_folder(self) -> None:
        selected = QFileDialog.getExistingDirectory(
            self,
            self._t("Scegli una cartella"),
        )
        if not selected:
            return
        paths = sorted(path for path in Path(selected).rglob("*") if path.is_file())
        if not paths:
            self._show_info("Lollipop", self._t("La cartella non contiene file."))
            return
        self.selected_paths = paths
        self._update_selection_label()

    def _update_selection_label(self) -> None:
        available: list[Path] = []
        unavailable: list[str] = []
        total_size = 0
        for path in self.selected_paths:
            try:
                total_size += path.stat().st_size
                available.append(path)
            except OSError as error:
                unavailable.append(f"{path.name}: {error}")
        self.selected_paths = available
        if not available:
            self.selection_label.setText(self._t("Nessun file selezionato"))
        else:
            self.selection_label.setText(
                self._t(
                    "{count} file | {size}",
                    count=len(available),
                    size=self._format_size(total_size),
                )
            )
        if unavailable:
            self._show_warning(
                "File non disponibili",
                "\n".join(unavailable[:5]),
            )

    def start_selected_upload(self) -> None:
        if not self.selected_paths:
            self._show_info(
                "Lollipop",
                self._t("Scegli prima i file o una cartella da caricare."),
            )
            return
        encryption_options = self._choose_file_encryption(self.selected_paths)
        if encryption_options is None:
            return
        protected_passwords, persist_passwords = encryption_options
        if self._start_upload(
            self.selected_paths,
            protected_passwords=protected_passwords,
            persist_passwords=persist_passwords,
        ):
            self.selected_paths = []
            self._update_selection_label()

    def _choose_file_encryption(
        self,
        paths: list[Path],
    ) -> tuple[dict[str, bytes], bool] | None:
        dialog = QDialog(self)
        dialog.setWindowTitle(self._t("Cifratura per file"))
        dialog.resize(700, min(560, 220 + 38 * min(len(paths), 8)))
        layout = QVBoxLayout(dialog)
        layout.addWidget(
            QLabel(self._t("Seleziona quali file cifrare prima dell'upload:"))
        )
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        choices_container = QWidget()
        choices_container.setStyleSheet(f"background: {_PALETTE['surface']};")
        choices_layout = QVBoxLayout(choices_container)
        choices_layout.setContentsMargins(8, 8, 8, 8)
        choices: list[tuple[Path, QCheckBox]] = []
        for path in paths:
            checkbox = QCheckBox(f"{path.name}    —    {path.parent}")
            choices_layout.addWidget(checkbox)
            choices.append((path, checkbox))
        choices_layout.addStretch(1)
        scroll.setWidget(choices_container)
        layout.addWidget(scroll, 1)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Cancel
            | QDialogButtonBox.StandardButton.Ok
        )
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText(self._t("Continua"))
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText(
            self._t("Annulla")
        )
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return None

        selected_paths = [path for path, checkbox in choices if checkbox.isChecked()]
        if not selected_paths:
            return {}, False
        password, accepted = QInputDialog.getText(
            self,
            self._t("Password di cifratura"),
            self._t(
                "Inserisci una password di almeno 12 caratteri. "
                "Sarà usata per tutti i file selezionati."
            ),
            QLineEdit.EchoMode.Password,
        )
        if not accepted:
            return None
        if len(password) < 12:
            self._show_error(
                "Password non valida",
                self._t("La password deve contenere almeno 12 caratteri."),
            )
            return None
        confirmation, accepted = QInputDialog.getText(
            self,
            self._t("Conferma password"),
            self._t("Inserisci nuovamente la password di cifratura."),
            QLineEdit.EchoMode.Password,
        )
        if not accepted:
            return None
        if confirmation != password:
            self._show_error(
                "Password non valida",
                self._t("Le password non coincidono."),
            )
            return None
        answer = QMessageBox.question(
            self,
            self._t("Salvare la password?"),
            self._t(
                "Conservare la password protetta con DPAPI per riprendere "
                "gli upload e scaricare i file su questo account Windows?"
            ),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        persist_password = answer == QMessageBox.StandardButton.Yes
        try:
            protected = self.settings_store.protect_secret(password.encode("utf-8"))
        except (OSError, RuntimeError) as error:
            self._show_error("Cifratura non disponibile", self._t(str(error)))
            return None
        return ({str(path): protected for path in selected_paths}, persist_password)

    def _start_upload(
        self,
        paths: list[Path],
        resume_record: dict[str, Any] | None = None,
        protected_passwords: dict[str, bytes] | None = None,
        persist_passwords: bool = True,
    ) -> bool:
        try:
            client = self._client()
            tag = (
                resume_record["tag"]
                if resume_record
                else self.tag_edit.text().strip()
            )
            if len(tag) > 128:
                raise ValueError("Il tag non può superare 128 caratteri.")
            if not paths or not all(path.is_file() for path in paths):
                raise ValueError("Uno o più file selezionati non sono più disponibili.")
            if resume_record and len(paths) != 1:
                raise ValueError(
                    "Per riprendere un upload seleziona un solo file sorgente."
                )
        except (OSError, ValueError) as error:
            self._show_error("Impostazioni non valide", self._t(str(error)))
            return False

        self.upload_queue.append(
            UploadJob(
                client,
                list(paths),
                tag,
                resume_record,
                resume_record.get("folder", "") if resume_record else self.current_folder,
                dict(protected_passwords or {}),
                persist_passwords,
            )
        )
        self._update_upload_queue_label()
        if self.busy:
            self._set_status(
                self._t(
                    "Upload aggiunto alla coda ({count}).",
                    count=len(self.upload_queue),
                )
            )
        else:
            self._start_next_upload()
        return True

    def _update_upload_queue_label(self) -> None:
        self.queue_label.setText(
            self._t("Upload in coda: {count}", count=len(self.upload_queue))
        )

    def _start_next_upload(self) -> None:
        if self.busy or not self.upload_queue:
            return
        job = self.upload_queue.popleft()
        self._update_upload_queue_label()
        self.busy = True
        self.cancel_event = threading.Event()
        self.cancel_button.setEnabled(True)
        self._reset_progress()
        self._set_status(self._t("Preparazione upload…"))
        threading.Thread(
            target=self._upload_worker,
            args=(
                job.client,
                job.paths,
                job.tag,
                job.resume_record,
                self.cancel_event,
                job.folder_path,
                job.protected_passwords,
                job.persist_passwords,
            ),
            daemon=True,
        ).start()

    def cancel_upload(self) -> None:
        if self.cancel_event and self.busy:
            self.cancel_event.set()
            self.cancel_button.setEnabled(False)
            self._set_status(
                self._t("Annullamento in corso; attendo la richiesta Discord corrente…")
            )

    def sync_archive(self) -> None:
        if self.busy:
            return
        try:
            client = self._client()
        except ValueError as error:
            self._show_error("Impostazioni non valide", self._t(str(error)))
            return
        self.busy = True
        self._reset_progress(indeterminate=True)
        self._set_status(self._t("Sincronizzazione del canale Discord…"))
        threading.Thread(target=self._sync_worker, args=(client,), daemon=True).start()

    @staticmethod
    def _is_folder_iid(item_id: str) -> bool:
        return item_id.startswith(_FOLDER_PREFIX)

    @staticmethod
    def _folder_path_from_iid(item_id: str) -> str:
        return item_id[len(_FOLDER_PREFIX):]

    def _selected_id(self) -> str | None:
        item = self.tree.currentItem() if hasattr(self, "tree") else None
        if item is None:
            return None
        item_id = item.data(0, _USER_ROLE)
        return item_id if isinstance(item_id, str) else None

    def _selected_record(self) -> dict[str, Any] | None:
        item_id = self._selected_id()
        if not item_id or self._is_folder_iid(item_id):
            return None
        return self.archive.get_file(item_id)

    def _update_folder_path_label(self) -> None:
        parts = [self._t("Archivio")]
        if self.current_folder:
            parts.extend(self.current_folder.split("/"))
        self.folder_path_label.setText("  /  ".join(parts))
        self.up_button.setEnabled(bool(self.current_folder))

    def navigate_up(self) -> None:
        if not self.current_folder:
            return
        self.current_folder = (
            self.current_folder.rsplit("/", 1)[0]
            if "/" in self.current_folder
            else ""
        )
        self._update_folder_path_label()
        self.refresh_archive()

    def open_selected_folder(self) -> None:
        item_id = self._selected_id()
        if not item_id or not self._is_folder_iid(item_id):
            return
        self.current_folder = self._folder_path_from_iid(item_id)
        self._update_folder_path_label()
        self.refresh_archive()

    def _open_archive_item(self, item: QTreeWidgetItem, _column: int) -> None:
        item_id = item.data(0, _USER_ROLE)
        if not isinstance(item_id, str):
            return
        if self._is_folder_iid(item_id):
            self.current_folder = self._folder_path_from_iid(item_id)
            self._update_folder_path_label()
            self.refresh_archive()
        else:
            self.download_selected()

    def show_all(self) -> None:
        self.search_edit.clear()
        self.letter_box.setCurrentIndex(0)
        self.current_folder = ""
        self._update_folder_path_label()
        self.refresh_archive()

    def _show_archive_context_menu(self, position: Any) -> None:
        item = self.tree.itemAt(position)
        menu = QMenu(self)
        if item is None:
            menu.addAction(self._t("Crea cartella"), self.create_folder)
        else:
            self.tree.setCurrentItem(item)
            item_id = item.data(0, _USER_ROLE)
            if not isinstance(item_id, str):
                return
            if self._is_folder_iid(item_id):
                menu.addAction(self._t("Apri cartella"), self.open_selected_folder)
                menu.addAction(
                    self._t("Nuova sottocartella"),
                    self.create_subfolder_selected,
                )
                menu.addSeparator()
                menu.addAction(
                    self._t("Scarica cartella…"),
                    self.download_selected_folder,
                )
                menu.addAction(
                    self._t("Rinomina cartella…"),
                    self.rename_selected_folder,
                )
                menu.addAction(
                    self._t("Elimina cartella…"),
                    self.delete_selected_folder,
                )
                menu.addAction(
                    self._t("Colore cartella…"),
                    self.color_selected_folder,
                )
            else:
                record = self.archive.get_file(item_id)
                if record is None:
                    return
                menu.addAction(
                    self._t("Scarica selezionato"),
                    self.download_selected,
                ).setEnabled(record["status"] == "complete")
                menu.addAction(
                    self._t("Rinomina nell'archivio…"),
                    self.rename_selected,
                )
                menu.addAction(
                    self._t("Colore file…"),
                    self.color_selected_file,
                )
                if record["status"] != "complete":
                    menu.addAction(
                        self._t("Riprendi upload incompleto"),
                        self.resume_selected,
                    )
                menu.addSeparator()
                menu.addAction(
                    self._t("Rimuovi solo dall'indice"),
                    self.remove_selected_index,
                )
                menu.addAction(
                    self._t("Elimina file da Discord…"),
                    self.delete_selected_from_discord,
                ).setEnabled(bool(record["parts"]))
        menu.exec(self.tree.viewport().mapToGlobal(position))

    def create_folder(self, parent: str | None = None) -> None:
        parent_path = self.current_folder if parent is None else parent
        name, accepted = QInputDialog.getText(
            self,
            self._t("Nuova cartella"),
            self._t("Nome della nuova cartella:"),
        )
        if not accepted:
            return
        try:
            self.archive.create_folder(name, parent_path)
        except (ValueError, RuntimeError) as error:
            self._show_error("Cartella non valida", self._t(str(error)))
            return
        self.refresh_archive()
        self._set_status(self._t("Cartella creata."))

    def create_subfolder_selected(self) -> None:
        item_id = self._selected_id()
        parent = (
            self._folder_path_from_iid(item_id)
            if item_id and self._is_folder_iid(item_id)
            else self.current_folder
        )
        self.create_folder(parent)

    def rename_selected_folder(self) -> None:
        item_id = self._selected_id()
        if not item_id or not self._is_folder_iid(item_id):
            self._show_info("Lollipop", self._t("Seleziona una cartella."))
            return
        folder_path = self._folder_path_from_iid(item_id)
        current_name = folder_path.rsplit("/", 1)[-1]
        new_name, accepted = QInputDialog.getText(
            self,
            self._t("Rinomina cartella"),
            self._t("Nuovo nome cartella:"),
            QLineEdit.EchoMode.Normal,
            current_name,
        )
        if not accepted:
            return
        try:
            new_path = self.archive.rename_folder(folder_path, new_name)
        except (ValueError, RuntimeError) as error:
            self._show_error("Cartella non valida", self._t(str(error)))
            return
        if self.current_folder == folder_path:
            self.current_folder = new_path
        elif self.current_folder.startswith(folder_path + "/"):
            self.current_folder = new_path + self.current_folder[len(folder_path):]
        self._update_folder_path_label()
        self._refresh_views()
        self._set_status(self._t("Cartella rinominata."))

    def delete_selected_folder(self) -> None:
        item_id = self._selected_id()
        if not item_id or not self._is_folder_iid(item_id):
            self._show_info("Lollipop", self._t("Seleziona una cartella."))
            return
        folder_path = self._folder_path_from_iid(item_id)
        folder_name = folder_path.rsplit("/", 1)[-1]
        answer = QMessageBox.question(
            self,
            self._t("Elimina cartella"),
            self._t(
                "Eliminare la cartella '{name}'? I file saranno spostati nella "
                "cartella superiore e le sottocartelle manterranno la loro "
                "struttura. Gli allegati Discord non saranno eliminati.",
                name=folder_name,
            ),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            self.archive.delete_folder_keep_contents(folder_path)
        except (ValueError, RuntimeError) as error:
            self._show_error("Eliminazione cartella non riuscita", self._t(str(error)))
            return
        self.refresh_archive()
        self._set_status(
            self._t("Cartella eliminata; contenuti spostati nella cartella superiore.")
        )

    def rename_selected(self) -> None:
        record = self._selected_record()
        if record is None:
            self._show_info("Lollipop", self._t("Seleziona un file dall'archivio."))
            return
        new_name, accepted = QInputDialog.getText(
            self,
            self._t("Rinomina nell'archivio"),
            self._t("Nuovo nome file:"),
            QLineEdit.EchoMode.Normal,
            record.get("display_name") or record["name"],
        )
        if not accepted:
            return
        new_name = new_name.strip()
        invalid = '<>:"/\\|?*'
        if (
            not new_name
            or new_name in {".", ".."}
            or new_name.endswith((".", " "))
            or any(ord(char) < 32 or char in invalid for char in new_name)
        ):
            self._show_error(
                "Nome non valido",
                self._t(
                    "Inserisci un nome file valido senza percorso o caratteri riservati."
                ),
            )
            return
        self.archive.rename_file(record["id"], new_name)
        self.refresh_archive()
        self._set_status(self._t("Nome aggiornato nell'indice locale."))

    def color_selected_folder(self) -> None:
        item_id = self._selected_id()
        if not item_id or not self._is_folder_iid(item_id):
            self._show_info("Lollipop", self._t("Seleziona una cartella."))
            return
        color = QColorDialog.getColor(QColor("#E8F0FE"), self, self._t("Colore cartella"))
        if not color.isValid():
            return
        try:
            self.archive.set_folder_color(
                self._folder_path_from_iid(item_id),
                color.name(),
            )
        except ValueError as error:
            self._show_error("Colore non valido", self._t(str(error)))
            return
        self.refresh_archive()

    def color_selected_file(self) -> None:
        record = self._selected_record()
        if record is None:
            self._show_info("Lollipop", self._t("Seleziona un file."))
            return
        color = QColorDialog.getColor(QColor("#F8EAF1"), self, self._t("Colore file"))
        if not color.isValid():
            return
        try:
            self.archive.set_file_color(record["id"], color.name())
        except ValueError as error:
            self._show_error("Colore non valido", self._t(str(error)))
            return
        self.refresh_archive()

    def resume_selected(self) -> None:
        if self.busy:
            return
        record = self._selected_record()
        if not record or record["status"] == "complete":
            self._show_info(
                "Lollipop",
                self._t("Seleziona un file incompleto nell'archivio."),
            )
            return
        source_path = Path(record["source_path"]) if record.get("source_path") else None
        options: dict[str, Any] = {"caption": self._t("Seleziona il file originale da riprendere")}
        if source_path and source_path.parent.is_dir():
            options["directory"] = str(source_path.parent)
        selected, _filter = QFileDialog.getOpenFileName(
            self,
            options["caption"],
            options.get("directory", ""),
        )
        if not selected:
            return
        selected_path = Path(selected)
        protected_passwords: dict[str, bytes] = {}
        protected = record.get("protected_password")
        if record.get("encrypted"):
            if protected is None:
                session_password = self.session_encryption_passwords.get(record["id"])
                if session_password is None:
                    self._show_error(
                        "Ripresa non disponibile",
                        self._t(
                            "La password non è salvata nell'indice locale né "
                            "disponibile in questa sessione."
                        ),
                    )
                    return
                try:
                    protected = self.settings_store.protect_secret(session_password)
                except (OSError, RuntimeError) as error:
                    self._show_error("Password non disponibile", self._t(str(error)))
                    return
            else:
                try:
                    self.settings_store.unprotect_secret(protected)
                except (OSError, RuntimeError) as error:
                    self._show_error("Password non disponibile", self._t(str(error)))
                    return
            protected_passwords[str(selected_path)] = protected
        self._start_upload(
            [selected_path],
            resume_record=record,
            protected_passwords=protected_passwords,
            persist_passwords=record.get("protected_password") is not None,
        )

    @staticmethod
    def _valid_export_component(component: str) -> bool:
        reserved_names = {
            "CON",
            "PRN",
            "AUX",
            "NUL",
            *(f"COM{index}" for index in range(1, 10)),
            *(f"LPT{index}" for index in range(1, 10)),
        }
        invalid_characters = '<>:"/\\|?*'
        return (
            bool(component)
            and component not in {".", ".."}
            and len(component) <= 255
            and not component.endswith((".", " "))
            and not any(
                character in invalid_characters or ord(character) < 32
                for character in component
            )
            and component.split(".", 1)[0].upper() not in reserved_names
        )

    def download_selected(self) -> None:
        if self.busy:
            return
        record = self._selected_record()
        if not record or record["status"] != "complete":
            self._show_error(
                "Download non disponibile",
                self._t("Il file non è completo nell'archivio."),
            )
            return
        display_name = record.get("display_name") or record["name"]
        destination, _filter = QFileDialog.getSaveFileName(
            self,
            self._t("Salva file"),
            display_name,
        )
        if not destination:
            return
        try:
            client = self._client()
            part_indexes = {part["part_index"] for part in record["parts"]}
            if part_indexes != set(range(1, record["total_parts"] + 1)):
                raise RuntimeError("Indice incompleto: manca una o più parti del file.")
        except (OSError, ValueError, RuntimeError) as error:
            self._show_error("Download non disponibile", self._t(str(error)))
            return
        password = self._resolve_download_password(record) if record.get("encrypted") else None
        if record.get("encrypted") and password is None:
            return
        self.busy = True
        self._reset_progress()
        self._set_status(self._t("Download: {name}", name=display_name))
        threading.Thread(
            target=self._download_worker,
            args=(
                client,
                record,
                Path(destination),
                password[0] if password else None,
                password[1] if password else None,
            ),
            daemon=True,
        ).start()

    def download_selected_folder(self) -> None:
        if self.busy:
            return
        item_id = self._selected_id()
        if not item_id or not self._is_folder_iid(item_id):
            self._show_info("Lollipop", self._t("Seleziona una cartella dell'archivio."))
            return
        folder_path = self._folder_path_from_iid(item_id)
        folder_name = folder_path.rsplit("/", 1)[-1]
        if not self._valid_export_component(folder_name):
            self._show_error(
                "Download cartella non disponibile",
                self._t("Nome non valido per l'esportazione: {name}", name=folder_name),
            )
            return

        prefix = f"{folder_path}/"
        all_folders = self.archive.list_folders()
        folder_paths = [
            Path(item["name"][len(prefix):])
            for item in all_folders
            if item["name"].startswith(prefix)
        ]
        for item in all_folders:
            if not item["name"].startswith(prefix):
                continue
            relative_parts = item["name"][len(prefix):].split("/")
            if any(not self._valid_export_component(part) for part in relative_parts):
                self._show_error(
                    "Download cartella non disponibile",
                    self._t(
                        "Nome non valido per l'esportazione: {name}",
                        name=item["name"],
                    ),
                )
                return

        records: list[dict[str, Any]] = []
        incomplete_names: list[str] = []
        for summary in self.archive.list_files(folder=folder_path, recursive=True):
            record = self.archive.get_file(summary["id"])
            if record is None:
                self._show_error(
                    "Download cartella non disponibile",
                    self._t("Un file della cartella non è più presente nell'indice."),
                )
                return
            part_indexes = {part["part_index"] for part in record["parts"]}
            required_indexes = set(range(1, record["total_parts"] + 1))
            if record["status"] != "complete" or part_indexes != required_indexes:
                incomplete_names.append(record.get("display_name") or record["name"])
            records.append(record)
        if incomplete_names:
            self._show_error(
                "Download cartella non disponibile",
                self._t(
                    "Completa o riprendi tutti i file prima di scaricare la cartella "
                    "({count} incompleti):\n{files}",
                    count=len(incomplete_names),
                    files="\n".join(incomplete_names[:10]),
                ),
            )
            return

        directory_keys = {
            str(path).replace("\\", "/").casefold() for path in folder_paths
        }
        file_exports: list[tuple[dict[str, Any], Path]] = []
        seen_paths: set[str] = set()
        for record in records:
            record_folder = record["folder"]
            if record_folder == folder_path:
                relative_directory = ""
            elif record_folder.startswith(prefix):
                relative_directory = record_folder[len(prefix):]
            else:
                self._show_error(
                    "Download cartella non disponibile",
                    self._t("Un file non appartiene alla cartella selezionata."),
                )
                return
            directory_parts = relative_directory.split("/") if relative_directory else []
            filename = record.get("display_name") or record["name"]
            if (
                any(not self._valid_export_component(part) for part in directory_parts)
                or not self._valid_export_component(filename)
            ):
                self._show_error(
                    "Download cartella non disponibile",
                    self._t("Nome non valido per l'esportazione: {name}", name=filename),
                )
                return
            relative_path = Path(*directory_parts, filename)
            normalized_path = str(relative_path).replace("\\", "/").casefold()
            conflicts_with_directory = any(
                normalized_path == directory
                or directory.startswith(normalized_path + "/")
                for directory in directory_keys
            )
            if normalized_path in seen_paths or conflicts_with_directory:
                self._show_error(
                    "Download cartella non disponibile",
                    self._t(
                        "Percorso di esportazione duplicato: {name}",
                        name=relative_path.as_posix(),
                    ),
                )
                return
            seen_paths.add(normalized_path)
            file_exports.append((record, relative_path))

        try:
            client = self._client() if records else None
        except ValueError as error:
            self._show_error("Impostazioni non valide", self._t(str(error)))
            return
        passwords: dict[str, tuple[bytes, bytes | None]] = {}
        for record in records:
            if record.get("encrypted"):
                password = self._resolve_download_password(record)
                if password is None:
                    return
                passwords[record["id"]] = password

        parent_directory = QFileDialog.getExistingDirectory(
            self,
            self._t("Seleziona la destinazione della cartella"),
        )
        if not parent_directory:
            return
        destination = Path(parent_directory) / folder_name
        if destination.exists():
            self._show_error(
                "Download cartella non disponibile",
                self._t("La cartella di destinazione esiste già: {path}", path=destination),
            )
            return
        total_bytes = sum(record["size"] for record in records)
        self.busy = True
        self._reset_progress()
        self._set_status(self._t("Download cartella: {name}", name=folder_name))
        threading.Thread(
            target=self._download_folder_worker,
            args=(client, file_exports, folder_paths, destination, total_bytes, passwords),
            daemon=True,
        ).start()

    def _resolve_download_password(
        self,
        record: dict[str, Any],
    ) -> tuple[bytes, bytes | None] | None:
        protected = record.get("protected_password")
        if protected is not None:
            try:
                return self.settings_store.unprotect_secret(protected), None
            except (OSError, RuntimeError) as error:
                self._show_warning(
                    "Password non disponibile",
                    self._t(
                        "La password salvata non è leggibile; inseriscila "
                        "manualmente. Dettagli: {error}",
                        error=self._translate_detail(str(error)),
                    ),
                )
        session_password = self.session_encryption_passwords.get(record["id"])
        if session_password is not None:
            return session_password, None
        password, accepted = QInputDialog.getText(
            self,
            self._t("Password di cifratura"),
            self._t("Inserisci la password usata per cifrare questo file."),
            QLineEdit.EchoMode.Password,
        )
        if not accepted:
            return None
        if not password:
            self._show_error("Password non valida", self._t("La password non può essere vuota."))
            return None
        protected_to_save = None
        answer = QMessageBox.question(
            self,
            self._t("Salvare la password?"),
            self._t("Proteggere la password con DPAPI per questo account Windows?"),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer == QMessageBox.StandardButton.Yes:
            try:
                protected_to_save = self.settings_store.protect_secret(
                    password.encode("utf-8")
                )
            except (OSError, RuntimeError) as error:
                self._show_error("Password non disponibile", self._t(str(error)))
                return None
        return password.encode("utf-8"), protected_to_save

    def remove_selected_index(self) -> None:
        if self.busy:
            return
        record = self._selected_record()
        if record is None:
            self._show_info("Lollipop", self._t("Seleziona un elemento dall'archivio."))
            return
        answer = QMessageBox.question(
            self,
            self._t("Rimuovi indice"),
            self._t(
                "Rimuovere '{name}' solo dall'indice locale?\n"
                "Gli allegati su Discord non verranno eliminati.",
                name=record["name"],
            ),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self.archive.remove_file(record["id"])
        self.session_encryption_passwords.pop(record["id"], None)
        self._refresh_views()
        self._set_status(self._t("Elemento rimosso dall'indice locale."))

    def clear_index(self) -> None:
        if self.busy or not self.archive.list_files():
            return
        answer = QMessageBox.question(
            self,
            self._t("Svuota indice"),
            self._t(
                "Rimuovere tutti gli elementi solo dall'indice locale? "
                "I file su Discord resteranno intatti."
            ),
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self.archive.clear_files()
        self.session_encryption_passwords.clear()
        self._refresh_views()
        self._set_status(self._t("Indice locale svuotato."))

    def delete_selected_from_discord(self) -> None:
        if self.busy:
            return
        record = self._selected_record()
        if record is None:
            self._show_info("Lollipop", self._t("Seleziona un file dall'archivio."))
            return
        if not record["parts"]:
            self._show_error(
                "Impossibile eliminare",
                self._t(
                    "Non ci sono messaggi Discord indicizzati per questo file. "
                    "Sincronizza l'archivio prima di tentare l'eliminazione remota."
                ),
            )
            return
        answer = QMessageBox.question(
            self,
            self._t("Elimina da Discord"),
            self._t(
                "Eliminare '{name}' e le sue {parts} parti dal canale Discord?\n"
                "Questa operazione non si può annullare.",
                name=record["name"],
                parts=len(record["parts"]),
            ),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            client = self._client()
        except ValueError as error:
            self._show_error("Impostazioni non valide", self._t(str(error)))
            return
        self.busy = True
        self._set_status(self._t("Eliminazione da Discord: {name}", name=record["name"]))
        threading.Thread(
            target=self._delete_remote_worker,
            args=(client, record),
            daemon=True,
        ).start()

    def remove_selected_history(self) -> None:
        if self.busy:
            return
        row = self.history_table.currentRow()
        item = self.history_table.item(row, 0) if row >= 0 else None
        upload_id = item.data(_USER_ROLE) if item else None
        if not isinstance(upload_id, str):
            self._show_info("Lollipop", self._t("Seleziona un elemento dalla cronologia."))
            return
        answer = QMessageBox.question(
            self,
            self._t("Cronologia upload"),
            self._t("Eliminare la voce selezionata?"),
        )
        if answer == QMessageBox.StandardButton.Yes:
            self.archive.remove_upload_history(upload_id)
            self.refresh_history()

    def clear_history(self) -> None:
        if self.busy or not self.archive.list_upload_history():
            return
        answer = QMessageBox.question(
            self,
            self._t("Cronologia upload"),
            self._t("Svuotare tutta la cronologia upload?"),
        )
        if answer == QMessageBox.StandardButton.Yes:
            self.archive.clear_upload_history()
            self.refresh_history()

    def _move_dropped_item(self, source_id: str, target_id: str) -> None:
        if not self._is_folder_iid(target_id):
            return
        destination = self._folder_path_from_iid(target_id)
        try:
            if self._is_folder_iid(source_id):
                source = self._folder_path_from_iid(source_id)
                parent = source.rsplit("/", 1)[0] if "/" in source else ""
                if destination == parent:
                    return
                new_path = self.archive.move_folder(source, destination)
                if self.current_folder == source:
                    self.current_folder = new_path
                elif self.current_folder.startswith(source + "/"):
                    self.current_folder = new_path + self.current_folder[len(source):]
                self._update_folder_path_label()
            else:
                record = self.archive.get_file(source_id)
                if record is None:
                    return
                if record["folder"] == destination:
                    return
                self.archive.assign_file_to_folder(source_id, destination)
        except (ValueError, RuntimeError) as error:
            self._show_error("Spostamento non riuscito", self._t(str(error)))
            return
        self._refresh_views()
        self._set_status(self._t("File spostato nella cartella."))

    def refresh_archive(self) -> None:
        if not hasattr(self, "tree"):
            return
        self.tree.clear()
        records = self.archive.list_files(
            self.search_edit.text(),
            self.current_folder,
        )
        selected_letter = self.letter_box.currentText()
        if selected_letter != self._t("Tutte"):
            records = [
                record
                for record in records
                if record["name"] and record["name"][0].upper() == selected_letter
            ]
        folder_icon = _folder_icon()

        for folder in self.archive.list_child_folders(self.current_folder):
            item_id = f"{_FOLDER_PREFIX}{folder['path']}"
            item = QTreeWidgetItem(
                [
                    self.channel_name or self._t("Non sincronizzato"),
                    self._t("Cartella"),
                    "—",
                    folder["name"],
                    folder["path"],
                    self._format_size(folder["size"]),
                    "—",
                    "—",
                    "—",
                ]
            )
            item.setData(0, _USER_ROLE, item_id)
            item.setIcon(3, folder_icon)
            item.setFlags(
                item.flags()
                | Qt.ItemFlag.ItemIsDragEnabled
                | Qt.ItemFlag.ItemIsDropEnabled
            )
            for column in range(self.tree.columnCount()):
                item.setBackground(column, QBrush(QColor(folder["color"])))
            self.tree.addTopLevelItem(item)

        for record in records:
            message = record["first_message_id"] or "—"
            if record["total_parts"] > 1 and record["first_message_id"]:
                message += f" (+{record['total_parts'] - 1})"
            item = QTreeWidgetItem(
                [
                    self.channel_name or self._t("Non sincronizzato"),
                    self._t("File cifrato") if record["encrypted"] else self._t("File"),
                    str(record["row_number"]),
                    record["name"],
                    record["source_path"] or "Discord",
                    self._format_size(record["size"]),
                    Path(record["name"]).suffix or "—",
                    record["tag"],
                    message,
                ]
            )
            item.setData(0, _USER_ROLE, record["id"])
            item.setIcon(3, _file_icon_for_name(record["name"]))
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsDragEnabled)
            if record["file_color"]:
                brush = QBrush(QColor(record["file_color"]))
                for column in range(self.tree.columnCount()):
                    item.setBackground(column, brush)
            if record["status"] != "complete":
                item.setForeground(1, QBrush(QColor(_PALETTE["danger"])))
            self.tree.addTopLevelItem(item)

    def refresh_history(self) -> None:
        if not hasattr(self, "history_table"):
            return
        records = self.archive.list_upload_history()
        self.history_table.setRowCount(len(records))
        labels = {
            "uploading": "In corso",
            "complete": "Completato",
            "failed": "Errore",
            "cancelled": "Annullato",
            "interrupted": "Interrotto",
        }
        for row, record in enumerate(records):
            speed = (
                self._format_speed(record["speed_bps"])
                if record["speed_bps"] > 0
                else "—"
            )
            values = (
                record["name"],
                f"{self._format_size(record['uploaded_bytes'])} / "
                f"{self._format_size(record['total_bytes'])}",
                self._t(labels.get(record["status"], record["status"])),
                record["started_at"],
                speed,
                self._translate_detail(record["error"] or ""),
            )
            for column, value in enumerate(values):
                cell = QTableWidgetItem(value)
                if column == 0:
                    cell.setData(_USER_ROLE, record["id"])
                self.history_table.setItem(row, column, cell)
        self.history_table.resizeRowsToContents()

    def _refresh_views(self) -> None:
        self.refresh_archive()
        self.refresh_history()

    def _reset_progress(self, indeterminate: bool = False) -> None:
        self.progress_bar.setRange(0, 0 if indeterminate else 100)
        self.progress_bar.setValue(0)
        self.current_file_label.setText(self._t("File corrente: —"))
        self.batch_label.setText(self._t("Batch: —"))
        self.speed_label.setText(self._t("Velocità: —"))
        self.eta_label.setText(self._t("ETA: —"))

    def _set_status(self, message: str) -> None:
        self.statusBar().showMessage(message)

    def _finish_operation(self) -> None:
        self.busy = False
        self.cancel_event = None
        self.cancel_button.setEnabled(False)
        self.progress_bar.setRange(0, 100)

    def _process_events(self) -> None:
        try:
            while True:
                event, payload = self.events.get_nowait()
                if event == "status":
                    self._set_status(payload)
                elif event == "channel_name_lookup_done":
                    channel_id, name, error = payload
                    if self.channel_lookup_button:
                        self.channel_lookup_button.setEnabled(True)
                    if self.settings_dialog and self.channel_status_label:
                        self.channel_status_label.setText(
                            self._t(
                                "Canale Discord: {name}",
                                name=name or self._t("Non sincronizzato"),
                            )
                        )
                    if name and channel_id == self.channel_id:
                        self.channel_name = name
                        self.channel_label.setText(
                            self._t("Canale Discord: {name}", name=name)
                        )
                        self.refresh_archive()
                    if error:
                        message = self._translate_detail(error)
                        self._set_status(
                            self._t(
                                "Nome canale non disponibile: {error}",
                                error=message,
                            )
                        )
                        if self.settings_dialog:
                            self._show_error("Nome canale non disponibile", message)
                    elif name:
                        self._set_status(self._t("Nome canale aggiornato."))
                elif event == "upload_progress":
                    (
                        _upload_id,
                        file_current,
                        file_total,
                        batch_current,
                        batch_total,
                        name,
                        speed,
                    ) = payload
                    self.current_file_label.setText(
                        self._t(
                            "File corrente: {name} — {current} / {total}",
                            name=name,
                            current=self._format_size(file_current),
                            total=self._format_size(file_total),
                        )
                    )
                    self.batch_label.setText(
                        self._t(
                            "Batch: {current} / {total}",
                            current=self._format_size(batch_current),
                            total=self._format_size(batch_total),
                        )
                    )
                    percent = (
                        100
                        if batch_total == 0
                        else min(100, int(batch_current * 100 / batch_total))
                    )
                    self.progress_bar.setValue(percent)
                    self.speed_label.setText(
                        self._t("Velocità: {speed}", speed=self._format_speed(speed))
                    )
                    remaining = max(0, batch_total - batch_current)
                    self.eta_label.setText(
                        self._t(
                            "ETA: {eta}",
                            eta=self._format_eta(remaining / speed) if speed > 0 else "—",
                        )
                    )
                    self.refresh_history()
                elif event in ("progress", "folder_download_progress"):
                    current, total, name = payload
                    percent = 100 if total == 0 else min(100, int(current * 100 / total))
                    self.current_file_label.setText(
                        self._t(
                            "File corrente: {name} — {current} / {total}",
                            name=name,
                            current=self._format_size(current),
                            total=self._format_size(total),
                        )
                    )
                    self.batch_label.setText(
                        self._t(
                            "Batch: {current} / {total}",
                            current=self._format_size(current),
                            total=self._format_size(total),
                        )
                    )
                    self.progress_bar.setValue(percent)
                elif event == "upload_done":
                    self._finish_operation()
                    self._refresh_views()
                    failures = payload["failures"]
                    if payload["cancelled"]:
                        self._set_status(
                            self._t("Upload annullato; le parti caricate sono conservate.")
                        )
                        details = "\n".join(
                            self._translate_detail(item) for item in failures[:5]
                        )
                        message = self._t(
                            "Se un file è incompleto, puoi riprenderlo dall'archivio."
                        )
                        self._show_info(
                            "Upload annullato",
                            message + (f"\n\n{details}" if details else ""),
                        )
                    elif failures:
                        self._set_status(
                            self._t("Upload terminato con {count} errore/i.", count=len(failures))
                        )
                        self._show_error(
                            "Upload terminato",
                            "\n".join(
                                self._translate_detail(item) for item in failures[:10]
                            ),
                        )
                    else:
                        self.progress_bar.setValue(100)
                        self._set_status(self._t("Upload completato."))
                        if not self.upload_queue:
                            self._show_info("Lollipop", self._t("Upload completato"))
                    self._start_next_upload()
                elif event == "sync_done":
                    self._finish_operation()
                    (complete, incomplete), channel_name, channel_name_error = payload
                    if channel_name is not None:
                        self.channel_name = channel_name
                        self.channel_label.setText(
                            self._t("Canale Discord: {name}", name=channel_name)
                        )
                    self._refresh_views()
                    self.progress_bar.setValue(100)
                    summary = self._t(
                        "Sincronizzazione completata: {complete} completi, "
                        "{incomplete} incompleti/non trovati.",
                        complete=complete,
                        incomplete=incomplete,
                    )
                    if channel_name_error:
                        summary += "\n\n" + self._t(
                            "Nome canale non disponibile: {error}",
                            error=self._translate_detail(channel_name_error),
                        )
                    self._set_status(summary)
                    self._show_info("Lollipop", summary)
                    self._start_next_upload()
                elif event == "sync_error":
                    self._finish_operation()
                    self._set_status(
                        self._t("Sincronizzazione non riuscita: {error}", error=payload)
                    )
                    self._show_error(
                        "Sincronizzazione non riuscita",
                        self._translate_detail(payload),
                    )
                    self._start_next_upload()
                elif event == "download_done":
                    self._finish_operation()
                    self.progress_bar.setValue(100)
                    self._set_status(self._t("Download completato e verificato."))
                    self._show_info(
                        "Lollipop",
                        self._t("File salvato e verificato:\n{path}", path=payload),
                    )
                    self._start_next_upload()
                elif event == "folder_download_done":
                    self._finish_operation()
                    self.progress_bar.setValue(100)
                    self._set_status(
                        self._t("Cartella scaricata e verificata: {path}", path=payload)
                    )
                    self._show_info(
                        "Download cartella completato",
                        self._t("Cartella salvata e verificata:\n{path}", path=payload),
                    )
                    self._start_next_upload()
                elif event == "folder_download_error":
                    self._finish_operation()
                    self._set_status(
                        self._t("Download cartella non riuscito: {error}", error=payload)
                    )
                    self._show_error(
                        "Download cartella non riuscito",
                        self._translate_detail(payload),
                    )
                    self._start_next_upload()
                elif event == "delete_done":
                    self._finish_operation()
                    self._refresh_views()
                    self._set_status(self._t("File eliminato da Discord: {name}", name=payload))
                    self._show_info(
                        "Lollipop",
                        self._t("Eliminato da Discord:\n{name}", name=payload),
                    )
                    self._start_next_upload()
                elif event == "delete_error":
                    self._finish_operation()
                    self._set_status(
                        self._t("Eliminazione non riuscita: {error}", error=payload)
                    )
                    self._show_error(
                        "Eliminazione non riuscita",
                        self._t(
                            "{error}\n\nL'indice locale è stato conservato. "
                            "Usa Aggiorna archivio per riallinearlo.",
                            error=payload,
                        ),
                    )
                    self._start_next_upload()
                elif event == "error":
                    self._finish_operation()
                    self._set_status(
                        self._t("Operazione non riuscita: {error}", error=payload)
                    )
                    self._show_error(
                        "Operazione non riuscita",
                        self._translate_detail(payload),
                    )
                    self._start_next_upload()
        except queue.Empty:
            pass

    def closeEvent(self, event: Any) -> None:
        if self.busy:
            answer = QMessageBox.question(
                self,
                self._t("Operazione in corso"),
                self._t(
                    "Un'operazione è ancora in corso. Chiudendo l'app potrebbe "
                    "essere interrotta. Vuoi uscire comunque?"
                ),
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if answer != QMessageBox.StandardButton.Yes:
                event.ignore()
                return
            if self.cancel_event:
                self.cancel_event.set()
        self.event_timer.stop()
        event.accept()


def main() -> None:
    application = QApplication.instance() or QApplication([])
    window = QtLollipopApp()
    window.show()
    application.exec()

