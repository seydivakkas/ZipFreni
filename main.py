"""ZipFreni desktop GUI (Tkinter) for local, read-only ZIP/TAR delivery checks."""
from __future__ import annotations

import ctypes
from ctypes import wintypes
import json
from pathlib import Path
import re
import sys

from i18n import level_label, normalize_lang, tr
from reporting import build_text_report, format_size, write_report
from scanner import (
    Entry,
    RULES_PATH,
    ScanError,
    discover_ignore_file,
    get_profile_config,
    list_profiles,
    load_ignore_patterns,
    load_rules,
    normalize,
    parse_ignore_text,
    profile_label,
    save_rules,
    scan_archive,
    validate_rules_data,
)

PROFILE_LABELS: dict[str, str] = {
    "general": "Genel",
    "architecture": "Mimarlık ofisi",
    "software": "Yazılım projesi",
    "pdf_and_images": "Yalnızca PDF ve Görsel",
}

LEVEL_LABELS: dict[str, str] = {
    "high": "Kritik uyarı",
    "review": "İncele",
    "none": "Eşleşme yok",
}

LEVEL_PRIORITY: dict[str, int] = {
    "high": 0,
    "review": 1,
    "none": 2,
}


def profile_display_name(
    profile_key: str,
    rules_data: dict[str, object] | None = None,
    lang: str = "tr",
) -> str:
    """Return a localized friendly display label for a profile key."""
    return profile_label(profile_key, rules_data=rules_data, lang=lang)


def filter_and_sort_entries(
    entries: list[Entry],
    only_risk: bool = False,
    search_query: str = "",
    sort_col: str | None = None,
    sort_desc: bool = False,
) -> list[tuple[int, Entry]]:
    """Filter entries by risk/search query and sort while keeping original indices."""
    query = normalize(search_query.strip()) if search_query else ""
    indexed: list[tuple[int, Entry]] = []
    for idx, entry in enumerate(entries):
        if only_risk and entry.level == "none":
            continue
        if query:
            haystack = normalize(f"{entry.name} {' '.join(entry.reasons)}")
            if query not in haystack:
                continue
        indexed.append((idx, entry))

    if sort_col == "name":
        indexed.sort(key=lambda pair: normalize(pair[1].name), reverse=sort_desc)
    elif sort_col == "size":
        indexed.sort(key=lambda pair: pair[1].size, reverse=sort_desc)
    elif sort_col == "level":
        indexed.sort(
            key=lambda pair: (LEVEL_PRIORITY.get(pair[1].level, 99), normalize(pair[1].name)),
            reverse=sort_desc,
        )
    elif sort_col == "reason":
        indexed.sort(key=lambda pair: normalize("; ".join(pair[1].reasons)), reverse=sort_desc)

    return indexed


def build_summary_text(
    entries: list[Entry],
    has_archive: bool,
    error_message: str | None = None,
    lang: str = "tr",
) -> str:
    """Build the status headline without losing error state on re-render."""
    code = normalize_lang(lang)
    if error_message:
        return tr("scan_failed", code)
    if not has_archive:
        return tr("not_scanned", code)
    high_n = sum(e.level == "high" for e in entries)
    review_n = sum(e.level == "review" for e in entries)
    clean_n = len(entries) - high_n - review_n
    ignored_n = sum(e.ignored for e in entries)
    base = tr(
        "summary_line",
        code,
        total=len(entries),
        high=high_n,
        review=review_n,
        clean=clean_n,
    )
    if ignored_n:
        base += tr("summary_ignored_suffix", code, ignored=ignored_n)
    return base


def build_review_text(
    entries: list[Entry],
    checked_indices: set[int],
    include_details: bool = False,
    lang: str = "tr",
) -> str:
    """Build newline-separated review text for clipboard copy or text export."""
    return build_text_report(entries, checked_indices, include_details=include_details, lang=lang)


def _enable_windows_dnd(root, on_drop) -> tuple[object, object] | None:
    """Enable native Win32 drag-and-drop (WM_DROPFILES) with zero external packages."""
    if sys.platform != "win32":
        return None
    try:
        user32 = ctypes.windll.user32
        shell32 = ctypes.windll.shell32

        GWLP_WNDPROC = -4
        WM_DROPFILES = 0x0233

        hwnd = user32.GetParent(root.winfo_id()) or root.winfo_id()
        shell32.DragAcceptFiles.argtypes = [wintypes.HWND, wintypes.BOOL]
        shell32.DragAcceptFiles(hwnd, True)

        LRESULT = ctypes.c_ssize_t
        WPARAM = ctypes.c_size_t
        LPARAM = ctypes.c_ssize_t
        WNDPROC = ctypes.WINFUNCTYPE(LRESULT, wintypes.HWND, wintypes.UINT, WPARAM, LPARAM)

        is_64 = ctypes.sizeof(ctypes.c_void_p) == 8
        set_wndproc = user32.SetWindowLongPtrW if is_64 else user32.SetWindowLongW
        set_wndproc.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_void_p]
        set_wndproc.restype = ctypes.c_void_p

        call_wndproc = user32.CallWindowProcW
        call_wndproc.argtypes = [ctypes.c_void_p, wintypes.HWND, wintypes.UINT, WPARAM, LPARAM]
        call_wndproc.restype = LRESULT

        shell32.DragQueryFileW.argtypes = [ctypes.c_void_p, wintypes.UINT, wintypes.LPWSTR, wintypes.UINT]
        shell32.DragQueryFileW.restype = wintypes.UINT
        shell32.DragFinish.argtypes = [ctypes.c_void_p]

        orig_proc_holder: list[int] = [0]

        def py_wndproc(h, msg, wparam, lparam):
            if msg == WM_DROPFILES:
                hdrop = ctypes.c_void_p(wparam)
                try:
                    count = shell32.DragQueryFileW(hdrop, 0xFFFFFFFF, None, 0)
                    if count > 0:
                        length = shell32.DragQueryFileW(hdrop, 0, None, 0)
                        buf = ctypes.create_unicode_buffer(length + 1)
                        shell32.DragQueryFileW(hdrop, 0, buf, length + 1)
                        dropped = buf.value
                        if dropped:
                            root.after(0, lambda p=dropped: on_drop(p))
                finally:
                    shell32.DragFinish(hdrop)
                return 0
            return call_wndproc(orig_proc_holder[0], h, msg, wparam, lparam)

        cb = WNDPROC(py_wndproc)
        orig_proc = set_wndproc(hwnd, GWLP_WNDPROC, ctypes.cast(cb, ctypes.c_void_p).value)
        orig_proc_holder[0] = orig_proc

        def cleanup() -> None:
            try:
                if orig_proc_holder[0]:
                    set_wndproc(hwnd, GWLP_WNDPROC, orig_proc_holder[0])
                    orig_proc_holder[0] = 0
                shell32.DragAcceptFiles(hwnd, False)
            except Exception:
                pass

        return cb, cleanup
    except Exception:
        return None


def _create_app_class():
    import tkinter as tk
    from tkinter import filedialog, messagebox, simpledialog, ttk

    class App(tk.Tk):
        def __init__(
            self,
            initial_archive: str | Path | None = None,
            initial_lang: str = "tr",
            rules_path: str | Path = RULES_PATH,
        ):
            super().__init__()
            self.lang: str = normalize_lang(initial_lang)
            self.rules_path: Path = Path(rules_path)
            self.rules_data: dict[str, object] = {}

            self.title(tr("window_title", self.lang))
            self.geometry("1080x680")
            self.minsize(820, 540)

            self.path: Path | None = None
            self.entries: list[Entry] = []
            self.checked: set[int] = set()
            self.last_error: str | None = None
            self.sort_col: str | None = "level"
            self.sort_desc: bool = False
            self.ignore_patterns: list[str] = []
            self.custom_ignore_active: bool = False
            self._dnd_state = None

            bg_color = "#eef2f6"
            self.configure(bg=bg_color)
            self.style = ttk.Style(self)
            self.style.theme_use("clam")
            self.style.configure("TFrame", background=bg_color)
            self.style.configure("TLabel", background=bg_color, font=("Segoe UI", 10))
            self.style.configure("TCheckbutton", background=bg_color, font=("Segoe UI", 10))
            self.style.configure("Treeview", rowheight=29, font=("Segoe UI", 10))
            self.style.configure("Treeview.Heading", font=("Segoe UI", 10, "bold"))

            outer = ttk.Frame(self, padding=20)
            outer.pack(fill="both", expand=True)

            # Header row: Title + Language / Rules / Allowlist buttons
            header = ttk.Frame(outer)
            header.pack(fill="x")
            title_box = ttk.Frame(header)
            title_box.pack(side="left", anchor="w")
            ttk.Label(title_box, text="ZipFreni", font=("Segoe UI", 22, "bold")).pack(anchor="w")
            self.subtitle_lbl = ttk.Label(title_box, text=tr("subtitle", self.lang))
            self.subtitle_lbl.pack(anchor="w", pady=(0, 12))

            top_actions = ttk.Frame(header)
            top_actions.pack(side="right", anchor="ne", pady=(4, 0))
            self.lang_var = tk.StringVar(value=self.lang.upper())
            self.lang_box = ttk.Combobox(
                top_actions,
                textvariable=self.lang_var,
                values=["TR", "EN"],
                state="readonly",
                width=5,
            )
            self.lang_box.pack(side="right")
            self.lang_lbl = ttk.Label(top_actions, text=tr("lang_label", self.lang))
            self.lang_lbl.pack(side="right", padx=(10, 4))
            self.lang_box.bind("<<ComboboxSelected>>", self._on_lang_change)

            self.rules_btn = ttk.Button(
                top_actions,
                text=tr("rules_btn", self.lang),
                command=self.open_rule_editor,
            )
            self.rules_btn.pack(side="right", padx=(6, 0))
            self.ignore_btn = ttk.Button(
                top_actions,
                text=tr("ignore_btn", self.lang),
                command=self.open_ignore_dialog,
            )
            self.ignore_btn.pack(side="right")

            # Archive & Profile bar
            controls = ttk.Frame(outer)
            controls.pack(fill="x")
            self.choose_btn = ttk.Button(
                controls,
                text=tr("choose_archive", self.lang),
                command=self.choose,
            )
            self.choose_btn.pack(side="left")
            self.filename = ttk.Label(controls, text=tr("no_archive", self.lang))
            self.filename.pack(side="left", padx=12)

            self.profile = tk.StringVar(value="")
            self.profile_box = ttk.Combobox(
                controls,
                textvariable=self.profile,
                state="readonly",
                width=22,
            )
            self.profile_box.pack(side="right")
            self.profile_lbl = ttk.Label(controls, text=tr("profile_label", self.lang))
            self.profile_lbl.pack(side="right", padx=(0, 6))
            self.profile_box.bind("<<ComboboxSelected>>", lambda _: self.reload())

            self.label_to_profile: dict[str, str] = {}
            self._load_profiles_into_ui(preferred_key="general")

            # Summary headline
            self.summary = ttk.Label(
                outer,
                text=tr("not_scanned", self.lang),
                font=("Segoe UI", 12, "bold"),
            )
            self.summary.pack(anchor="w", pady=(14, 10))

            # Filter, Nested ZIP, Search, Selection buttons
            toolbar = ttk.Frame(outer)
            toolbar.pack(fill="x")
            self.only_risk = tk.BooleanVar(value=False)
            self.only_risk_chk = ttk.Checkbutton(
                toolbar,
                text=tr("only_risk", self.lang),
                variable=self.only_risk,
                command=self.render,
            )
            self.only_risk_chk.pack(side="left")

            self.nested_zip_var = tk.BooleanVar(value=False)
            self.nested_zip_chk = ttk.Checkbutton(
                toolbar,
                text=tr("nested_zip", self.lang),
                variable=self.nested_zip_var,
                command=self.reload,
            )
            self.nested_zip_chk.pack(side="left", padx=(14, 0))

            self.search_lbl = ttk.Label(toolbar, text=tr("search_label", self.lang))
            self.search_lbl.pack(side="left", padx=(16, 4))
            self.search_var = tk.StringVar(value="")
            self.search_var.trace_add("write", lambda *_: self.render())
            self.search_entry = ttk.Entry(toolbar, textvariable=self.search_var, width=24)
            self.search_entry.pack(side="left")
            self.search_entry.bind("<Escape>", lambda _: self.search_var.set(""))

            self.select_risks_btn = ttk.Button(
                toolbar,
                text=tr("select_risks", self.lang),
                command=self.select_risks,
            )
            self.select_risks_btn.pack(side="right")
            self.clear_sel_btn = ttk.Button(
                toolbar,
                text=tr("clear_selection", self.lang),
                command=self.clear_selection,
            )
            self.clear_sel_btn.pack(side="right", padx=6)

            # Results table
            frame = ttk.Frame(outer)
            frame.pack(fill="both", expand=True, pady=8)
            columns = ("mark", "name", "size", "level", "reason")
            self.tree = ttk.Treeview(
                frame,
                columns=columns,
                show="headings",
                height=8,
                selectmode="browse",
            )
            self._col_specs = [
                ("mark", "col_mark", 48, "center", False),
                ("name", "col_name", 265, "w", True),
                ("size", "col_size", 84, "e", False),
                ("level", "col_level", 128, "w", False),
                ("reason", "col_reason", 415, "w", True),
            ]
            for key, title_key, width, anchor, stretch in self._col_specs:
                cmd = (lambda c=key: self.sort_by(c)) if key != "mark" else (lambda: None)
                self.tree.heading(key, text=tr(title_key, self.lang), command=cmd)
                self.tree.column(key, width=width, minwidth=44, anchor=anchor, stretch=stretch)
            self._update_heading_indicators()

            self.tree.tag_configure("high", foreground="#b42318", background="#fff1ef")
            self.tree.tag_configure("review", foreground="#8a5100", background="#fff8e6")
            self.tree.tag_configure("none", foreground="#334155")

            sy = ttk.Scrollbar(frame, orient="vertical", command=self.tree.yview)
            sx = ttk.Scrollbar(frame, orient="horizontal", command=self.tree.xview)
            self.tree.configure(yscrollcommand=sy.set, xscrollcommand=sx.set)
            self.tree.grid(row=0, column=0, sticky="nsew")
            sy.grid(row=0, column=1, sticky="ns")
            sx.grid(row=1, column=0, sticky="ew")
            frame.rowconfigure(0, weight=1)
            frame.columnconfigure(0, weight=1)

            self.tree.bind("<Button-1>", self.on_tree_click)
            self.tree.bind("<space>", self.on_tree_key_toggle)
            self.tree.bind("<Return>", self.on_tree_key_toggle)

            # Footer controls
            footer = ttk.Frame(outer)
            footer.pack(fill="x", pady=(2, 0))
            self.selection_label = ttk.Label(
                footer,
                text=tr("selected_count", self.lang, count=0),
            )
            self.selection_label.pack(side="left")

            self.copy_btn = ttk.Button(
                footer,
                text=tr("copy_btn", self.lang),
                command=self.copy,
                state="disabled",
            )
            self.copy_btn.pack(side="right")

            self.export_btn = ttk.Button(
                footer,
                text=tr("export_btn", self.lang),
                command=self.export_report,
                state="disabled",
            )
            self.export_btn.pack(side="right", padx=6)

            self.disclaimer_lbl = ttk.Label(outer, text=tr("disclaimer", self.lang))
            self.disclaimer_lbl.pack(anchor="w", pady=(10, 0))

            self.bind("<Control-o>", lambda _: self.choose())
            self.bind("<Control-O>", lambda _: self.choose())
            self.bind("<Control-c>", self._on_ctrl_c)
            self.bind("<Control-C>", self._on_ctrl_c)

            self.after(20, self._init_dnd)
            if initial_archive:
                self.after(0, lambda: self.open_archive(initial_archive))

        def _init_dnd(self) -> None:
            self._dnd_state = _enable_windows_dnd(self, self.open_archive)
            if self._dnd_state is not None:
                _, cleanup = self._dnd_state
                self.bind("<Destroy>", lambda e: cleanup() if e.widget is self else None, add="+")

        def _load_profiles_into_ui(self, preferred_key: str | None = None) -> None:
            current_key = preferred_key or self.label_to_profile.get(self.profile.get(), "general")
            try:
                self.rules_data = load_rules(self.rules_path)
                profile_keys = list_profiles(self.rules_path)
            except (ScanError, OSError, ValueError):
                self.rules_data = {}
                profile_keys = ["general", "architecture", "software", "pdf_and_images"]

            self.label_to_profile = {
                profile_display_name(k, self.rules_data, self.lang): k for k in profile_keys
            }
            labels = list(self.label_to_profile.keys())
            self.profile_box.configure(values=labels)
            target_label = next(
                (lbl for lbl, key in self.label_to_profile.items() if key == current_key),
                labels[0],
            )
            self.profile.set(target_label)

        def _on_lang_change(self, _event=None) -> None:
            self.set_language(self.lang_var.get().lower())

        def set_language(self, lang: str) -> None:
            new_lang = normalize_lang(lang)
            if new_lang == self.lang:
                return
            current_profile_key = self.label_to_profile.get(self.profile.get(), "general")
            self.lang = new_lang
            self.lang_var.set(new_lang.upper())

            self.title(tr("window_title", self.lang))
            self.subtitle_lbl.configure(text=tr("subtitle", self.lang))
            self.lang_lbl.configure(text=tr("lang_label", self.lang))
            self.rules_btn.configure(text=tr("rules_btn", self.lang))
            self.ignore_btn.configure(text=tr("ignore_btn", self.lang))
            self.choose_btn.configure(text=tr("choose_archive", self.lang))
            self.profile_lbl.configure(text=tr("profile_label", self.lang))
            self.only_risk_chk.configure(text=tr("only_risk", self.lang))
            self.nested_zip_chk.configure(text=tr("nested_zip", self.lang))
            self.search_lbl.configure(text=tr("search_label", self.lang))
            self.select_risks_btn.configure(text=tr("select_risks", self.lang))
            self.clear_sel_btn.configure(text=tr("clear_selection", self.lang))
            self.copy_btn.configure(text=tr("copy_btn", self.lang))
            self.export_btn.configure(text=tr("export_btn", self.lang))
            self.disclaimer_lbl.configure(text=tr("disclaimer", self.lang))

            self._load_profiles_into_ui(preferred_key=current_profile_key)
            self._update_heading_indicators()

            if self.path is None and not self.last_error:
                self.filename.configure(text=tr("no_archive", self.lang))
                self.render()
            elif self.path is not None:
                self.reload()
            else:
                self.filename.configure(text=tr("archive_unreadable", self.lang))
                self.render()

        def _on_ctrl_c(self, _event=None) -> None:
            if isinstance(self.focus_get(), (tk.Entry, ttk.Entry, tk.Text)):
                return
            self.copy()

        def _update_heading_indicators(self) -> None:
            arrow = " ▼" if self.sort_desc else " ▲"
            for key, title_key, *_ in self._col_specs:
                title = tr(title_key, self.lang)
                label = f"{title}{arrow}" if key == self.sort_col else title
                self.tree.heading(key, text=label)

        def choose(self) -> None:
            path = filedialog.askopenfilename(
                filetypes=[
                    (
                        tr("filedialog_archives", self.lang),
                        "*.zip *.tar *.tar.gz *.tgz *.tar.bz2 *.tbz2 *.tar.xz *.txz",
                    ),
                    (tr("filedialog_zip", self.lang), "*.zip"),
                    (tr("filedialog_tar", self.lang), "*.tar *.tar.gz *.tgz *.tar.bz2 *.tar.xz"),
                    (tr("filedialog_all", self.lang), "*.*"),
                ]
            )
            if path:
                self.open_archive(path)

        def open_archive(self, path: str | Path) -> None:
            self.path = Path(path)
            if not self.custom_ignore_active:
                discovered = discover_ignore_file(self.path)
                if discovered is not None:
                    try:
                        self.ignore_patterns = load_ignore_patterns(discovered)
                    except ScanError:
                        self.ignore_patterns = []
                else:
                    self.ignore_patterns = []
            self.reload()

        def reload(self) -> None:
            if self.path is None:
                return
            self.entries = []
            self.checked.clear()
            self.last_error = None
            self.filename.configure(text=self.path.name)
            profile_key = self.label_to_profile.get(self.profile.get(), "general")
            nested_depth = 2 if self.nested_zip_var.get() else 0
            try:
                self.entries = scan_archive(
                    self.path,
                    profile=profile_key,
                    rules_path=self.rules_path,
                    lang=self.lang,
                    ignore_patterns=self.ignore_patterns,
                    auto_ignore=False,
                    nested_zip_depth=nested_depth,
                )
            except ScanError as exc:
                self.path = None
                self.last_error = str(exc)
                self.filename.configure(text=tr("archive_unreadable", self.lang))
                self.render()
                messagebox.showerror(tr("err_read_title", self.lang), str(exc), parent=self)
                return
            self.render()

        def sort_by(self, column: str) -> None:
            if self.sort_col == column:
                self.sort_desc = not self.sort_desc
            else:
                self.sort_col = column
                self.sort_desc = False
            self._update_heading_indicators()
            self.render()

        def render(self) -> None:
            for item in self.tree.get_children():
                self.tree.delete(item)
            visible = filter_and_sort_entries(
                self.entries,
                only_risk=self.only_risk.get(),
                search_query=self.search_var.get(),
                sort_col=self.sort_col,
                sort_desc=self.sort_desc,
            )
            for idx, entry in visible:
                self.tree.insert(
                    "",
                    "end",
                    iid=str(idx),
                    values=(
                        "✓" if idx in self.checked else "□",
                        entry.name,
                        format_size(entry.size, self.lang),
                        level_label(entry.level, self.lang),
                        "; ".join(entry.reasons),
                    ),
                    tags=(entry.level,),
                )
            self.summary.configure(
                text=build_summary_text(self.entries, self.path is not None, self.last_error, self.lang)
            )
            self._update_selection_controls()

        def _update_selection_controls(self, status_text: str | None = None) -> None:
            count = len(self.checked)
            self.selection_label.configure(
                text=status_text
                if status_text is not None
                else tr("selected_count", self.lang, count=count)
            )
            self.copy_btn.configure(state="normal" if count > 0 else "disabled")
            can_export = count > 0 or (self.path is not None and len(self.entries) > 0)
            self.export_btn.configure(state="normal" if can_export else "disabled")

        def _toggle_index(self, item_id: str) -> None:
            idx = int(item_id)
            if idx in self.checked:
                self.checked.remove(idx)
            else:
                self.checked.add(idx)
            self.tree.set(item_id, "mark", "✓" if idx in self.checked else "□")
            self._update_selection_controls()

        def on_tree_click(self, event) -> None:
            if self.tree.identify_region(event.x, event.y) != "cell":
                return
            item = self.tree.identify_row(event.y)
            if item:
                self._toggle_index(item)

        def on_tree_key_toggle(self, _event=None) -> str:
            item = self.tree.focus()
            if item:
                self._toggle_index(item)
            return "break"

        def select_risks(self) -> None:
            self.checked.update(i for i, e in enumerate(self.entries) if e.level != "none")
            self.render()

        def clear_selection(self) -> None:
            self.checked.clear()
            self.render()

        def copy(self) -> None:
            if not self.checked:
                return
            text = build_review_text(self.entries, self.checked, include_details=False, lang=self.lang)
            self.clipboard_clear()
            self.clipboard_append(text)
            self.update_idletasks()
            self._update_selection_controls(tr("copied_count", self.lang, count=len(self.checked)))

        def export_report(self) -> None:
            if not self.checked and not self.entries:
                return
            all_mode = len(self.checked) == 0
            indices = set(range(len(self.entries))) if all_mode else set(self.checked)
            stem = self.path.stem if self.path else "zipfreni"
            default_name = f"{stem}_rapor.html" if self.lang == "tr" else f"{stem}_report.html"
            target = filedialog.asksaveasfilename(
                defaultextension=".html",
                initialfile=default_name,
                filetypes=[
                    (tr("report_html", self.lang), "*.html"),
                    (tr("report_md", self.lang), "*.md"),
                    (tr("report_txt", self.lang), "*.txt"),
                    (tr("report_csv", self.lang), "*.csv"),
                ],
            )
            if not target:
                return
            target_path = Path(target)
            profile_key = self.label_to_profile.get(self.profile.get(), "general")
            try:
                write_report(
                    target_path,
                    self.entries,
                    indices,
                    archive_name=self.path.name if self.path else None,
                    profile_name=profile_display_name(profile_key, self.rules_data, self.lang),
                    lang=self.lang,
                    all_entries_mode=all_mode,
                )
            except OSError as exc:
                messagebox.showerror(tr("err_save_title", self.lang), str(exc), parent=self)
                return
            self._update_selection_controls(tr("report_saved", self.lang, name=target_path.name))

        def open_ignore_dialog(self) -> None:
            win = tk.Toplevel(self)
            win.title(tr("ignore_dialog_title", self.lang))
            win.geometry("560x400")
            win.transient(self)
            win.grab_set()
            win.configure(bg="#eef2f6")

            body = ttk.Frame(win, padding=16)
            body.pack(fill="both", expand=True)
            ttk.Label(
                body,
                text=tr("ignore_dialog_help", self.lang),
                wraplength=520,
            ).pack(anchor="w", pady=(0, 8))

            txt = tk.Text(body, height=12, font=("Consolas", 10))
            txt.pack(fill="both", expand=True)
            if self.ignore_patterns:
                txt.insert("1.0", "\n".join(self.ignore_patterns) + "\n")

            btns = ttk.Frame(body)
            btns.pack(fill="x", pady=(10, 0))

            def load_file() -> None:
                p = filedialog.askopenfilename(
                    parent=win,
                    filetypes=[("ZipFreni Ignore", ".zipfreniignore *.txt"), (tr("filedialog_all", self.lang), "*.*")],
                )
                if not p:
                    return
                try:
                    content = Path(p).read_text(encoding="utf-8")
                except (OSError, UnicodeError) as exc:
                    messagebox.showerror(tr("err_read_title", self.lang), str(exc), parent=win)
                    return
                txt.delete("1.0", "end")
                txt.insert("1.0", content)

            def save_file() -> None:
                p = filedialog.asksaveasfilename(
                    parent=win,
                    initialfile=".zipfreniignore",
                    filetypes=[("ZipFreni Ignore", ".zipfreniignore"), (tr("filedialog_all", self.lang), "*.*")],
                )
                if not p:
                    return
                try:
                    Path(p).write_text(txt.get("1.0", "end").strip() + "\n", encoding="utf-8")
                except OSError as exc:
                    messagebox.showerror(tr("err_save_title", self.lang), str(exc), parent=win)

            def clear_all() -> None:
                txt.delete("1.0", "end")
                self.ignore_patterns = []
                self.custom_ignore_active = True
                win.destroy()
                if self.path is not None:
                    self.reload()
                self._update_selection_controls(tr("ignore_cleared", self.lang))

            def apply_now() -> None:
                self.ignore_patterns = parse_ignore_text(txt.get("1.0", "end"))
                self.custom_ignore_active = True
                win.destroy()
                if self.path is not None:
                    self.reload()
                self._update_selection_controls(
                    tr("ignore_loaded", self.lang, count=len(self.ignore_patterns))
                )

            ttk.Button(btns, text=tr("ignore_load_file", self.lang), command=load_file).pack(side="left")
            ttk.Button(btns, text=tr("ignore_save_file", self.lang), command=save_file).pack(
                side="left", padx=6
            )
            ttk.Button(btns, text=tr("ignore_apply", self.lang), command=apply_now).pack(side="right")
            ttk.Button(btns, text=tr("ignore_clear", self.lang), command=clear_all).pack(
                side="right", padx=6
            )
            ttk.Button(btns, text=tr("cancel", self.lang), command=win.destroy).pack(side="right")

        def open_rule_editor(self) -> None:
            try:
                working = json.loads(json.dumps(load_rules(self.rules_path)))
            except (ScanError, OSError, ValueError) as exc:
                messagebox.showerror(tr("err_read_title", self.lang), str(exc), parent=self)
                return

            win = tk.Toplevel(self)
            win.title(tr("rule_editor_title", self.lang))
            win.geometry("820x580")
            win.transient(self)
            win.grab_set()
            win.configure(bg="#eef2f6")

            body = ttk.Frame(win, padding=16)
            body.pack(fill="both", expand=True)

            # Profile selector row
            top = ttk.Frame(body)
            top.pack(fill="x", pady=(0, 8))
            ttk.Label(top, text=tr("rule_editor_profile", self.lang)).pack(side="left", padx=(0, 6))
            prof_var = tk.StringVar(value="general")
            prof_box = ttk.Combobox(top, textvariable=prof_var, state="readonly", width=22)
            prof_box.pack(side="left")

            allow_var = tk.StringVar(value="")
            allow_frame = ttk.Frame(body)
            allow_frame.pack(fill="x", pady=(0, 8))
            ttk.Label(allow_frame, text=tr("rule_editor_allowlist", self.lang)).pack(anchor="w")
            allow_entry = ttk.Entry(allow_frame, textvariable=allow_var)
            allow_entry.pack(fill="x", pady=(2, 0))

            # Rules table
            rule_tree = ttk.Treeview(
                body,
                columns=("pattern", "level", "reason", "reason_en"),
                show="headings",
                height=10,
                selectmode="browse",
            )
            for col, title, w in (
                ("pattern", "Pattern", 150),
                ("level", tr("rule_editor_level", self.lang).rstrip(":"), 85),
                ("reason", tr("rule_editor_reason_tr", self.lang).rstrip(":"), 255),
                ("reason_en", "Reason (EN)", 255),
            ):
                rule_tree.heading(col, text=title)
                rule_tree.column(col, width=w, anchor="w")
            rule_tree.pack(fill="both", expand=True, pady=(0, 8))

            def _ensure_dict_spec(key: str) -> dict[str, object]:
                spec = working[key]
                if isinstance(spec, list):
                    return {"rules": spec, "allowed_extensions": []}
                return spec

            def _store_allowlist_from_entry(key: str) -> None:
                if key not in working:
                    return
                raw_exts = [x.strip() for x in allow_var.get().split(",") if x.strip()]
                spec = working[key]
                if raw_exts:
                    if isinstance(spec, list):
                        working[key] = {
                            "rules": spec,
                            "allowed_extensions": raw_exts,
                            "disallowed_level": "review",
                        }
                    else:
                        spec["allowed_extensions"] = raw_exts
                elif isinstance(spec, dict):
                    spec["allowed_extensions"] = []

            active_profile_holder = ["general"]

            def refresh_profiles(select_key: str) -> None:
                keys = ["general", *[k for k in working if k != "general"]]
                prof_box.configure(values=keys)
                chosen = select_key if select_key in keys else "general"
                prof_var.set(chosen)
                active_profile_holder[0] = chosen
                refresh_rules_table()

            def refresh_rules_table() -> None:
                key = prof_var.get()
                for item in rule_tree.get_children():
                    rule_tree.delete(item)
                cfg = get_profile_config(working, key)
                allow_var.set(", ".join(cfg.allowed_extensions))
                for idx, r in enumerate(cfg.rules):
                    rule_tree.insert(
                        "",
                        "end",
                        iid=str(idx),
                        values=(r["pattern"], r["level"], r["reason"], r.get("reason_en", "")),
                    )

            def on_profile_switch(_event=None) -> None:
                _store_allowlist_from_entry(active_profile_holder[0])
                active_profile_holder[0] = prof_var.get()
                refresh_rules_table()

            prof_box.bind("<<ComboboxSelected>>", on_profile_switch)

            def add_profile() -> None:
                _store_allowlist_from_entry(active_profile_holder[0])
                name = simpledialog.askstring(
                    tr("rule_editor_new_profile", self.lang),
                    tr("rule_editor_new_prompt", self.lang),
                    parent=win,
                )
                if not name:
                    return
                key = name.strip().lower().replace(" ", "_")
                if not re.fullmatch(r"[a-z0-9_-]+", key):
                    messagebox.showerror(
                        tr("rule_editor_title", self.lang),
                        tr("rule_editor_invalid_profile", self.lang),
                        parent=win,
                    )
                    return
                if key not in working:
                    working[key] = []
                refresh_profiles(key)

            def delete_profile() -> None:
                key = prof_var.get()
                if key == "general":
                    messagebox.showwarning(
                        tr("rule_editor_title", self.lang),
                        tr("rule_editor_general_locked", self.lang),
                        parent=win,
                    )
                    return
                working.pop(key, None)
                refresh_profiles("general")

            ttk.Button(top, text=tr("rule_editor_new_profile", self.lang), command=add_profile).pack(
                side="left", padx=6
            )
            ttk.Button(top, text=tr("rule_editor_del_profile", self.lang), command=delete_profile).pack(
                side="left"
            )

            # Add rule form
            form = ttk.Frame(body)
            form.pack(fill="x", pady=(0, 8))
            pat_var = tk.StringVar()
            lvl_var = tk.StringVar(value="review")
            rsn_tr_var = tk.StringVar()
            rsn_en_var = tk.StringVar()

            ttk.Label(form, text=tr("rule_editor_pattern", self.lang)).grid(row=0, column=0, sticky="w")
            ttk.Entry(form, textvariable=pat_var, width=18).grid(row=1, column=0, padx=(0, 6), sticky="ew")

            ttk.Label(form, text=tr("rule_editor_level", self.lang)).grid(row=0, column=1, sticky="w")
            ttk.Combobox(
                form, textvariable=lvl_var, values=["high", "review"], state="readonly", width=9
            ).grid(row=1, column=1, padx=(0, 6))

            ttk.Label(form, text=tr("rule_editor_reason_tr", self.lang)).grid(row=0, column=2, sticky="w")
            ttk.Entry(form, textvariable=rsn_tr_var, width=26).grid(row=1, column=2, padx=(0, 6), sticky="ew")

            ttk.Label(form, text=tr("rule_editor_reason_en", self.lang)).grid(row=0, column=3, sticky="w")
            ttk.Entry(form, textvariable=rsn_en_var, width=24).grid(row=1, column=3, sticky="ew")
            form.columnconfigure(2, weight=1)
            form.columnconfigure(3, weight=1)

            def add_rule() -> None:
                pat = pat_var.get().strip()
                rsn = rsn_tr_var.get().strip()
                rsn_en = rsn_en_var.get().strip()
                if not pat or not rsn:
                    messagebox.showwarning(
                        tr("rule_editor_title", self.lang),
                        tr("rule_editor_fill_fields", self.lang),
                        parent=win,
                    )
                    return
                key = prof_var.get()
                rule_obj: dict[str, str] = {"pattern": pat, "level": lvl_var.get(), "reason": rsn}
                if rsn_en:
                    rule_obj["reason_en"] = rsn_en
                if isinstance(working[key], list):
                    working[key].append(rule_obj)
                else:
                    working[key].setdefault("rules", []).append(rule_obj)
                pat_var.set("")
                rsn_tr_var.set("")
                rsn_en_var.set("")
                refresh_rules_table()

            def remove_rule() -> None:
                sel = rule_tree.selection()
                if not sel:
                    return
                idx = int(sel[0])
                key = prof_var.get()
                rule_list = working[key] if isinstance(working[key], list) else working[key].get("rules", [])
                if 0 <= idx < len(rule_list):
                    rule_list.pop(idx)
                    refresh_rules_table()

            row_actions = ttk.Frame(body)
            row_actions.pack(fill="x", pady=(0, 10))
            ttk.Button(row_actions, text=tr("rule_editor_add_rule", self.lang), command=add_rule).pack(
                side="left"
            )
            ttk.Button(
                row_actions, text=tr("rule_editor_remove_rule", self.lang), command=remove_rule
            ).pack(side="left", padx=6)

            # Bottom save / import / export bar
            bottom = ttk.Frame(body)
            bottom.pack(fill="x")

            def import_rules() -> None:
                p = filedialog.askopenfilename(
                    parent=win, filetypes=[("JSON", "*.json"), (tr("filedialog_all", self.lang), "*.*")]
                )
                if not p:
                    return
                try:
                    imported = load_rules(p)
                except (ScanError, OSError, ValueError) as exc:
                    messagebox.showerror(tr("err_read_title", self.lang), str(exc), parent=win)
                    return
                working.clear()
                working.update(imported)
                refresh_profiles("general")

            def export_rules() -> None:
                _store_allowlist_from_entry(active_profile_holder[0])
                p = filedialog.asksaveasfilename(
                    parent=win,
                    defaultextension=".json",
                    initialfile="rules.json",
                    filetypes=[("JSON", "*.json")],
                )
                if not p:
                    return
                try:
                    save_rules(working, p)
                except (ScanError, OSError) as exc:
                    messagebox.showerror(tr("err_save_title", self.lang), str(exc), parent=win)

            def save_and_close() -> None:
                _store_allowlist_from_entry(active_profile_holder[0])
                try:
                    validate_rules_data(working)
                    save_rules(working, self.rules_path)
                except (ScanError, OSError) as exc:
                    messagebox.showerror(tr("err_save_title", self.lang), str(exc), parent=win)
                    return
                win.destroy()
                self._load_profiles_into_ui()
                if self.path is not None:
                    self.reload()
                self._update_selection_controls(tr("rule_editor_saved", self.lang))

            ttk.Button(bottom, text=tr("rule_editor_import", self.lang), command=import_rules).pack(
                side="left"
            )
            ttk.Button(bottom, text=tr("rule_editor_export", self.lang), command=export_rules).pack(
                side="left", padx=6
            )
            ttk.Button(bottom, text=tr("save", self.lang), command=save_and_close).pack(side="right")
            ttk.Button(bottom, text=tr("cancel", self.lang), command=win.destroy).pack(
                side="right", padx=6
            )

            refresh_profiles(self.label_to_profile.get(self.profile.get(), "general"))

    return App


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    initial_lang = "tr"
    positional: list[str] = []
    idx = 0
    while idx < len(args):
        token = args[idx]
        if token == "--lang" and idx + 1 < len(args):
            initial_lang = normalize_lang(args[idx + 1])
            idx += 2
            continue
        positional.append(token)
        idx += 1

    initial_archive = positional[0] if positional else None
    try:
        app_cls = _create_app_class()
    except ModuleNotFoundError:
        print(
            "Hata: Tkinter yüklü değil. Linux için 'sudo apt install python3-tk' komutunu çalıştırın "
            "veya komut satırı taraması için 'python3 scanner.py <arsiv.zip>' kullanın.",
            file=sys.stderr,
        )
        return 2
    app = app_cls(initial_archive=initial_archive, initial_lang=initial_lang)
    app.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
