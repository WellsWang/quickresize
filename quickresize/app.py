"""Tk interface for QuickResize."""

from __future__ import annotations

import sys
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk

from . import __version__
from .picker import WindowPicker
from .validation import ValidationError, validate_inputs
from .window import (
    Monitor,
    describe_window,
    get_body_rect,
    get_monitors,
    get_windows_version,
    is_window,
    monitor_for_rect,
    open_url,
    primary_monitor,
    resize_window,
)

BG = "#F3F4F6"
TEXT = "#111827"
MUTED = "#6B7280"
ACCENT = "#2563EB"
SUCCESS = "#15803D"
ERROR = "#B91C1C"
FONT_FAMILY = "Microsoft YaHei UI"

PROJECT_URL = "https://github.com/WellsWang/quickresize"
LICENSE_NAME = "GNU General Public License v3.0 (GPL-3.0)"

INITIAL_STATUS = (
    "输入目标外框尺寸后点击按钮，再单击桌面上的目标窗口。\n"
    "可用范围为 100 像素到该窗口所在屏幕的分辨率。"
)


def _shorten(text: str, limit: int = 26) -> str:
    if len(text) <= limit:
        return text
    return text[: limit - 1] + "…"


def _resource_path(*parts: str) -> Path:
    """Locate bundled resources both in source runs and in a PyInstaller exe."""
    base = getattr(sys, "_MEIPASS", None)
    root = Path(base) if base is not None else Path(__file__).resolve().parents[1]
    return root.joinpath(*parts)


class QuickResizeApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self._picker: WindowPicker | None = None
        self._pending_size: tuple[int, int] | None = None
        self._about_dialog: tk.Toplevel | None = None
        self._about_icon: tk.PhotoImage | None = None
        self._monitors: list[Monitor] = get_monitors()
        self.windows_version = get_windows_version()

        self.width_var = tk.StringVar()
        self.height_var = tk.StringVar()
        self.status_var = tk.StringVar(value=INITIAL_STATUS)
        self._status_widget: ttk.Label | None = None
        self.status_max_width = 440

        self._configure_window()
        self._configure_styles()
        self._build_ui()
        self._finalize_window_geometry()

        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self.root.bind("<Return>", lambda _e: self.start_pick())
        self.root.bind("<F1>", lambda _e: self.show_about())
        self.root.after(80, self._focus_entry)

    # ---- window / style --------------------------------------------------

    def _configure_window(self) -> None:
        self.root.title("QuickResize")
        self.root.configure(bg=BG)
        self.root.resizable(False, False)
        try:
            icon = _resource_path("assets", "quickresize.ico")
            if icon.exists():
                self.root.iconbitmap(default=str(icon))
        except tk.TclError:
            pass

    def _configure_styles(self) -> None:
        style = ttk.Style(self.root)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass

        style.configure("App.TFrame", background=BG)
        style.configure(
            "App.TLabel",
            background=BG,
            foreground=TEXT,
            font=(FONT_FAMILY, 10),
        )
        style.configure(
            "Unit.TLabel",
            background=BG,
            foreground=MUTED,
            font=(FONT_FAMILY, 9),
        )
        style.configure(
            "Hint.TLabel",
            background=BG,
            foreground=MUTED,
            font=(FONT_FAMILY, 9),
        )
        style.configure(
            "Success.TLabel",
            background=BG,
            foreground=SUCCESS,
            font=(FONT_FAMILY, 9),
        )
        style.configure(
            "Error.TLabel",
            background=BG,
            foreground=ERROR,
            font=(FONT_FAMILY, 9),
        )
        style.configure(
            "Version.TLabel",
            background=BG,
            foreground="#9CA3AF",
            font=(FONT_FAMILY, 8),
        )
        style.configure(
            "AboutTitle.TLabel",
            background=BG,
            foreground=TEXT,
            font=(FONT_FAMILY, 15, "bold"),
        )
        style.configure(
            "AboutVersion.TLabel",
            background=BG,
            foreground=MUTED,
            font=(FONT_FAMILY, 9),
        )
        style.configure(
            "AboutBody.TLabel",
            background=BG,
            foreground=TEXT,
            font=(FONT_FAMILY, 9),
        )
        style.configure(
            "App.TEntry",
            fieldbackground="#FFFFFF",
            foreground=TEXT,
            bordercolor="#D1D5DB",
            lightcolor="#D1D5DB",
            darkcolor="#D1D5DB",
            insertcolor=TEXT,
            padding=(8, 6),
        )
        style.map(
            "App.TEntry",
            bordercolor=[("focus", ACCENT)],
            lightcolor=[("focus", ACCENT)],
            darkcolor=[("focus", ACCENT)],
        )
        style.configure(
            "Primary.TButton",
            background=ACCENT,
            foreground="#FFFFFF",
            font=(FONT_FAMILY, 10, "bold"),
            padding=(22, 9),
            borderwidth=0,
            focusthickness=0,
            relief="flat",
        )
        style.map(
            "Primary.TButton",
            background=[
                ("pressed", "#1E40AF"),
                ("active", "#1D4ED8"),
                ("disabled", "#9CA3AF"),
            ],
            foreground=[("disabled", "#F3F4F6")],
        )
        style.configure(
            "Ok.TButton",
            background=ACCENT,
            foreground="#FFFFFF",
            font=(FONT_FAMILY, 9, "bold"),
            padding=(26, 6),
            borderwidth=0,
            focusthickness=0,
            relief="flat",
        )
        style.map(
            "Ok.TButton",
            background=[("pressed", "#1E40AF"), ("active", "#1D4ED8")],
        )
        style.configure(
            "Secondary.TButton",
            background="#E5E7EB",
            foreground=TEXT,
            font=(FONT_FAMILY, 8),
            padding=(9, 3),
            borderwidth=0,
            focusthickness=0,
            relief="flat",
        )
        style.map(
            "Secondary.TButton",
            background=[("pressed", "#D1D5DB"), ("active", "#D1D5DB")],
        )

    def _build_ui(self) -> None:
        container = ttk.Frame(self.root, style="App.TFrame", padding=(28, 24, 28, 14))
        container.grid(row=0, column=0, sticky="nsew")
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)

        # Row 1: target width and height.
        size_row = ttk.Frame(container, style="App.TFrame")
        size_row.grid(row=0, column=0)

        ttk.Label(size_row, text="宽度", style="App.TLabel").grid(
            row=0, column=0, padx=(0, 8)
        )
        self.width_entry = ttk.Entry(
            size_row,
            textvariable=self.width_var,
            width=8,
            justify="right",
            font=(FONT_FAMILY, 12),
            style="App.TEntry",
        )
        self.width_entry.grid(row=0, column=1)
        ttk.Label(size_row, text="像素", style="Unit.TLabel").grid(
            row=0, column=2, padx=(6, 0)
        )

        ttk.Frame(size_row, style="App.TFrame", width=22).grid(row=0, column=3)

        ttk.Label(size_row, text="高度", style="App.TLabel").grid(
            row=0, column=4, padx=(0, 8)
        )
        self.height_entry = ttk.Entry(
            size_row,
            textvariable=self.height_var,
            width=8,
            justify="right",
            font=(FONT_FAMILY, 12),
            style="App.TEntry",
        )
        self.height_entry.grid(row=0, column=5)
        ttk.Label(size_row, text="像素", style="Unit.TLabel").grid(
            row=0, column=6, padx=(6, 0)
        )

        # Row 2: the only action, centered.
        action_row = ttk.Frame(container, style="App.TFrame")
        action_row.grid(row=1, column=0, pady=(20, 14))
        self.action_button = ttk.Button(
            action_row,
            text="选择窗口并调整大小",
            style="Primary.TButton",
            command=self.start_pick,
            cursor="hand2",
        )
        self.action_button.pack()

        # Row 3: status / result feedback.
        self._status_widget = ttk.Label(
            container,
            textvariable=self.status_var,
            style="Hint.TLabel",
            anchor="center",
            justify="center",
            wraplength=self.status_max_width,
        )
        self._status_widget.grid(row=2, column=0)

        # Row 4: detected Windows version (selects the border measurement rule)
        # and the About button.
        footer = ttk.Frame(container, style="App.TFrame")
        footer.grid(row=3, column=0, pady=(8, 0))
        ttk.Label(
            footer,
            text=f"系统：{self.windows_version}",
            style="Version.TLabel",
            anchor="center",
        ).pack(side="left")
        self.about_button = ttk.Button(
            footer,
            text="关于",
            style="Secondary.TButton",
            command=self.show_about,
            cursor="hand2",
        )
        self.about_button.pack(side="left", padx=(12, 0))

    def _finalize_window_geometry(self) -> None:
        self.root.update_idletasks()
        width = max(500, self.root.winfo_reqwidth())
        height = self.root.winfo_reqheight()
        monitor = primary_monitor(self._monitors)
        x = monitor.left + (monitor.width - width) // 2
        y = monitor.top + (monitor.height - height) // 2
        self.root.geometry(f"{width}x{height}+{x}+{y}")

    def _focus_entry(self) -> None:
        if self._picker is None:
            try:
                self.width_entry.focus_set()
            except tk.TclError:
                pass

    # ---- status helpers --------------------------------------------------

    def _set_status(self, text: str, kind: str = "normal") -> None:
        self.status_var.set(text)
        if self._status_widget is None:
            return
        style_name = {"success": "Success.TLabel", "error": "Error.TLabel"}.get(
            kind, "Hint.TLabel"
        )
        self._status_widget.configure(style=style_name)

    def _warn(self, message: str) -> None:
        messagebox.showwarning("无法变更大小", message, parent=self.root)

    # ---- picking / resizing ---------------------------------------------

    def start_pick(self) -> None:
        if self._picker is not None:
            return
        self._monitors = get_monitors()
        max_width = max(m.width for m in self._monitors)
        max_height = max(m.height for m in self._monitors)
        try:
            width, height = validate_inputs(
                self.width_var.get(),
                self.height_var.get(),
                max_width=max_width,
                max_height=max_height,
            )
        except ValidationError as exc:
            self._set_status("输入无效，请检查宽度和高度。", "error")
            self.root.bell()
            messagebox.showwarning("输入无效", str(exc), parent=self.root)
            self.root.after(20, self._focus_entry)
            return

        self._pending_size = (width, height)
        self._set_status(f"正在选择窗口，目标尺寸 {width} × {height} 像素…")
        self.root.withdraw()
        self.root.update_idletasks()
        try:
            self._picker = WindowPicker(
                self.root,
                list(self._monitors),
                self._on_picked,
                self._on_cancelled,
            )
        except Exception:
            self._picker = None
            self._pending_size = None
            self._restore_main()
            self._set_status("无法进入窗口选择模式，请重试。", "error")
            raise

    def _restore_main(self) -> None:
        self.root.deiconify()
        self.root.lift()
        try:
            self.root.focus_force()
        except tk.TclError:
            pass

    def _on_cancelled(self) -> None:
        self._picker = None
        self._pending_size = None
        self._restore_main()
        self._set_status("已取消选择，窗口未改变。")
        self.root.after(20, self._focus_entry)

    def _on_picked(self, hwnd: int) -> None:
        self._picker = None
        pending = self._pending_size
        self._pending_size = None
        self._restore_main()
        if pending is None:
            return
        width, height = pending

        if not is_window(hwnd):
            self._set_status("目标窗口已关闭，未做任何调整。", "error")
            self._warn("目标窗口已关闭，无法变更大小。")
            self.root.after(20, self._focus_entry)
            return

        self._monitors = get_monitors()
        rect = get_body_rect(hwnd)
        if rect is None:
            self._set_status("无法读取目标窗口的信息，未做任何调整。", "error")
            self._warn("无法读取目标窗口的位置和大小。")
            return

        monitor = monitor_for_rect(rect, self._monitors)
        if width > monitor.width or height > monitor.height:
            self._set_status("目标尺寸超过窗口所在屏幕的分辨率，窗口未改变。", "error")
            self._warn(
                f"目标尺寸 {width} × {height} 像素超过该窗口所在屏幕的分辨率"
                f"（{monitor.width} × {monitor.height} 像素），无法变更。\n"
                "窗口保持原样。"
            )
            self.root.after(20, self._focus_entry)
            return

        title, _class_name = describe_window(hwnd)
        short_title = _shorten(title)

        self.root.configure(cursor="watch")
        self.root.update_idletasks()
        try:
            result = resize_window(hwnd, width, height)
        finally:
            self.root.configure(cursor="")

        if result.ok and result.final_rect is not None:
            final = result.final_rect
            self._set_status(
                f"已将「{short_title}」调整为 {final.width} × {final.height} 像素。",
                "success",
            )
            self.root.after(20, self._focus_entry)
            return

        if result.restored:
            self._set_status("无法调整所选窗口，原窗口保持不变。", "error")
        else:
            self._set_status("无法调整所选窗口，且未能确认原窗口已恢复，请检查。", "error")
        self.root.bell()
        self._warn(result.message)
        self.root.after(20, self._focus_entry)

    # ---- about dialog ----------------------------------------------------

    def _get_about_icon(self) -> tk.PhotoImage | None:
        if self._about_icon is not None:
            return self._about_icon
        try:
            raw = tk.PhotoImage(file=str(_resource_path("assets", "quickresize.png")))
        except tk.TclError:
            return None
        factor = max(1, raw.width() // 64)
        self._about_icon = raw.subsample(factor, factor) if factor > 1 else raw
        return self._about_icon

    def show_about(self) -> None:
        if self._about_dialog is not None:
            try:
                if self._about_dialog.winfo_exists():
                    self._about_dialog.deiconify()
                    self._about_dialog.lift()
                    self._about_dialog.focus_force()
                    return
            except tk.TclError:
                pass
            self._about_dialog = None

        dialog = tk.Toplevel(self.root)
        dialog.withdraw()
        dialog.title("关于 QuickResize")
        dialog.configure(bg=BG)
        dialog.resizable(False, False)
        dialog.transient(self.root)
        self._about_dialog = dialog

        outer = ttk.Frame(dialog, style="App.TFrame", padding=(26, 22, 26, 18))
        outer.pack(fill="both", expand=True)

        header = ttk.Frame(outer, style="App.TFrame")
        header.pack(fill="x", anchor="w")
        icon = self._get_about_icon()
        if icon is not None:
            tk.Label(header, image=icon, bg=BG).pack(side="left", padx=(0, 14))
        titles = ttk.Frame(header, style="App.TFrame")
        titles.pack(side="left", fill="x")
        ttk.Label(titles, text="QuickResize", style="AboutTitle.TLabel").pack(anchor="w")
        ttk.Label(
            titles,
            text="精确调整桌面窗口大小",
            style="AboutVersion.TLabel",
        ).pack(anchor="w", pady=(2, 0))

        ttk.Separator(outer, orient="horizontal").pack(fill="x", pady=(16, 12))
        ttk.Label(
            outer,
            text="输入目标宽度和高度，单击桌面上的窗口，即可把它的窗口本体调整到指定像素尺寸。",
            style="AboutBody.TLabel",
            wraplength=410,
            justify="left",
        ).pack(anchor="w")

        info = ttk.Frame(outer, style="App.TFrame")
        info.pack(fill="x", pady=(12, 0))
        rows = [
            ("版本", __version__),
            ("运行环境", str(self.windows_version)),
            ("开源许可证", LICENSE_NAME),
        ]
        for row, (key, value) in enumerate(rows):
            ttk.Label(info, text=f"{key}：", style="AboutVersion.TLabel").grid(
                row=row, column=0, sticky="nw", pady=1
            )
            ttk.Label(
                info,
                text=value,
                style="AboutBody.TLabel",
                wraplength=330,
                justify="left",
            ).grid(row=row, column=1, sticky="w", padx=(6, 0), pady=1)

        project = ttk.Frame(outer, style="App.TFrame")
        project.pack(fill="x", pady=(12, 0))
        ttk.Label(
            project, text="GitHub 项目地址：", style="AboutVersion.TLabel"
        ).pack(anchor="w")
        self.about_link = tk.Label(
            project,
            text=PROJECT_URL,
            bg=BG,
            fg=ACCENT,
            cursor="hand2",
            font=(FONT_FAMILY, 10, "underline"),
            anchor="w",
        )
        self.about_link.pack(anchor="w", pady=(2, 0))
        self.about_link.bind("<Button-1>", lambda _e: self._open_project_url(dialog))
        ttk.Label(
            project, text="点击链接在默认浏览器中打开", style="Version.TLabel"
        ).pack(anchor="w", pady=(2, 0))

        buttons = ttk.Frame(outer, style="App.TFrame")
        buttons.pack(fill="x", pady=(16, 0))
        ok_button = ttk.Button(
            buttons,
            text="确定",
            style="Ok.TButton",
            command=self._close_about,
            cursor="hand2",
        )
        ok_button.pack()

        dialog.protocol("WM_DELETE_WINDOW", self._close_about)
        dialog.bind("<Escape>", lambda _e: self._close_about())
        dialog.bind("<Return>", lambda _e: self._close_about())
        dialog.update_idletasks()
        width = dialog.winfo_reqwidth()
        height = dialog.winfo_reqheight()
        x = self.root.winfo_rootx() + (self.root.winfo_width() - width) // 2
        y = self.root.winfo_rooty() + (self.root.winfo_height() - height) // 2
        dialog.geometry(f"+{x}+{y}")
        dialog.deiconify()
        dialog.lift()
        dialog.grab_set()
        ok_button.focus_set()

    def _open_project_url(self, parent: tk.Misc) -> None:
        if not open_url(PROJECT_URL):
            messagebox.showwarning(
                "无法打开链接",
                f"请手动在浏览器中打开：\n{PROJECT_URL}",
                parent=parent,
            )

    def _close_about(self) -> None:
        dialog = self._about_dialog
        self._about_dialog = None
        if dialog is not None:
            try:
                dialog.grab_release()
                dialog.destroy()
            except tk.TclError:
                pass
        if self._picker is None:
            try:
                self.root.focus_force()
            except tk.TclError:
                pass
            self.root.after(20, self._focus_entry)

    # ---- shutdown --------------------------------------------------------

    def _on_close(self) -> None:
        if self._picker is not None:
            self._picker.cancel()
        try:
            self.root.destroy()
        except tk.TclError:
            pass
