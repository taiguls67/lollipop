from __future__ import annotations

import base64
import hashlib
import math
import os
import queue
import shutil
import tempfile
import threading
import time
import uuid
from collections import deque
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Protocol

from lollipop.discord_client import (
    CHUNK_SIZE,
    DiscordClient,
    encode_marker,
    message_to_archive_part,
)
from lollipop.crypto import CIPHER_ID, decrypt_file, encrypt_file
from lollipop.localization import LANGUAGE_NAMES, SUPPORTED_LANGUAGES, language_name, translate
from lollipop.settings import SettingsStore
from lollipop.storage import Archive

PROGRAM_TITLE = "Lollipop - Discord file manager"


class UploadCancelled(Exception):
    pass


class UploadClient(Protocol):
    def send_part(self, upload_name: str, content: str, data: bytes) -> dict[str, Any]:
        ...


class DownloadClient(Protocol):
    def get_message(self, message_id: str) -> dict[str, Any]:
        ...

    def download_attachment(self, url: str, destination: Path) -> int:
        ...


@dataclass
class UploadJob:
    client: DiscordClient
    paths: list[Path]
    tag: str
    resume_record: dict[str, Any] | None
    folder_path: str
    protected_passwords: dict[str, bytes]
    persist_passwords: bool


def _load_tkinter() -> None:
    global Canvas, BooleanVar, END, Frame, Label, Menu, StringVar, Tk, Toplevel
    global colorchooser, filedialog, messagebox, simpledialog, ttk, tkfont
    from tkinter import (
        BooleanVar,
        Canvas,
        END,
        Frame,
        Label,
        Menu,
        StringVar,
        Tk,
        Toplevel,
        colorchooser,
        filedialog,
        messagebox,
        simpledialog,
        ttk,
    )
    from tkinter import font as tkfont


class LollipopApp:
    FOLDER_IID_PREFIX = "folder::"
    DRAG_THRESHOLD = 20

    def __init__(self, root: Tk) -> None:
        self.root = root
        self.settings_store = SettingsStore()
        try:
            self.language = self.settings_store.load_language()
        except RuntimeError as error:
            self.language = "en"
            messagebox.showerror(
                self._t("Impostazioni lingua"),
                self._translate_detail(str(error)),
            )
        self.root.title(PROGRAM_TITLE)
        self.root.geometry("1200x810")
        self.root.minsize(980, 700)
        available_fonts = set(tkfont.families(self.root))
        self.brand_font = next(
            (
                family
                for family in (
                    "Arial Rounded MT Bold",
                    "Segoe Print",
                    "Comic Sans MS",
                    "Cooper Black",
                    "Segoe UI",
                )
                if family in available_fonts
            ),
            "Segoe UI",
        )
        self.archive = Archive()
        self.events: queue.Queue[tuple[str, Any]] = queue.Queue()
        self.busy = False
        self.cancel_event: threading.Event | None = None
        self.selected_paths: list[Path] = []
        self.upload_queue: deque[UploadJob] = deque()
        self.session_encryption_passwords: dict[str, bytes] = {}
        self.drag_source_id: str | None = None
        self.drag_origin: tuple[int, int] | None = None
        self.drag_moved = False

        try:
            saved_settings = self.settings_store.load() or {}
        except RuntimeError as error:
            saved_settings = {}
            messagebox.showerror(
                self._t("Impostazioni Discord"),
                self._translate_detail(str(error)),
            )
        self.token_var = StringVar(
            value=os.environ.get("LOLLIPOP_DISCORD_TOKEN", saved_settings.get("token", ""))
        )
        self.channel_var = StringVar(
            value=os.environ.get(
                "LOLLIPOP_CHANNEL_ID",
                saved_settings.get("channel_id", ""),
            )
        )
        self.channel_name = (
            self.archive.get_channel_name(self.channel_var.get())
            if self.channel_var.get()
            else None
        )
        self.language_var = StringVar(
            value=language_name(self.language)
        )
        self.selection_var = StringVar(value=self._t("Nessun file selezionato"))
        self.upload_queue_var = StringVar(
            value=self._t("Upload in coda: {count}", count=0)
        )
        self.tag_var = StringVar()
        self.search_var = StringVar()
        self.letter_var = StringVar(value=self._t("Tutte"))
        self.current_folder = ""
        self.folder_path_var = StringVar(value=self._t("Archivio"))
        self.status_var = StringVar(value=self._t("Pronto"))
        self.current_file_var = StringVar(value=self._t("File corrente: —"))
        self.batch_var = StringVar(value=self._t("Batch: —"))
        self.speed_var = StringVar(value=self._t("Velocità: —"))
        self.eta_var = StringVar(value=self._t("ETA: —"))

        style = ttk.Style(self.root)
        if "clam" in style.theme_names():
            style.theme_use("clam")
        self.root.configure(bg="#FFF7FA")
        style.configure("TFrame", background="#FFF7FA")
        style.configure("TLabelframe", background="#FFF7FA", bordercolor="#F1C4D6")
        style.configure(
            "TLabelframe.Label",
            background="#FFF7FA",
            foreground="#8E3B66",
            font=("Segoe UI", 9, "bold"),
        )
        style.configure("TLabel", background="#FFF7FA", foreground="#49323D")
        style.configure(
            "TButton",
            background="#F7E5ED",
            foreground="#63354B",
            bordercolor="#E9B8CD",
            padding=(9, 5),
        )
        style.map(
            "TButton",
            background=[("active", "#F2CBDC"), ("pressed", "#EFB8D0")],
            foreground=[("disabled", "#A9959E")],
        )
        style.configure(
            "Lollipop.TButton",
            background="#DF6E9E",
            foreground="#FFFFFF",
            bordercolor="#C95284",
            font=("Segoe UI", 9, "bold"),
            padding=(10, 5),
        )
        style.map(
            "Lollipop.TButton",
            background=[("active", "#D4578D"), ("pressed", "#C7477A")],
            foreground=[("disabled", "#F8EAF0")],
        )
        style.configure(
            "Treeview",
            background="#FFFCFE",
            fieldbackground="#FFFCFE",
            foreground="#49323D",
            bordercolor="#F1D4E0",
            rowheight=27,
        )
        style.map(
            "Treeview",
            background=[("selected", "#F4C3D7")],
            foreground=[("selected", "#54253B")],
        )
        style.configure(
            "Treeview.Heading",
            background="#FBE8F0",
            foreground="#783854",
            bordercolor="#F1C4D6",
            font=("Segoe UI", 9, "bold"),
        )
        style.map("Treeview.Heading", background=[("active", "#F5D4E2")])
        style.configure(
            "TNotebook",
            background="#FFF7FA",
            bordercolor="#F1C4D6",
            tabmargins=(2, 4, 2, 0),
        )
        style.configure(
            "TNotebook.Tab",
            background="#F7E5ED",
            foreground="#75465B",
            font=("Segoe UI", 9, "bold"),
            padding=(12, 3, 12, 3),
        )
        style.map(
            "TNotebook.Tab",
            background=[("selected", "#F4C3D7"), ("active", "#F5D4E2")],
            foreground=[("selected", "#783854")],
            padding=[
                ("selected", (14, 8, 14, 2)),
                ("!selected", (12, 3, 12, 3)),
            ],
            relief=[("selected", "raised"), ("!selected", "flat")],
        )
        style.configure(
            "Horizontal.TProgressbar",
            background="#DF6E9E",
            troughcolor="#F7E5ED",
            bordercolor="#F1C4D6",
        )
        style.configure("Treeview", font=("Segoe UI", 9))
        style.configure("Treeview.Heading", font=("Segoe UI", 9, "bold"))
        self.root.option_add("*Menu.background", "#FFFCFE")
        self.root.option_add("*Menu.foreground", "#49323D")
        self.root.option_add("*Menu.activeBackground", "#F4C3D7")
        self.root.option_add("*Menu.activeForeground", "#54253B")
        self._build_menu()
        self._build_ui()
        self._refresh_views()
        self.root.after(100, self._poll_events)

    def _t(self, text: str, **values: Any) -> str:
        return translate(text, self.language, **values)

    def _translate_detail(self, text: str) -> str:
        if ": " not in text:
            return self._t(text)
        name, detail = text.split(": ", 1)
        return f"{name}: {self._t(detail)}"

    def _focus_search(self) -> None:
        search_edit = getattr(self, "search_edit", None)
        if search_edit is not None:
            search_edit.focus_set()
            search_edit.selection_range(0, "end")

    def change_language(self, _event: Any = None) -> None:
        selected_name = self.language_var.get()
        selected_language = next(
            (code for code, name in LANGUAGE_NAMES.items() if name == selected_name),
            self.language,
        )
        if self.busy:
            self.language_var.set(language_name(self.language))
            return
        if selected_language == self.language:
            return

        selected_file = self.tree.selection()
        selected_history = self.history_tree.selection()
        try:
            self.settings_store.save_language(selected_language)
        except (OSError, ValueError) as error:
            messagebox.showerror(
                self._t("Impostazioni lingua"),
                self._translate_detail(str(error)),
            )
        self.language = selected_language
        self.root.configure(menu="")
        for widget in self.root.winfo_children():
            widget.destroy()
        self.root.title(PROGRAM_TITLE)
        self.status_var.set(self._t("Pronto"))
        self.current_file_var.set(self._t("File corrente: —"))
        self.batch_var.set(self._t("Batch: —"))
        self.speed_var.set(self._t("Velocità: —"))
        self.eta_var.set(self._t("ETA: —"))
        self.letter_var.set(self._t("Tutte"))
        self.language_var.set(language_name(self.language))
        self._build_menu()
        self._build_ui()
        self._update_selection_label()
        self._refresh_views()
        if selected_file and self.tree.exists(selected_file[0]):
            self.tree.selection_set(selected_file[0])
        if selected_history and self.history_tree.exists(selected_history[0]):
            self.history_tree.selection_set(selected_history[0])
        self.notebook.select(self.archive_tab)

    def _build_ui(self) -> None:
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(3, weight=1)

        header = Frame(self.root, bg="#A94270", height=56)
        header.grid(row=0, column=0, sticky="ew")
        header.grid_propagate(False)
        candy_mark = Canvas(
            header,
            width=34,
            height=36,
            bg="#A94270",
            highlightthickness=0,
        )
        candy_mark.create_line(20, 20, 29, 30, fill="#FFF1F6", width=3)
        candy_mark.create_oval(
            3,
            2,
            25,
            24,
            fill="#F7A8C8",
            outline="#FFF1F6",
            width=2,
        )
        candy_mark.create_arc(
            8,
            7,
            19,
            18,
            start=25,
            extent=285,
            style="arc",
            outline="#FFFFFF",
            width=2,
        )
        candy_mark.pack(side="left", padx=(12, 0), pady=9)
        Label(
            header,
            text="LOLLIPOP",
            bg="#A94270",
            fg="white",
            font=(self.brand_font, 16, "bold"),
        ).pack(side="left", padx=(4, 8))
        Label(
            header,
            text=self._t("Gestione archivio Discord"),
            bg="#A94270",
            fg="#FCE8F1",
            font=("Segoe UI", 10),
        ).pack(side="left", pady=(3, 0))
        ttk.Button(header, text=self._t("Impostazioni bot"), command=self.show_token_settings).pack(
            side="right", padx=12, pady=11
        )
        ttk.Button(
            header,
            text=self._t("Nuovo upload"),
            command=self.choose_files,
            style="Lollipop.TButton",
        ).pack(
            side="right", padx=3, pady=11
        )

        search_frame = ttk.Frame(self.root)
        search_frame.grid(row=1, column=0, sticky="ew", padx=10, pady=(8, 4))
        ttk.Label(search_frame, text=self._t("Cerca:")).grid(row=0, column=0, padx=(2, 4))
        search = ttk.Entry(search_frame, textvariable=self.search_var, width=28)
        self.search_edit = search
        search.grid(row=0, column=1, padx=3)
        search.bind("<Return>", lambda _event: self._refresh_views())
        self.root.bind("<Control-f>", lambda _event: self._focus_search())
        self.root.bind("<Control-F>", lambda _event: self._focus_search())
        ttk.Label(search_frame, text=self._t("Lettera:")).grid(row=0, column=2, padx=(12, 4))
        self.letter_box = ttk.Combobox(
            search_frame,
            textvariable=self.letter_var,
            values=(self._t("Tutte"),) + tuple("ABCDEFGHIJKLMNOPQRSTUVWXYZ"),
            state="readonly",
            width=8,
        )
        self.letter_box.grid(row=0, column=3, padx=3)
        self.letter_box.bind("<<ComboboxSelected>>", lambda _event: self._refresh_views())
        ttk.Button(search_frame, text=self._t("Cerca"), command=self._refresh_views).grid(
            row=0, column=4, padx=(8, 3)
        )
        ttk.Button(search_frame, text=self._t("Mostra tutti"), command=self.show_all).grid(
            row=0, column=5, padx=3
        )
        search_frame.columnconfigure(6, weight=1)

        upload_frame = ttk.LabelFrame(self.root, text=self._t("Carica file o cartella"))
        upload_frame.grid(row=2, column=0, sticky="ew", padx=10, pady=4)
        upload_frame.columnconfigure(0, weight=1)
        ttk.Entry(
            upload_frame,
            textvariable=self.selection_var,
            state="readonly",
        ).grid(row=0, column=0, padx=5, pady=7, sticky="ew")
        ttk.Button(upload_frame, text=self._t("Scegli file"), command=self.choose_files).grid(
            row=0, column=1, padx=3, pady=7
        )
        ttk.Button(upload_frame, text=self._t("SCEGLI CARTELLA"), command=self.choose_folder).grid(
            row=0, column=2, padx=3, pady=7
        )
        ttk.Label(upload_frame, text=self._t("Tag:")).grid(row=0, column=3, padx=(8, 3), pady=7)
        ttk.Entry(upload_frame, textvariable=self.tag_var, width=14).grid(
            row=0, column=4, padx=3, pady=7
        )
        ttk.Label(upload_frame, text=self._t("Destinazione:")).grid(
            row=0, column=5, padx=(8, 3), pady=7
        )
        ttk.Entry(upload_frame, textvariable=self.channel_var, width=18, state="readonly").grid(
            row=0, column=6, padx=3, pady=7
        )
        ttk.Button(
            upload_frame,
            text=self._t("Carica"),
            command=self.start_selected_upload,
            style="Lollipop.TButton",
        ).grid(
            row=0, column=7, padx=(8, 3), pady=7
        )
        self.cancel_button = ttk.Button(
            upload_frame,
            text=self._t("Interrompi upload"),
            command=self.cancel_upload,
            state="disabled",
        )
        self.cancel_button.grid(row=0, column=8, padx=3, pady=7)
        ttk.Label(upload_frame, textvariable=self.upload_queue_var).grid(
            row=1, column=0, columnspan=9, padx=8, pady=(0, 5), sticky="w"
        )
        self._update_upload_queue_label()

        self.notebook = ttk.Notebook(self.root)
        self.notebook.grid(row=3, column=0, sticky="nsew", padx=10, pady=4)
        self.archive_tab = ttk.Frame(self.notebook)
        self.history_tab = ttk.Frame(self.notebook)
        self.notebook.add(self.archive_tab, text=self._t("Archivio"))
        self.notebook.add(self.history_tab, text=self._t("Cronologia upload"))
        self.notebook.select(self.archive_tab)
        self.archive_tab.columnconfigure(0, weight=1)
        self.archive_tab.rowconfigure(1, weight=1)
        folder_navigation = ttk.Frame(self.archive_tab)
        folder_navigation.grid(row=0, column=0, sticky="ew", padx=4, pady=(4, 2))
        self.up_folder_button = ttk.Button(
            folder_navigation,
            text=self._t("Su"),
            command=self.navigate_up,
        )
        self.up_folder_button.pack(side="left", padx=(0, 6))
        ttk.Label(
            folder_navigation,
            textvariable=self.folder_path_var,
        ).pack(side="left", fill="x", expand=True)
        ttk.Button(
            folder_navigation,
            text=self._t("Nuova cartella"),
            command=self.create_folder,
        ).pack(side="right")
        self._update_folder_path_label()
        tree_frame = ttk.Frame(self.archive_tab)
        tree_frame.grid(row=1, column=0, sticky="nsew")
        self.tree = self._create_tree(
            tree_frame,
            (
                ("channel", self._t("Canale"), 130, False),
                ("type", self._t("Tipo"), 75, False),
                ("row_id", self._t("ID"), 55, False),
                ("name", self._t("Nome file"), 330, True),
                ("path", self._t("Percorso"), 300, True),
                ("size", self._t("Dimensione"), 105, False),
                ("extension", self._t("Estensione"), 90, False),
                ("tag", self._t("Tag"), 125, False),
                ("message", self._t("Messaggio"), 180, False),
            ),
        )
        self.tree.tag_configure("incomplete", foreground="#a02b2b")
        self.tree.bind("<ButtonPress-1>", self._begin_archive_drag, add="+")
        self.tree.bind("<B1-Motion>", self._track_archive_drag, add="+")
        self.tree.bind("<ButtonRelease-1>", self._finish_archive_drag, add="+")
        self.tree.bind("<Button-3>", self._show_archive_context_menu)
        self.tree.bind("<Double-1>", self._open_archive_item)
        self.tree.bind("<Return>", self._handle_archive_return)
        self.history_tree = self._create_tree(
            self.history_tab,
            (
                ("name", self._t("File"), 260, True),
                ("progress", self._t("Trasferito"), 135, False),
                ("status", self._t("Stato"), 105, False),
                ("date", self._t("Avviato"), 150, False),
                ("speed", self._t("Velocità"), 115, False),
                ("error", self._t("Dettagli / errore"), 360, True),
            ),
        )

        progress_frame = ttk.LabelFrame(self.root, text=self._t("Avanzamento"))
        progress_frame.grid(row=4, column=0, sticky="ew", padx=10, pady=4)
        progress_frame.columnconfigure(0, weight=1)
        ttk.Label(progress_frame, textvariable=self.current_file_var).grid(
            row=0, column=0, padx=6, pady=(5, 1), sticky="w"
        )
        self.batch_progress = ttk.Progressbar(
            progress_frame, mode="determinate", maximum=100
        )
        self.batch_progress.grid(row=1, column=0, padx=6, sticky="ew")
        ttk.Label(progress_frame, textvariable=self.batch_var).grid(
            row=2, column=0, padx=6, pady=(5, 1), sticky="w"
        )
        progress_info = ttk.Frame(progress_frame)
        progress_info.grid(row=3, column=0, sticky="ew", padx=6, pady=(4, 5))
        ttk.Label(progress_info, textvariable=self.status_var).pack(side="left")
        ttk.Label(progress_info, textvariable=self.speed_var).pack(side="right", padx=(8, 0))
        ttk.Label(progress_info, textvariable=self.eta_var).pack(side="right")

        actions = ttk.Frame(self.root)
        actions.grid(row=5, column=0, sticky="ew", padx=8, pady=(3, 8))
        buttons = (
            (self._t("Aggiorna archivio"), self.sync_archive),
            (self._t("Scarica selezionato"), self.download_selected),
            (self._t("Rimuovi indice"), self.remove_selected_index),
            (self._t("Svuota indice"), self.clear_index),
            (self._t("Elimina da Discord"), self.delete_selected_from_discord),
            (self._t("Riprendi"), self.resume_selected),
            (self._t("Elimina cronologia"), self.remove_selected_history),
            (self._t("Svuota cronologia"), self.clear_history),
        )
        for column, (label, command) in enumerate(buttons):
            ttk.Button(actions, text=label, command=command).grid(
                row=0, column=column, padx=2, sticky="ew"
            )
            actions.columnconfigure(column, weight=1)

    def _build_menu(self) -> None:
        menu_bar = Menu(self.root)
        file_menu = Menu(menu_bar, tearoff=False)
        file_menu.add_command(label=self._t("Scegli file…"), command=self.choose_files)
        file_menu.add_command(label=self._t("Scegli cartella…"), command=self.choose_folder)
        file_menu.add_separator()
        file_menu.add_command(label=self._t("Esci"), command=self.root.destroy)
        menu_bar.add_cascade(label=self._t("File"), menu=file_menu)

        archive_menu = Menu(menu_bar, tearoff=False)
        archive_menu.add_command(label=self._t("Sincronizza archivio"), command=self.sync_archive)
        archive_menu.add_command(
            label=self._t("Nuova cartella"),
            command=self.create_folder,
        )
        archive_menu.add_command(
            label=self._t("Scarica selezionato"),
            command=self.download_selected,
        )
        archive_menu.add_command(label=self._t("Riprendi upload"), command=self.resume_selected)
        archive_menu.add_separator()
        archive_menu.add_command(
            label=self._t("Rinomina nell'archivio…"),
            command=self.rename_selected,
        )
        archive_menu.add_command(
            label=self._t("Colore cartella…"),
            command=self.color_selected_folder,
        )
        archive_menu.add_command(
            label=self._t("Rimuovi indice"),
            command=self.remove_selected_index,
        )
        archive_menu.add_command(
            label=self._t("Elimina da Discord…"),
            command=self.delete_selected_from_discord,
        )
        menu_bar.add_cascade(label=self._t("Archivio"), menu=archive_menu)

        language_menu = Menu(menu_bar, tearoff=False)
        for code in SUPPORTED_LANGUAGES:
            language_menu.add_radiobutton(
                label=LANGUAGE_NAMES[code],
                variable=self.language_var,
                value=LANGUAGE_NAMES[code],
                command=self.change_language,
            )
        menu_bar.add_cascade(label=self._t("Lingua"), menu=language_menu)

        help_menu = Menu(menu_bar, tearoff=False)
        help_menu.add_command(
            label=self._t("Informazioni su Lollipop"),
            command=lambda: messagebox.showinfo(
                "Lollipop",
                self._t(
                    "Gestione archivio file Discord\nUpload a parti, sincronizzazione e verifica SHA-256."
                ),
            ),
        )
        menu_bar.add_cascade(label=self._t("?"), menu=help_menu)
        self.root.configure(menu=menu_bar)

        self.context_menu = Menu(self.root, tearoff=False)
        self.context_menu.add_command(
            label=self._t("Apri cartella"),
            command=self.open_selected_folder,
        )
        self.context_menu.add_command(
            label=self._t("Nuova sottocartella"),
            command=self.create_subfolder_selected,
        )
        self.context_menu.add_command(
            label=self._t("Scarica cartella…"),
            command=self.download_selected_folder,
        )
        self.context_menu.add_command(
            label=self._t("Rinomina cartella…"),
            command=self.rename_selected_folder,
        )
        self.context_menu.add_command(
            label=self._t("Elimina cartella…"),
            command=self.delete_selected_folder,
        )
        self.context_menu.add_separator()
        self.context_menu.add_command(
            label=self._t("Scarica selezionato"),
            command=self.download_selected,
        )
        self.context_menu.add_command(
            label=self._t("Rinomina nell'archivio…"),
            command=self.rename_selected,
        )
        self.context_menu.add_command(
            label=self._t("Colore cartella…"),
            command=self.color_selected_folder,
        )
        self.context_menu.add_command(
            label=self._t("Colore file…"),
            command=self.color_selected_file,
        )
        self.context_menu.add_command(
            label=self._t("Riprendi upload incompleto"),
            command=self.resume_selected,
        )
        self.context_menu.add_separator()
        self.context_menu.add_command(
            label=self._t("Rimuovi solo dall'indice"),
            command=self.remove_selected_index,
        )
        self.context_menu.add_command(
            label=self._t("Elimina file da Discord…"),
            command=self.delete_selected_from_discord,
        )
        self.empty_context_menu = Menu(self.root, tearoff=False)
        self.empty_context_menu.add_command(
            label=self._t("Crea cartella"),
            command=self.create_folder,
        )

    def _show_archive_context_menu(self, event: Any) -> None:
        row_id = self.tree.identify_row(event.y)
        if not row_id:
            selection = self.tree.selection()
            if selection:
                self.tree.selection_remove(*selection)
            self._popup_context_menu(event, self.empty_context_menu)
            return
        self.tree.selection_set(row_id)
        if self._is_folder_iid(row_id):
            folder_states = {
                "Apri cartella": "normal",
                "Nuova sottocartella": "normal",
                "Scarica cartella…": "normal",
                "Rinomina cartella…": "normal",
                "Elimina cartella…": "normal",
                "Scarica selezionato": "disabled",
                "Rinomina nell'archivio…": "disabled",
                "Colore cartella…": "normal",
                "Colore file…": "disabled",
                "Riprendi upload incompleto": "disabled",
                "Rimuovi solo dall'indice": "disabled",
                "Elimina file da Discord…": "disabled",
            }
            for label, state in folder_states.items():
                self.context_menu.entryconfigure(self._t(label), state=state)
            self._popup_context_menu(event)
            return
        record = self.archive.get_file(row_id)
        if not record:
            return
        file_states = {
            "Apri cartella": "disabled",
            "Nuova sottocartella": "disabled",
            "Scarica cartella…": "disabled",
            "Rinomina cartella…": "disabled",
            "Elimina cartella…": "disabled",
            "Rinomina nell'archivio…": "normal",
            "Colore cartella…": "disabled",
            "Colore file…": "normal",
            "Rimuovi solo dall'indice": "normal",
        }
        for label, state in file_states.items():
            self.context_menu.entryconfigure(self._t(label), state=state)
        self.context_menu.entryconfigure(
            self._t("Scarica selezionato"),
            state="normal" if record["status"] == "complete" else "disabled",
        )
        self.context_menu.entryconfigure(
            self._t("Riprendi upload incompleto"),
            state="disabled" if record["status"] == "complete" else "normal",
        )
        self.context_menu.entryconfigure(
            self._t("Elimina file da Discord…"),
            state="normal" if record["parts"] else "disabled",
        )

        self._popup_context_menu(event)

    def _popup_context_menu(self, event: Any, menu: Any | None = None) -> None:
        selected_menu = self.context_menu if menu is None else menu
        try:
            selected_menu.tk_popup(event.x_root, event.y_root)
        finally:
            selected_menu.grab_release()

    def open_selected_folder(self) -> None:
        selection = self.tree.selection()
        if not selection or not self._is_folder_iid(selection[0]):
            return
        self.current_folder = self._folder_path_from_iid(selection[0])
        self._update_folder_path_label()
        self._refresh_views()

    def _handle_archive_return(self, _event: Any) -> str | None:
        selection = self.tree.selection()
        if not selection or not self._is_folder_iid(selection[0]):
            return None
        self.open_selected_folder()
        return "break"

    @staticmethod
    def _create_tree(
        parent: ttk.Frame,
        columns: tuple[tuple[str, str, int, bool], ...],
    ) -> ttk.Treeview:
        parent.columnconfigure(0, weight=1)
        parent.rowconfigure(0, weight=1)
        names = tuple(column[0] for column in columns)
        tree = ttk.Treeview(parent, columns=names, show="headings", selectmode="browse")
        for column, title, width, stretch in columns:
            tree.heading(column, text=title)
            tree.column(column, width=width, stretch=stretch, anchor="w")
        vertical = ttk.Scrollbar(parent, orient="vertical", command=tree.yview)
        horizontal = ttk.Scrollbar(parent, orient="horizontal", command=tree.xview)
        tree.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
        tree.grid(row=0, column=0, sticky="nsew")
        vertical.grid(row=0, column=1, sticky="ns")
        horizontal.grid(row=1, column=0, sticky="ew")
        return tree

    def _client(self) -> DiscordClient:
        return DiscordClient(self.token_var.get(), self.channel_var.get())

    def show_token_settings(self) -> None:
        dialog = Toplevel(self.root)
        dialog.title(self._t("Impostazioni bot Discord"))
        dialog.transient(self.root)
        dialog.resizable(False, False)
        token_var = StringVar(value=self.token_var.get())
        channel_var = StringVar(value=self.channel_var.get())
        ttk.Label(dialog, text=self._t("Token del bot")).grid(
            row=0, column=0, padx=12, pady=(12, 4), sticky="w"
        )
        entry = ttk.Entry(dialog, textvariable=token_var, show="•", width=56)
        entry.grid(row=1, column=0, padx=12, pady=4, sticky="ew")
        ttk.Label(dialog, text=self._t("ID del canale")).grid(
            row=2, column=0, padx=12, pady=(8, 4), sticky="w"
        )
        ttk.Entry(dialog, textvariable=channel_var, width=56).grid(
            row=3, column=0, padx=12, pady=4, sticky="ew"
        )
        channel_id = channel_var.get().strip()
        cached_channel_name = (
            self.archive.get_channel_name(channel_id) if channel_id else None
        )
        channel_status_var = StringVar(
            value=self._t(
                "Canale Discord: {name}",
                name=cached_channel_name or self._t("Non sincronizzato"),
            )
        )
        channel_info = ttk.Frame(dialog)
        channel_info.grid(row=4, column=0, padx=12, pady=(8, 2), sticky="ew")
        ttk.Label(
            channel_info,
            textvariable=channel_status_var,
        ).pack(side="left")

        def lookup_channel_name() -> None:
            try:
                client = DiscordClient(token_var.get(), channel_var.get())
            except ValueError as error:
                messagebox.showerror(
                    self._t("Impostazioni non valide"),
                    self._t(str(error)),
                    parent=dialog,
                )
                return
            lookup_button.configure(state="disabled")
            channel_status_var.set(self._t("Recupero nome canale…"))

            def worker() -> None:
                name, error = self._cache_channel_name(client, refresh=True)
                self.events.put(
                    (
                        "channel_name_lookup_done",
                        (dialog, client.channel_id, name, error, channel_status_var, lookup_button),
                    )
                )

            threading.Thread(target=worker, daemon=True).start()

        lookup_button = ttk.Button(
            channel_info,
            text=self._t("Aggiorna nome canale"),
            command=lookup_channel_name,
        )
        lookup_button.pack(side="right", padx=(12, 0))
        ttk.Label(
            dialog,
            text=self._t(
                "Totale caricato su Discord (indice locale): {size}",
                size=self._format_size(self.archive.get_uploaded_bytes()),
            ),
        ).grid(row=5, column=0, padx=12, pady=2, sticky="w")
        ttk.Label(
            dialog,
            text=self._t("La stima si basa sulle parti presenti nell'indice locale."),
        ).grid(row=6, column=0, padx=12, pady=(0, 4), sticky="w")

        def save_settings() -> None:
            try:
                client = DiscordClient(token_var.get(), channel_var.get())
                self.settings_store.save(client.token, client.channel_id)
            except (OSError, RuntimeError, ValueError) as error:
                messagebox.showerror(
                    self._t("Impostazioni non salvate"),
                    self._t(str(error)),
                    parent=dialog,
                )
                return
            self.token_var.set(client.token)
            self.channel_var.set(client.channel_id)
            self.channel_name = self.archive.get_channel_name(client.channel_id)
            self._set_status(
                self._t("Impostazioni Discord salvate per questo account Windows.")
            )
            self._refresh_views()
            dialog.destroy()

        controls = ttk.Frame(dialog)
        controls.grid(row=7, column=0, padx=12, pady=(8, 12), sticky="ew")
        ttk.Label(
            controls,
            text=self._t("Il token sarà cifrato per il tuo account Windows."),
        ).pack(side="left")
        ttk.Button(controls, text=self._t("Annulla"), command=dialog.destroy).pack(
            side="right", padx=(6, 0)
        )
        ttk.Button(controls, text=self._t("Salva impostazioni"), command=save_settings).pack(
            side="right"
        )
        dialog.grab_set()
        entry.focus_set()
        if token_var.get().strip() and channel_id and not cached_channel_name:
            lookup_channel_name()

    def rename_selected(self) -> None:
        if self.busy:
            return
        selection = self.tree.selection()
        if not selection:
            messagebox.showinfo("Lollipop", self._t("Seleziona un file dall'archivio."))
            return
        record = self.archive.get_file(selection[0])
        if not record:
            return
        current_name = record.get("display_name") or record["name"]
        new_name = simpledialog.askstring(
            self._t("Rinomina nell'archivio"),
            self._t("Nuovo nome file:"),
            initialvalue=current_name,
            parent=self.root,
        )
        if new_name is None:
            return
        new_name = new_name.strip()
        invalid_characters = '<>:"/\\|?*'
        if (
            not new_name
            or new_name in {".", ".."}
            or any(character in invalid_characters or ord(character) < 32 for character in new_name)
            or new_name.endswith((".", " "))
        ):
            messagebox.showerror(
                self._t("Nome non valido"),
                self._t("Inserisci un nome file valido senza percorso o caratteri riservati."),
            )
            return
        self.archive.rename_file(record["id"], new_name)
        self._refresh_views()
        self._set_status(self._t("Nome aggiornato nell'indice locale."))

    def create_folder(self, parent: str | None = None) -> None:
        if self.busy:
            return
        parent_path = self.current_folder if parent is None else parent
        name = simpledialog.askstring(
            self._t("Nuova cartella"),
            self._t("Nome della nuova cartella:"),
            parent=self.root,
        )
        if name is None:
            return
        try:
            self.archive.create_folder(name, parent_path)
        except (ValueError, RuntimeError) as error:
            messagebox.showerror(self._t("Cartella non valida"), self._t(str(error)))
            return
        self._refresh_views()
        self._set_status(self._t("Cartella creata."))

    def create_subfolder_selected(self) -> None:
        selection = self.tree.selection()
        if not selection or not self._is_folder_iid(selection[0]):
            self.create_folder()
            return
        self.create_folder(self._folder_path_from_iid(selection[0]))

    def rename_selected_folder(self) -> None:
        if self.busy:
            return
        selection = self.tree.selection()
        if not selection or not self._is_folder_iid(selection[0]):
            messagebox.showinfo("Lollipop", self._t("Seleziona una cartella."))
            return
        folder_path = self._folder_path_from_iid(selection[0])
        current_name = folder_path.rsplit("/", 1)[-1]
        new_name = simpledialog.askstring(
            self._t("Rinomina cartella"),
            self._t("Nuovo nome cartella:"),
            initialvalue=current_name,
            parent=self.root,
        )
        if new_name is None:
            return
        try:
            new_path = self.archive.rename_folder(folder_path, new_name)
        except (ValueError, RuntimeError) as error:
            messagebox.showerror(
                self._t("Cartella non valida"),
                self._t(str(error)),
            )
            return
        if self.current_folder == folder_path:
            self.current_folder = new_path
        elif self.current_folder.startswith(f"{folder_path}/"):
            self.current_folder = new_path + self.current_folder[len(folder_path):]
        self._update_folder_path_label()
        self._refresh_views()
        self._set_status(self._t("Cartella rinominata."))

    def delete_selected_folder(self) -> None:
        if self.busy:
            return
        selection = self.tree.selection()
        if not selection or not self._is_folder_iid(selection[0]):
            messagebox.showinfo("Lollipop", self._t("Seleziona una cartella."))
            return
        folder_path = self._folder_path_from_iid(selection[0])
        folder_name = folder_path.rsplit("/", 1)[-1]
        if not messagebox.askyesno(
            self._t("Elimina cartella"),
            self._t(
                "Eliminare la cartella '{name}'? I file saranno spostati nella "
                "cartella superiore e le sottocartelle manterranno la loro "
                "struttura. Gli allegati Discord non saranno eliminati.",
                name=folder_name,
            ),
        ):
            return
        try:
            self.archive.delete_folder_keep_contents(folder_path)
        except (ValueError, RuntimeError) as error:
            messagebox.showerror(
                self._t("Eliminazione cartella non riuscita"),
                self._t(str(error)),
            )
            return
        self._refresh_views()
        self._set_status(
            self._t("Cartella eliminata; contenuti spostati nella cartella superiore.")
        )

    def navigate_up(self) -> None:
        if not self.current_folder:
            return
        self.current_folder = self.current_folder.rsplit("/", 1)[0] if "/" in self.current_folder else ""
        self._update_folder_path_label()
        self._refresh_views()

    def _update_folder_path_label(self) -> None:
        segments = [self._t("Archivio")]
        if self.current_folder:
            segments.extend(self.current_folder.split("/"))
        self.folder_path_var.set(" / ".join(segments))
        if hasattr(self, "up_folder_button"):
            self.up_folder_button.configure(
                state="normal" if self.current_folder else "disabled"
            )

    def _open_archive_item(self, event: Any) -> None:
        row_id = self.tree.identify_row(event.y)
        if not row_id:
            return
        self.tree.selection_set(row_id)
        if self._is_folder_iid(row_id):
            self.current_folder = self._folder_path_from_iid(row_id)
            self._update_folder_path_label()
            self._refresh_views()
            return
        self.download_selected()

    def _begin_archive_drag(self, event: Any) -> None:
        row_id = self.tree.identify_row(event.y)
        self.drag_source_id = row_id or None
        self.drag_origin = (event.x, event.y) if row_id else None
        self.drag_moved = False

    def _track_archive_drag(self, event: Any) -> None:
        if self.drag_origin is None:
            return
        origin_x, origin_y = self.drag_origin
        if (
            (event.x - origin_x) ** 2 + (event.y - origin_y) ** 2
            >= self.DRAG_THRESHOLD ** 2
        ):
            self.drag_moved = True
            self.tree.configure(cursor="fleur")

    def _finish_archive_drag(self, event: Any) -> None:
        source_id = self.drag_source_id
        should_move = self.drag_moved
        self.drag_source_id = None
        self.drag_origin = None
        self.drag_moved = False
        self.tree.configure(cursor="")
        if not source_id or not should_move or self.busy:
            return

        target_id = self.tree.identify_row(event.y)
        if not target_id or not self._is_folder_iid(target_id) or source_id == target_id:
            return
        destination = self._folder_path_from_iid(target_id)
        try:
            if self._is_folder_iid(source_id):
                source = self._folder_path_from_iid(source_id)
                source_parent = source.rsplit("/", 1)[0] if "/" in source else ""
                if (
                    destination == source_parent
                    or destination == source
                    or destination.startswith(f"{source}/")
                ):
                    return
                self.archive.move_folder(source, destination)
                self._set_status(self._t("Cartella spostata nella cartella di destinazione."))
            else:
                record = self.archive.get_file(source_id)
                if record is None or record["folder"] == destination:
                    return
                self.archive.assign_file_to_folder(record["id"], destination)
                self._set_status(self._t("File spostato nella cartella."))
        except (ValueError, RuntimeError) as error:
            messagebox.showerror(
                self._t("Spostamento non riuscito"),
                self._t(str(error)),
            )
            return
        self._refresh_views()

    @classmethod
    def _is_folder_iid(cls, item_id: str) -> bool:
        return item_id.startswith(cls.FOLDER_IID_PREFIX)

    @classmethod
    def _folder_path_from_iid(cls, item_id: str) -> str:
        return item_id[len(cls.FOLDER_IID_PREFIX):]

    def color_selected_folder(self) -> None:
        if self.busy:
            return
        selection = self.tree.selection()
        if not selection or not self._is_folder_iid(selection[0]):
            messagebox.showinfo("Lollipop", self._t("Seleziona una cartella."))
            return
        folder_path = self._folder_path_from_iid(selection[0])
        folder = next(
            (
                item for item in self.archive.list_folders()
                if item["name"] == folder_path
            ),
            None,
        )
        if not folder:
            return
        selected = colorchooser.askcolor(
            color=folder["color"],
            title=self._t("Colore cartella"),
            parent=self.root,
        )[1]
        if not selected:
            return
        try:
            self.archive.set_folder_color(folder_path, selected)
        except ValueError as error:
            messagebox.showerror(self._t("Colore non valido"), self._t(str(error)))
            return
        self._refresh_views()
        self._set_status(self._t("Colore della cartella aggiornato."))

    def color_selected_file(self) -> None:
        if self.busy:
            return
        selection = self.tree.selection()
        if not selection or self._is_folder_iid(selection[0]):
            messagebox.showinfo("Lollipop", self._t("Seleziona un file."))
            return
        record = self.archive.get_file(selection[0])
        if not record:
            return
        selected = colorchooser.askcolor(
            color=record["file_color"] or "#E8F0FE",
            title=self._t("Colore file"),
            parent=self.root,
        )[1]
        if not selected:
            return
        try:
            self.archive.set_file_color(record["id"], selected)
        except ValueError as error:
            messagebox.showerror(self._t("Colore non valido"), self._t(str(error)))
            return
        self._refresh_views()
        self._set_status(self._t("Colore del file aggiornato."))

    def show_all(self) -> None:
        self.search_var.set("")
        self.letter_var.set(self._t("Tutte"))
        self.current_folder = ""
        self._update_folder_path_label()
        self._refresh_views()

    def choose_files(self) -> None:
        paths = filedialog.askopenfilenames(title=self._t("Scegli file da caricare"))
        if paths:
            self.selected_paths = [Path(path) for path in paths]
            self._update_selection_label()

    def choose_folder(self) -> None:
        folder = filedialog.askdirectory(title=self._t("Scegli una cartella"))
        if not folder:
            return
        paths = sorted(path for path in Path(folder).rglob("*") if path.is_file())
        if not paths:
            messagebox.showinfo("Lollipop", self._t("La cartella non contiene file."))
            return
        self.selected_paths = paths
        self._update_selection_label()

    def _update_selection_label(self) -> None:
        total_size = 0
        available: list[Path] = []
        unavailable: list[str] = []
        for path in self.selected_paths:
            try:
                total_size += path.stat().st_size
                available.append(path)
            except OSError as error:
                unavailable.append(f"{path.name}: {error}")
                continue
        self.selected_paths = available
        count = len(available)
        if not count:
            self.selection_var.set(self._t("Nessun file selezionato"))
            if unavailable:
                messagebox.showwarning(
                    self._t("File non disponibili"),
                    "\n".join(unavailable[:5]),
                )
            return
        self.selection_var.set(
            self._t("{count} file | {size}", count=count, size=self._format_size(total_size))
        )
        if unavailable:
            messagebox.showwarning(
                self._t("File non disponibili"),
                "\n".join(unavailable[:5]),
            )

    def start_selected_upload(self) -> None:
        if not self.selected_paths:
            messagebox.showinfo(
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
        dialog = Toplevel(self.root)
        dialog.title(self._t("Cifratura per file"))
        dialog.transient(self.root)
        dialog.geometry("760x520")
        dialog.minsize(600, 320)
        dialog.columnconfigure(0, weight=1)
        dialog.rowconfigure(1, weight=1)
        ttk.Label(
            dialog,
            text=self._t("Seleziona quali file cifrare prima dell'upload:"),
        ).grid(row=0, column=0, padx=14, pady=(12, 8), sticky="w")
        list_container = ttk.Frame(dialog)
        list_container.grid(row=1, column=0, padx=14, sticky="nsew")
        list_container.columnconfigure(0, weight=1)
        list_container.rowconfigure(0, weight=1)
        canvas = Canvas(
            list_container,
            height=330,
            bg="#FFF7FA",
            highlightthickness=0,
        )
        scrollbar = ttk.Scrollbar(
            list_container,
            orient="vertical",
            command=canvas.yview,
        )
        canvas.configure(yscrollcommand=scrollbar.set)
        canvas.grid(row=0, column=0, sticky="nsew")
        scrollbar.grid(row=0, column=1, sticky="ns")
        file_list = ttk.Frame(canvas)
        canvas_window = canvas.create_window(
            (0, 0),
            window=file_list,
            anchor="nw",
        )
        file_list.bind(
            "<Configure>",
            lambda _event: canvas.configure(scrollregion=canvas.bbox("all")),
        )
        canvas.bind(
            "<Configure>",
            lambda event: canvas.itemconfigure(canvas_window, width=event.width),
        )
        encryption_choices: list[tuple[Path, BooleanVar]] = []
        for index, path in enumerate(paths):
            choice = BooleanVar(value=False)
            encryption_choices.append((path, choice))
            ttk.Checkbutton(
                file_list,
                text=path.name,
                variable=choice,
            ).grid(
                row=index,
                column=0,
                padx=(6, 12),
                pady=3,
                sticky="w",
            )
            ttk.Label(
                file_list,
                text=str(path.parent),
                foreground="#806775",
            ).grid(row=index, column=1, padx=6, pady=3, sticky="w")
        file_list.columnconfigure(1, weight=1)

        selected_paths: list[Path] | None = None

        def finish(accepted: bool) -> None:
            nonlocal selected_paths
            if accepted:
                selected_paths = [
                    path for path, choice in encryption_choices if choice.get()
                ]
            dialog.destroy()

        controls = ttk.Frame(dialog)
        controls.grid(
            row=2,
            column=0,
            padx=14,
            pady=(10, 12),
            sticky="e",
        )
        ttk.Button(
            controls,
            text=self._t("Annulla"),
            command=lambda: finish(False),
        ).pack(side="right", padx=(6, 0))
        ttk.Button(
            controls,
            text=self._t("Continua"),
            style="Lollipop.TButton",
            command=lambda: finish(True),
        ).pack(side="right")
        dialog.grab_set()
        dialog.focus_set()
        self.root.wait_window(dialog)
        if selected_paths is None:
            return None
        if not selected_paths:
            return {}, False

        password = simpledialog.askstring(
            self._t("Password di cifratura"),
            self._t(
                "Inserisci una password di almeno 12 caratteri. "
                "Sarà usata per tutti i file selezionati."
            ),
            show="*",
            parent=self.root,
        )
        if password is None:
            return None
        if len(password) < 12:
            messagebox.showerror(
                self._t("Password non valida"),
                self._t("La password deve contenere almeno 12 caratteri."),
            )
            return None
        confirmation = simpledialog.askstring(
            self._t("Conferma password"),
            self._t("Inserisci nuovamente la password di cifratura."),
            show="*",
            parent=self.root,
        )
        if confirmation is None:
            return None
        if confirmation != password:
            messagebox.showerror(
                self._t("Password non valida"),
                self._t("Le password non coincidono."),
            )
            return None
        persist_password = messagebox.askyesno(
            self._t("Salvare la password?"),
            self._t(
                "Conservare la password protetta con DPAPI per riprendere "
                "gli upload e scaricare i file su questo account Windows?"
            ),
            default="no",
        )
        try:
            protected_password = self.settings_store.protect_secret(
                password.encode("utf-8")
            )
        except (OSError, RuntimeError) as error:
            messagebox.showerror(
                self._t("Cifratura non disponibile"),
                self._t(str(error)),
            )
            return None
        return (
            {str(path): protected_password for path in selected_paths},
            persist_password,
        )

    def _start_upload(
        self,
        paths: list[Path],
        resume_record: dict[str, Any] | None = None,
        protected_passwords: dict[str, bytes] | None = None,
        persist_passwords: bool = True,
    ) -> bool:
        try:
            client = self._client()
            tag = resume_record["tag"] if resume_record else self.tag_var.get().strip()
            if len(tag) > 128:
                raise ValueError("Il tag non può superare 128 caratteri.")
            if not paths or not all(path.is_file() for path in paths):
                raise ValueError("Uno o più file selezionati non sono più disponibili.")
            if resume_record and len(paths) != 1:
                raise ValueError("Per riprendere un upload seleziona un solo file sorgente.")
        except (OSError, ValueError) as error:
            messagebox.showerror(self._t("Impostazioni non valide"), self._t(str(error)))
            return False

        folder_path = (
            resume_record.get("folder", "")
            if resume_record
            else self.current_folder
        )
        self.upload_queue.append(
            UploadJob(
                client,
                list(paths),
                tag,
                resume_record,
                folder_path,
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
        self.upload_queue_var.set(
            self._t("Upload in coda: {count}", count=len(self.upload_queue))
        )

    def _start_next_upload(self) -> None:
        if self.busy or not self.upload_queue:
            return
        job = self.upload_queue.popleft()
        self._update_upload_queue_label()
        self.busy = True
        self.cancel_event = threading.Event()
        self.cancel_button.configure(state="normal")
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

    def resume_selected(self) -> None:
        if self.busy:
            return
        selection = self.tree.selection()
        if not selection:
            messagebox.showinfo(
                "Lollipop",
                self._t("Seleziona un file incompleto nell'archivio."),
            )
            return
        record = self.archive.get_file(selection[0])
        if not record or record["status"] == "complete":
            messagebox.showinfo(
                "Lollipop",
                self._t("Il file selezionato non è incompleto."),
            )
            return
        source_path = Path(record["source_path"]) if record.get("source_path") else None
        options: dict[str, Any] = {
            "title": self._t("Seleziona il file originale da riprendere"),
            "initialfile": record["name"],
        }
        if source_path and source_path.parent.is_dir():
            options["initialdir"] = str(source_path.parent)
        selected = filedialog.askopenfilename(**options)
        if selected:
            selected_path = Path(selected)
            protected_passwords: dict[str, bytes] = {}
            if record.get("encrypted"):
                protected = record.get("protected_password")
                if protected is None:
                    session_password = self.session_encryption_passwords.get(record["id"])
                    if session_password is None:
                        messagebox.showerror(
                            self._t("Ripresa non disponibile"),
                            self._t(
                                "La password non è salvata nell'indice locale né "
                                "disponibile in questa sessione."
                            ),
                        )
                        return
                    try:
                        protected = self.settings_store.protect_secret(session_password)
                    except (OSError, RuntimeError) as error:
                        messagebox.showerror(
                            self._t("Password non disponibile"),
                            self._t(str(error)),
                        )
                        return
                else:
                    try:
                        self.settings_store.unprotect_secret(protected)
                    except (OSError, RuntimeError) as error:
                        messagebox.showerror(
                            self._t("Password non disponibile"),
                            self._t(str(error)),
                        )
                        return
                protected_passwords[str(selected_path)] = protected
            self._start_upload(
                [selected_path],
                resume_record=record,
                protected_passwords=protected_passwords,
                persist_passwords=record.get("protected_password") is not None,
            )

    def cancel_upload(self) -> None:
        if self.cancel_event and self.busy:
            self.cancel_event.set()
            self.cancel_button.configure(state="disabled")
            self._set_status(
                self._t("Annullamento in corso; attendo la richiesta Discord corrente…")
            )

    @staticmethod
    def _hash_file(path: Path) -> str:
        digest = hashlib.sha256()
        with path.open("rb") as source:
            while True:
                block = source.read(1024 * 1024)
                if not block:
                    break
                digest.update(block)
        return digest.hexdigest()

    def _cache_channel_name(
        self,
        client: DiscordClient,
        refresh: bool = False,
    ) -> tuple[str | None, str | None]:
        try:
            if not refresh:
                cached_name = self.archive.get_channel_name(client.channel_id)
                if cached_name:
                    return cached_name, None
            channel_name = client.get_channel_name()
            self.archive.set_channel_name(client.channel_id, channel_name)
            return channel_name, None
        except Exception as error:
            return None, str(error)

    def _upload_worker(
        self,
        client: UploadClient,
        paths: list[Path],
        tag: str,
        resume_record: dict[str, Any] | None,
        cancel_event: threading.Event,
        folder_path: str = "",
        protected_passwords: dict[str, bytes] | None = None,
        persist_passwords: bool = True,
    ) -> None:
        protected_passwords = protected_passwords or {}
        try:
            total_bytes = (
                resume_record.get("remote_size", resume_record["size"])
                if resume_record
                else sum(
                    path.stat().st_size
                    + (16 if str(path) in protected_passwords else 0)
                    for path in paths
                )
            )
        except OSError as error:
            self.events.put(("upload_done", {"failures": [str(error)], "cancelled": False}))
            return

        completed_bytes = (
            sum(part["size"] for part in resume_record["parts"])
            if resume_record
            else 0
        )
        failures: list[str] = []
        cancelled = False

        for path_index, path in enumerate(paths):
            if cancel_event.is_set():
                cancelled = True
                break

            existing = resume_record if path_index == 0 else None
            file_id = existing["id"] if existing else uuid.uuid4().hex
            history_id = uuid.uuid4().hex
            history_started = False
            encrypted_temp: Path | None = None
            try:
                size = path.stat().st_size
                is_encrypted = (
                    bool(existing["encrypted"])
                    if existing
                    else str(path) in protected_passwords
                )
                protected_password = protected_passwords.get(str(path))
                if existing and is_encrypted and protected_password is None:
                    protected_password = existing.get("protected_password")
                if is_encrypted and protected_password is None:
                    raise RuntimeError("Password di cifratura non disponibile.")

                checksum = self._hash_file(path)
                if existing and (
                    size != existing["size"] or checksum != existing["sha256"]
                ):
                    raise RuntimeError(
                        "Il file selezionato non corrisponde all'originale (dimensione o SHA-256 diversi)."
                    )

                encryption_metadata: dict[str, Any] = {}
                password: bytes | None = None
                if is_encrypted:
                    assert protected_password is not None
                    password = self.settings_store.unprotect_secret(
                        protected_password
                    )
                    salt = existing.get("encryption_salt") if existing else None
                    nonce = existing.get("encryption_nonce") if existing else None
                    handle = tempfile.NamedTemporaryFile(
                        prefix="lollipop-",
                        suffix=".cipher",
                        delete=False,
                    )
                    encrypted_temp = Path(handle.name)
                    handle.close()
                    encryption_metadata = encrypt_file(
                        path,
                        encrypted_temp,
                        password,
                        salt=salt,
                        nonce=nonce,
                    )
                    if (
                        encryption_metadata["size"] != size
                        or encryption_metadata["sha256"] != checksum
                    ):
                        raise RuntimeError(
                            "Il file è cambiato durante la preparazione della cifratura."
                        )

                remote_size = (
                    int(encryption_metadata["remote_size"])
                    if is_encrypted
                    else size
                )
                if existing and (
                    remote_size
                    != int(existing.get("remote_size", existing["size"]))
                ):
                    raise RuntimeError(
                        "La dimensione cifrata del file non corrisponde all'upload originale."
                    )

                self.archive.create_upload(history_id, file_id, path.name, remote_size)
                history_started = True
                if existing:
                    total_parts = existing["total_parts"]
                    self.archive.set_source_path(file_id, str(path))
                    present_parts = {
                        part["part_index"] for part in existing["parts"]
                    }
                    missing_parts = [
                        index for index in range(1, total_parts + 1)
                        if index not in present_parts
                    ]
                else:
                    total_parts = max(1, math.ceil(remote_size / CHUNK_SIZE))
                    self.archive.create_file(
                        file_id,
                        path.name,
                        size,
                        tag,
                        checksum,
                        total_parts,
                        str(path),
                        remote_size=remote_size,
                        encrypted=is_encrypted,
                        encryption_salt=encryption_metadata.get("salt"),
                        encryption_nonce=encryption_metadata.get("nonce"),
                        protected_password=(
                            protected_password
                            if is_encrypted and persist_passwords
                            else None
                        ),
                    )
                    if is_encrypted and not persist_passwords and password is not None:
                        self.session_encryption_passwords[file_id] = password
                    if folder_path:
                        self.archive.assign_file_to_folder(file_id, folder_path)
                    missing_parts = list(range(1, total_parts + 1))

                present = self.archive.get_file(file_id)
                if present is None:
                    raise RuntimeError("Impossibile inizializzare l'indice dell'upload.")
                file_uploaded = (
                    sum(part["size"] for part in present["parts"]) if existing else 0
                )
                self.archive.update_upload_progress(history_id, file_uploaded, 0)
                self.events.put(
                    (
                        "upload_progress",
                        (
                            history_id,
                            file_uploaded,
                            remote_size,
                            completed_bytes,
                            total_bytes,
                            path.name,
                            0.0,
                        ),
                    )
                )
                last_time = time.monotonic()
                last_file_uploaded = file_uploaded

                upload_source = encrypted_temp if is_encrypted else path
                if upload_source is None:
                    raise RuntimeError("File temporaneo cifrato non disponibile.")
                with upload_source.open("rb") as source:
                    for part_index in missing_parts:
                        if cancel_event.is_set():
                            raise UploadCancelled("Upload annullato dall'utente.")
                        offset = (part_index - 1) * CHUNK_SIZE
                        source.seek(offset)
                        data = source.read(min(CHUNK_SIZE, remote_size - offset))
                        expected_size = max(0, min(CHUNK_SIZE, remote_size - offset))
                        if len(data) != expected_size:
                            raise RuntimeError("Il file sorgente è cambiato durante la lettura.")

                        metadata: dict[str, Any] = {
                            "id": file_id,
                            "name": path.name,
                            "size": size,
                            "remote_size": remote_size,
                            "sha256": checksum,
                            "tag": tag,
                            "part": part_index,
                            "parts": total_parts,
                            "encrypted": is_encrypted,
                        }
                        if is_encrypted:
                            metadata["encryption"] = CIPHER_ID
                            metadata["salt"] = base64.urlsafe_b64encode(
                                encryption_metadata["salt"]
                            ).decode("ascii").rstrip("=")
                            metadata["nonce"] = base64.urlsafe_b64encode(
                                encryption_metadata["nonce"]
                            ).decode("ascii").rstrip("=")
                        suffix = f".part{part_index:04d}of{total_parts:04d}"
                        response = client.send_part(
                            path.name + suffix, encode_marker(metadata), data
                        )
                        self.archive.add_part(
                            file_id,
                            part_index,
                            response["message_id"],
                            response["attachment_id"],
                            len(data),
                        )
                        file_uploaded += len(data)
                        completed_bytes += len(data)
                        now = time.monotonic()
                        speed = (file_uploaded - last_file_uploaded) / max(
                            now - last_time, 0.001
                        )
                        self.archive.update_upload_progress(history_id, file_uploaded, speed)
                        self.events.put(
                            (
                                "upload_progress",
                                (
                                    history_id,
                                    file_uploaded,
                                    remote_size,
                                    completed_bytes,
                                    total_bytes,
                                    path.name,
                                    speed,
                                ),
                            )
                        )
                        last_time = now
                        last_file_uploaded = file_uploaded

                if self._hash_file(path) != checksum:
                    raise RuntimeError(
                        "Il file è cambiato durante l'upload; la verifica SHA-256 non coincide."
                    )
                self.archive.complete_file(file_id)
                self.archive.finish_upload(history_id, "complete")
            except UploadCancelled as error:
                if self.archive.get_file(file_id) is not None:
                    self.archive.fail_file(file_id, str(error))
                if history_started:
                    self.archive.finish_upload(history_id, "cancelled", str(error))
                failures.append(f"{path.name}: {error}")
                cancelled = True
                break
            except Exception as error:
                if self.archive.get_file(file_id) is not None:
                    self.archive.fail_file(file_id, str(error))
                if history_started:
                    self.archive.finish_upload(history_id, "failed", str(error))
                failures.append(f"{path.name}: {error}")
            finally:
                if encrypted_temp is not None:
                    encrypted_temp.unlink(missing_ok=True)

        self.events.put(("upload_done", {"failures": failures, "cancelled": cancelled}))

    def sync_archive(self) -> None:
        if self.busy:
            return
        try:
            client = self._client()
        except ValueError as error:
            messagebox.showerror(self._t("Impostazioni non valide"), self._t(str(error)))
            return
        self.busy = True
        self._reset_progress(indeterminate=True)
        self._set_status(self._t("Sincronizzazione del canale Discord…"))
        threading.Thread(target=self._sync_worker, args=(client,), daemon=True).start()

    def _sync_worker(self, client: DiscordClient) -> None:
        records: list[dict[str, Any]] = []

        def report_page(page: int, count: int) -> None:
            self.events.put(
                ("status", self._t("Sincronizzazione: pagina {page}, {count} messaggi",
                                   page=page, count=count))
            )

        try:
            channel_name, channel_name_error = self._cache_channel_name(
                client,
                refresh=True,
            )
            bot_user_id = client.get_bot_user_id()
            for message in client.iter_messages(on_page=report_page):
                author = message.get("author", {})
                if not isinstance(author, dict) or str(author.get("id")) != bot_user_id:
                    continue
                record = message_to_archive_part(message)
                if record:
                    records.append(record)
            result = self.archive.sync_from_discord(records)
            self.events.put(("sync_done", (result, channel_name, channel_name_error)))
        except Exception as error:
            self.events.put(("sync_error", str(error)))

    def download_selected(self) -> None:
        if self.busy:
            return
        selection = self.tree.selection()
        if not selection:
            messagebox.showinfo("Lollipop", self._t("Seleziona un file dall'archivio."))
            return
        record = self.archive.get_file(selection[0])
        if not record or record["status"] != "complete":
            messagebox.showerror(
                self._t("Download non disponibile"),
                self._t("Il file non è completo nell'archivio."),
            )
            return
        display_name = record.get("display_name") or record["name"]
        destination = filedialog.asksaveasfilename(
            title=self._t("Salva file"),
            initialfile=display_name,
            confirmoverwrite=True,
        )
        if not destination:
            return
        try:
            client = self._client()
            if len(record["parts"]) != record["total_parts"]:
                raise RuntimeError("Indice incompleto: manca una o più parti del file.")
        except (OSError, ValueError, RuntimeError) as error:
            messagebox.showerror(self._t("Download non disponibile"), self._t(str(error)))
            return
        password: tuple[bytes, bytes | None] | None = None
        if record.get("encrypted"):
            password = self._resolve_download_password(record)
            if password is None:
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

    def download_selected_folder(self) -> None:
        if self.busy:
            return
        selection = self.tree.selection()
        if not selection or not self._is_folder_iid(selection[0]):
            messagebox.showinfo(
                "Lollipop",
                self._t("Seleziona una cartella dell'archivio."),
            )
            return
        folder_path = self._folder_path_from_iid(selection[0])
        folder_name = folder_path.rsplit("/", 1)[-1]
        if not self._valid_export_component(folder_name):
            messagebox.showerror(
                self._t("Download cartella non disponibile"),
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
                messagebox.showerror(
                    self._t("Download cartella non disponibile"),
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
                messagebox.showerror(
                    self._t("Download cartella non disponibile"),
                    self._t("Un file della cartella non è più presente nell'indice."),
                )
                return
            part_indexes = {part["part_index"] for part in record["parts"]}
            required_indexes = set(range(1, record["total_parts"] + 1))
            if record["status"] != "complete" or part_indexes != required_indexes:
                incomplete_names.append(record.get("display_name") or record["name"])
            records.append(record)

        if incomplete_names:
            messagebox.showerror(
                self._t("Download cartella non disponibile"),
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
                messagebox.showerror(
                    self._t("Download cartella non disponibile"),
                    self._t("Un file non appartiene alla cartella selezionata."),
                )
                return

            directory_parts = relative_directory.split("/") if relative_directory else []
            filename = record.get("display_name") or record["name"]
            if (
                any(not self._valid_export_component(part) for part in directory_parts)
                or not self._valid_export_component(filename)
            ):
                messagebox.showerror(
                    self._t("Download cartella non disponibile"),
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
                messagebox.showerror(
                    self._t("Download cartella non disponibile"),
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
            messagebox.showerror(self._t("Impostazioni non valide"), self._t(str(error)))
            return
        passwords: dict[str, tuple[bytes, bytes | None]] = {}
        for record in records:
            if not record.get("encrypted"):
                continue
            password = self._resolve_download_password(record)
            if password is None:
                return
            passwords[record["id"]] = password

        parent_directory = filedialog.askdirectory(
            title=self._t("Seleziona la destinazione della cartella"),
            mustexist=True,
        )
        if not parent_directory:
            return
        destination = Path(parent_directory) / folder_name
        if destination.exists():
            messagebox.showerror(
                self._t("Download cartella non disponibile"),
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
                messagebox.showwarning(
                    self._t("Password non disponibile"),
                    self._t(
                        "La password salvata non è leggibile; inseriscila "
                        "manualmente. Dettagli: {error}",
                        error=self._translate_detail(str(error)),
                    ),
                )
        session_password = self.session_encryption_passwords.get(record["id"])
        if session_password is not None:
            return session_password, None

        password = simpledialog.askstring(
            self._t("Password di cifratura"),
            self._t("Inserisci la password usata per cifrare questo file."),
            show="*",
            parent=self.root,
        )
        if password is None:
            return None
        if not password:
            messagebox.showerror(
                self._t("Password non valida"),
                self._t("La password non può essere vuota."),
            )
            return None
        protected_password: bytes | None = None
        if messagebox.askyesno(
            self._t("Salvare la password?"),
            self._t(
                "Proteggere la password con DPAPI per questo account Windows?"
            ),
        ):
            try:
                protected_password = self.settings_store.protect_secret(
                    password.encode("utf-8")
                )
            except (OSError, RuntimeError) as error:
                messagebox.showerror(
                    self._t("Password non disponibile"),
                    self._t(str(error)),
                )
                return None
        return password.encode("utf-8"), protected_password

    def _download_worker(
        self,
        client: DownloadClient,
        record: dict[str, Any],
        destination: Path,
        password: bytes | None = None,
        protected_password_to_save: bytes | None = None,
    ) -> None:
        try:
            self._download_record(
                client,
                record,
                destination,
                password=password,
                protected_password_to_save=protected_password_to_save,
            )
            self.events.put(("download_done", str(destination)))
        except Exception as error:
            self.events.put(("error", str(error)))

    def _download_folder_worker(
        self,
        client: DownloadClient | None,
        files: list[tuple[dict[str, Any], Path]],
        folders: list[Path],
        destination: Path,
        total_bytes: int,
        passwords: dict[str, tuple[bytes, bytes | None]] | None = None,
    ) -> None:
        passwords = passwords or {}
        staging = destination.with_name(f".{destination.name}.{uuid.uuid4().hex}.tmp")
        staging_created = False
        try:
            if destination.exists():
                raise FileExistsError(
                    self._t("La cartella di destinazione esiste già: {path}", path=destination)
                )
            staging.mkdir()
            staging_created = True
            for folder in folders:
                (staging / folder).mkdir(parents=True, exist_ok=True)

            downloaded_bytes = 0
            for record, relative_path in files:
                if client is None:
                    raise RuntimeError("Il client Discord non è disponibile.")
                (staging / relative_path).parent.mkdir(parents=True, exist_ok=True)
                relative_name = relative_path.as_posix()
                self.events.put(
                    ("status", self._t("Download cartella: {name}", name=relative_name))
                )

                def report_progress(
                    current: int,
                    completed_before: int = downloaded_bytes,
                    current_name: str = relative_name,
                ) -> None:
                    self.events.put(
                        (
                            "folder_download_progress",
                            (completed_before + current, total_bytes, current_name),
                        )
                    )

                self._download_record(
                    client,
                    record,
                    staging / relative_path,
                    report_progress,
                    password=passwords.get(record.get("id", ""), (None, None))[0],
                    protected_password_to_save=passwords.get(
                        record.get("id", ""), (None, None)
                    )[1],
                )
                downloaded_bytes += record["size"]

            if destination.exists():
                raise FileExistsError(
                    self._t("La cartella di destinazione esiste già: {path}", path=destination)
                )
            os.rename(staging, destination)
            self.events.put(("folder_download_done", str(destination)))
        except Exception as error:
            try:
                if staging_created and staging.exists():
                    shutil.rmtree(staging)
            except OSError as cleanup_error:
                cleanup_detail = self._t(
                    "Errore durante la pulizia temporanea: {error}",
                    error=cleanup_error,
                )
                error = RuntimeError(f"{error}\n{cleanup_detail}")
            self.events.put(("folder_download_error", str(error)))

    def _download_record(
        self,
        client: DownloadClient,
        record: dict[str, Any],
        destination: Path,
        progress_callback: Callable[[int], None] | None = None,
        password: bytes | None = None,
        protected_password_to_save: bytes | None = None,
    ) -> None:
        temporary = destination.with_name(f".{destination.name}.{uuid.uuid4().hex}.tmp")
        part_path = temporary.with_name(temporary.name + ".part")
        plaintext_temporary = temporary.with_name(temporary.name + ".plain")
        digest = hashlib.sha256()
        downloaded_total = 0
        encrypted = bool(record.get("encrypted", False))
        try:
            with temporary.open("wb") as output:
                for part in record["parts"]:
                    message = client.get_message(part["message_id"])
                    attachment = next(
                        (
                            item
                            for item in message.get("attachments", [])
                            if str(item.get("id")) == part["attachment_id"]
                        ),
                        None,
                    )
                    if attachment is None:
                        raise RuntimeError(
                            f"Allegato della parte {part['part_index']} non trovato su Discord."
                        )
                    self.events.put(
                        (
                            "status",
                            self._t(
                                "Download parte {part}/{total}",
                                part=part["part_index"],
                                total=record["total_parts"],
                            ),
                        )
                    )
                    self._download_part(client, attachment["url"], part_path, digest)
                    actual_size = part_path.stat().st_size
                    if actual_size != part["size"] or actual_size != int(attachment["size"]):
                        part_path.unlink(missing_ok=True)
                        raise RuntimeError(f"Dimensione errata per la parte {part['part_index']}.")
                    with part_path.open("rb") as part_file:
                        while True:
                            block = part_file.read(1024 * 1024)
                            if not block:
                                break
                            output.write(block)
                    downloaded_total += actual_size
                    part_path.unlink()
                    progress_size = min(downloaded_total, record["size"])
                    if progress_callback:
                        progress_callback(progress_size)
                    else:
                        self.events.put(
                            ("progress", (progress_size, record["size"], record["name"]))
                        )
            remote_size = record.get("remote_size", record["size"])
            if downloaded_total != remote_size:
                raise RuntimeError("La dimensione del file ricomposto non coincide.")

            if encrypted:
                if password is None:
                    raise RuntimeError("Password di cifratura non disponibile.")
                encryption_salt = record.get("encryption_salt")
                encryption_nonce = record.get("encryption_nonce")
                if encryption_salt is None or encryption_nonce is None:
                    raise RuntimeError("Metadati di cifratura non validi.")
                decrypted = decrypt_file(
                    temporary,
                    plaintext_temporary,
                    password,
                    encryption_salt,
                    encryption_nonce,
                )
                if decrypted["size"] != record["size"]:
                    raise RuntimeError("La dimensione del file ricomposto non coincide.")
                if decrypted["sha256"] != record["sha256"]:
                    raise RuntimeError(
                        "Verifica SHA-256 fallita: il file ricomposto non è integro."
                    )
                if protected_password_to_save is not None:
                    self.archive.set_encryption_password(
                        record["id"],
                        protected_password_to_save,
                    )
                os.replace(plaintext_temporary, destination)
            else:
                if downloaded_total != record["size"]:
                    raise RuntimeError("La dimensione del file ricomposto non coincide.")
                if digest.hexdigest() != record["sha256"]:
                    raise RuntimeError(
                        "Verifica SHA-256 fallita: il file ricomposto non è integro."
                    )
                os.replace(temporary, destination)
        except Exception:
            temporary.unlink(missing_ok=True)
            part_path.unlink(missing_ok=True)
            plaintext_temporary.unlink(missing_ok=True)
            raise
        temporary.unlink(missing_ok=True)

    @staticmethod
    def _download_part(
        client: DiscordClient,
        url: str,
        destination: Path,
        digest: Any,
    ) -> None:
        count = client.download_attachment(url, destination)
        with destination.open("rb") as part_file:
            while True:
                block = part_file.read(1024 * 1024)
                if not block:
                    break
                digest.update(block)
        if count != destination.stat().st_size:
            raise RuntimeError("Download della parte incompleto.")

    def remove_selected_index(self) -> None:
        if self.busy:
            return
        selection = self.tree.selection()
        if not selection:
            messagebox.showinfo("Lollipop", self._t("Seleziona un elemento dall'archivio."))
            return
        record = self.archive.get_file(selection[0])
        if not record:
            return
        if not messagebox.askyesno(
            self._t("Rimuovi indice"),
            self._t(
                "Rimuovere '{name}' solo dall'indice locale?\n"
                "Gli allegati su Discord non verranno eliminati.",
                name=record["name"],
            ),
        ):
            return
        self.archive.remove_file(record["id"])
        self.session_encryption_passwords.pop(record["id"], None)
        self._refresh_views()
        self._set_status(self._t("Elemento rimosso dall'indice locale."))

    def clear_index(self) -> None:
        if self.busy:
            return
        if not self.archive.list_files():
            return
        if not messagebox.askyesno(
            self._t("Svuota indice"),
            self._t(
                "Rimuovere tutti gli elementi solo dall'indice locale? "
                "I file su Discord resteranno intatti."
            ),
        ):
            return
        self.archive.clear_files()
        self.session_encryption_passwords.clear()
        self._refresh_views()
        self._set_status(self._t("Indice locale svuotato."))

    def delete_selected_from_discord(self) -> None:
        if self.busy:
            return
        selection = self.tree.selection()
        if not selection:
            messagebox.showinfo("Lollipop", self._t("Seleziona un file dall'archivio."))
            return
        record = self.archive.get_file(selection[0])
        if not record:
            return
        if not record["parts"]:
            messagebox.showerror(
                self._t("Impossibile eliminare"),
                self._t(
                    "Non ci sono messaggi Discord indicizzati per questo file. "
                    "Sincronizza l'archivio prima di tentare l'eliminazione remota."
                ),
            )
            return
        if not messagebox.askyesno(
            self._t("Elimina da Discord"),
            self._t(
                "Eliminare '{name}' e le sue {parts} parti dal canale Discord?\n"
                "Questa operazione non si può annullare.",
                name=record["name"],
                parts=len(record["parts"]),
            ),
        ):
            return
        try:
            client = self._client()
        except ValueError as error:
            messagebox.showerror(self._t("Impostazioni non valide"), self._t(str(error)))
            return
        self.busy = True
        self._set_status(self._t("Eliminazione da Discord: {name}", name=record["name"]))
        threading.Thread(
            target=self._delete_remote_worker,
            args=(client, record),
            daemon=True,
        ).start()

    def _delete_remote_worker(
        self,
        client: DiscordClient,
        record: dict[str, Any],
    ) -> None:
        try:
            for part in record["parts"]:
                client.delete_message(part["message_id"])
            self.archive.remove_file(record["id"])
            self.session_encryption_passwords.pop(record["id"], None)
            self.events.put(("delete_done", record["name"]))
        except Exception as error:
            self.events.put(("delete_error", str(error)))

    def remove_selected_history(self) -> None:
        if self.busy:
            return
        selection = self.history_tree.selection()
        if not selection:
            messagebox.showinfo("Lollipop", self._t("Seleziona un elemento dalla cronologia."))
            return
        if messagebox.askyesno(
            self._t("Cronologia upload"),
            self._t("Eliminare la voce selezionata?"),
        ):
            self.archive.remove_upload_history(selection[0])
            self.refresh_history()

    def clear_history(self) -> None:
        if self.busy:
            return
        if not self.archive.list_upload_history():
            return
        if messagebox.askyesno(
            self._t("Cronologia upload"),
            self._t("Svuotare tutta la cronologia upload?"),
        ):
            self.archive.clear_upload_history()
            self.refresh_history()

    def refresh_archive(self) -> None:
        for item in self.tree.get_children():
            self.tree.delete(item)
        records = self.archive.list_files(self.search_var.get(), self.current_folder)
        for folder in self.archive.list_folders():
            self.tree.tag_configure(
                self._folder_tag(folder["color"]),
                background=folder["color"],
            )
        for folder in self.archive.list_child_folders(self.current_folder):
            self.tree.insert(
                "",
                END,
                iid=f"{self.FOLDER_IID_PREFIX}{folder['path']}",
                values=(
                    "—",
                    self._t("Cartella"),
                    "—",
                    folder["name"],
                    folder["path"],
                    self._format_size(folder["size"]),
                    "—",
                    "—",
                    "—",
                ),
                tags=(self._folder_tag(folder["color"]),),
            )
        letter = self.letter_var.get()
        if letter != self._t("Tutte"):
            records = [
                record for record in records
                if record["name"] and record["name"][0].upper() == letter
            ]
        for record in records:
            message = record["first_message_id"] or "—"
            if record["total_parts"] > 1 and record["first_message_id"]:
                message += f" (+{record['total_parts'] - 1})"
            is_complete = record["status"] == "complete"
            tags: list[str] = []
            if record["file_color"]:
                self.tree.tag_configure(
                    self._folder_tag(record["file_color"]),
                    background=record["file_color"],
                )
                tags.append(self._folder_tag(record["file_color"]))
            if not is_complete:
                tags.append("incomplete")
            self.tree.insert(
                "",
                END,
                iid=record["id"],
                values=(
                    self.channel_name or self._t("Non sincronizzato"),
                    self._t("File cifrato") if record["encrypted"] else self._t("File"),
                    record["row_number"],
                    record["name"],
                    record["source_path"] or "Discord",
                    self._format_size(record["size"]),
                    Path(record["name"]).suffix or "—",
                    record["tag"],
                    message,
                ),
                tags=tuple(tags),
            )

    @staticmethod
    def _folder_tag(color: str) -> str:
        return f"folder_{color.lstrip('#').upper()}"

    def refresh_history(self) -> None:
        for item in self.history_tree.get_children():
            self.history_tree.delete(item)
        labels = {
            "uploading": "In corso",
            "complete": "Completato",
            "failed": "Errore",
            "cancelled": "Annullato",
            "interrupted": "Interrotto",
        }
        for record in self.archive.list_upload_history(self.search_var.get()):
            speed = (
                self._format_speed(record["speed_bps"])
                if record["speed_bps"] > 0 else "—"
            )
            self.history_tree.insert(
                "",
                END,
                iid=record["id"],
                values=(
                    record["name"],
                    f"{self._format_size(record['uploaded_bytes'])} / "
                    f"{self._format_size(record['total_bytes'])}",
                    self._t(labels.get(record["status"], record["status"])),
                    record["started_at"],
                    speed,
                    self._translate_detail(record["error"] or ""),
                ),
            )

    def _refresh_views(self) -> None:
        self.refresh_archive()
        self.refresh_history()

    def _reset_progress(self, indeterminate: bool = False) -> None:
        self.batch_progress.stop()
        mode = "indeterminate" if indeterminate else "determinate"
        self.batch_progress.configure(mode=mode)
        self.batch_progress["value"] = 0
        self.current_file_var.set(self._t("File corrente: —"))
        self.batch_var.set(self._t("Batch: —"))
        self.speed_var.set(self._t("Velocità: —"))
        self.eta_var.set(self._t("ETA: —"))
        if indeterminate:
            self.batch_progress.start(12)

    @staticmethod
    def _format_size(size: int | float) -> str:
        amount = float(size)
        for unit in ("B", "KB", "MB", "GB", "TB"):
            if amount < 1024 or unit == "TB":
                return f"{amount:.1f} {unit}" if unit != "B" else f"{int(amount)} B"
            amount /= 1024
        return f"{size} B"

    @classmethod
    def _format_speed(cls, speed: float) -> str:
        return f"{cls._format_size(speed)}/s"

    @staticmethod
    def _format_eta(seconds: float) -> str:
        if seconds < 0 or seconds == float("inf"):
            return "—"
        seconds = int(seconds)
        minutes, seconds = divmod(seconds, 60)
        hours, minutes = divmod(minutes, 60)
        if hours:
            return f"{hours}h {minutes}m"
        if minutes:
            return f"{minutes}m {seconds}s"
        return f"{seconds}s"

    def _set_status(self, message: str) -> None:
        self.status_var.set(message)

    def _finish_operation(self) -> None:
        self.busy = False
        self.cancel_event = None
        self.cancel_button.configure(state="disabled")
        self.batch_progress.stop()
        self.batch_progress.configure(mode="determinate")

    def _poll_events(self) -> None:
        try:
            while True:
                event, payload = self.events.get_nowait()
                if event == "status":
                    self._set_status(payload)
                elif event == "channel_name_lookup_done":
                    dialog, channel_id, name, error, status_var, lookup_button = payload
                    dialog_open = dialog.winfo_exists()
                    if dialog_open:
                        lookup_button.configure(state="normal")
                        status_var.set(
                            self._t(
                                "Canale Discord: {name}",
                                name=name or self._t("Non sincronizzato"),
                            )
                        )
                    if name and channel_id == self.channel_var.get():
                        self.channel_name = name
                        self.refresh_archive()
                    if error:
                        error_message = self._translate_detail(error)
                        self._set_status(
                            self._t(
                                "Nome canale non disponibile: {error}",
                                error=error_message,
                            )
                        )
                        if dialog_open:
                            messagebox.showerror(
                                self._t("Nome canale non disponibile"),
                                error_message,
                                parent=dialog,
                            )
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
                    self.current_file_var.set(
                        self._t(
                            "File corrente: {name} — {current} / {total}",
                            name=name,
                            current=self._format_size(file_current),
                            total=self._format_size(file_total),
                        )
                    )
                    self.batch_var.set(
                        self._t(
                            "Batch: {current} / {total}",
                            current=self._format_size(batch_current),
                            total=self._format_size(batch_total),
                        )
                    )
                    self.batch_progress["value"] = (
                        100 if batch_total == 0 else min(100, batch_current * 100 / batch_total)
                    )
                    self.speed_var.set(
                        self._t("Velocità: {speed}", speed=self._format_speed(speed))
                    )
                    remaining = max(0, batch_total - batch_current)
                    self.eta_var.set(
                        self._t(
                            "ETA: {eta}",
                            eta=self._format_eta(remaining / speed) if speed > 0 else "—",
                        )
                    )
                    self.refresh_history()
                elif event == "progress":
                    current, total, name = payload
                    percent = 100 if total == 0 else min(100, current * 100 / total)
                    self.current_file_var.set(
                        self._t(
                            "File corrente: {name} — {current} / {total}",
                            name=name,
                            current=self._format_size(current),
                            total=self._format_size(total),
                        )
                    )
                    self.batch_var.set(
                        self._t(
                            "Batch: {current} / {total}",
                            current=self._format_size(current),
                            total=self._format_size(total),
                        )
                    )
                    self.batch_progress["value"] = percent
                elif event == "folder_download_progress":
                    current, total, name = payload
                    percent = 100 if total == 0 else min(100, current * 100 / total)
                    self.current_file_var.set(
                        self._t(
                            "File corrente: {name} — {current} / {total}",
                            name=name,
                            current=self._format_size(current),
                            total=self._format_size(total),
                        )
                    )
                    self.batch_var.set(
                        self._t(
                            "Batch: {current} / {total}",
                            current=self._format_size(current),
                            total=self._format_size(total),
                        )
                    )
                    self.batch_progress["value"] = percent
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
                        messagebox.showinfo(
                            self._t("Upload annullato"),
                            self._t("Se un file è incompleto, puoi riprenderlo dall'archivio.")
                            + (f"\n\n{details}" if details else ""),
                        )
                    elif failures:
                        self._set_status(
                            self._t("Upload terminato con {count} errore/i.", count=len(failures))
                        )
                        messagebox.showerror(
                            self._t("Upload terminato"),
                            "\n".join(
                                self._translate_detail(item) for item in failures[:10]
                            ),
                        )
                    else:
                        self.batch_progress["value"] = 100
                        if self.upload_queue:
                            self._set_status(
                                self._t(
                                    "Upload completato; batch in coda: {count}.",
                                    count=len(self.upload_queue),
                                )
                            )
                        else:
                            self._set_status(self._t("Upload completato."))
                            messagebox.showinfo("Lollipop", self._t("Upload completato"))
                    self._start_next_upload()
                elif event == "sync_done":
                    self._finish_operation()
                    (complete, incomplete), channel_name, channel_name_error = payload
                    if channel_name is not None:
                        self.channel_name = channel_name
                    self._refresh_views()
                    self.batch_progress["value"] = 100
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
                    messagebox.showinfo("Lollipop", self.status_var.get())
                    self._start_next_upload()
                elif event == "sync_error":
                    self._finish_operation()
                    self._set_status(
                        self._t("Sincronizzazione non riuscita: {error}", error=payload)
                    )
                    messagebox.showerror(
                        self._t("Sincronizzazione non riuscita"),
                        self._translate_detail(payload),
                    )
                    self._start_next_upload()
                elif event == "download_done":
                    self._finish_operation()
                    self.batch_progress["value"] = 100
                    self._set_status(self._t("Download completato e verificato."))
                    messagebox.showinfo(
                        "Lollipop",
                        self._t("File salvato e verificato:\n{path}", path=payload),
                    )
                    self._start_next_upload()
                elif event == "folder_download_done":
                    self._finish_operation()
                    self.batch_progress["value"] = 100
                    self._set_status(
                        self._t("Cartella scaricata e verificata: {path}", path=payload)
                    )
                    messagebox.showinfo(
                        self._t("Download cartella completato"),
                        self._t("Cartella salvata e verificata:\n{path}", path=payload),
                    )
                    self._start_next_upload()
                elif event == "folder_download_error":
                    self._finish_operation()
                    self._set_status(
                        self._t("Download cartella non riuscito: {error}", error=payload)
                    )
                    messagebox.showerror(
                        self._t("Download cartella non riuscito"),
                        self._translate_detail(payload),
                    )
                    self._start_next_upload()
                elif event == "delete_done":
                    self._finish_operation()
                    self._refresh_views()
                    self._set_status(self._t("File eliminato da Discord: {name}", name=payload))
                    messagebox.showinfo(
                        "Lollipop",
                        self._t("Eliminato da Discord:\n{name}", name=payload),
                    )
                    self._start_next_upload()
                elif event == "delete_error":
                    self._finish_operation()
                    self._set_status(
                        self._t("Eliminazione non riuscita: {error}", error=payload)
                    )
                    messagebox.showerror(
                        self._t("Eliminazione non riuscita"),
                        self._t(
                            "{error}\n\nL'indice locale è stato conservato. "
                            "Usa Aggiorna archivio per riallinearlo.",
                            error=payload,
                        ),
                    )
                    self._start_next_upload()
                elif event == "error":
                    self._finish_operation()
                    self._set_status(self._t("Operazione non riuscita: {error}", error=payload))
                    messagebox.showerror(
                        self._t("Operazione non riuscita"),
                        self._translate_detail(payload),
                    )
                    self._start_next_upload()
        except queue.Empty:
            pass
        self.root.after(100, self._poll_events)


def main() -> None:
    _load_tkinter()
    root = Tk()
    LollipopApp(root)
    root.mainloop()
