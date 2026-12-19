"""Full-desktop window picker built from borderless Tk overlays."""

from __future__ import annotations

import tkinter as tk
from dataclasses import dataclass
from tkinter import font as tkfont
from typing import Callable

from .window import (
    Monitor,
    Rect,
    get_current_process_id,
    hide_window,
    primary_monitor,
    resolve_target_window,
    show_topmost_window,
)

DIM_COLOR = "#0B1220"
DIM_ALPHA = 0.16
BANNER_BG = "#111827"
BANNER_FG = "#F9FAFB"
BANNER_ALPHA = 0.96

HINT_DEFAULT = "单击要调整大小的窗口  ·  右键或 Esc 取消"
HINT_BANNER = "请直接单击桌面上的目标窗口"
HINT_SHELL = "桌面和任务栏不能调整，请重新选择窗口"
HINT_EMPTY = "这里没有可调整的窗口，请重新选择"
HINT_OWN = "不能选择本工具自己的窗口，请重新选择"


@dataclass
class _Overlay:
    window: tk.Toplevel
    hwnd: int
    rect: Rect


def _native_hwnd(window: tk.Misc) -> int:
    """Return the native top-level HWND that backs a Tk toplevel."""
    frame = window.wm_frame()
    if frame:
        try:
            return int(frame, 16)
        except ValueError:
            pass
    return int(window.winfo_id())


class WindowPicker:
    """Capture one click on the desktop and report the chosen window.

    Overlays cover every monitor so the click that selects a window never
    reaches the window itself. They are hidden natively just before
    ``WindowFromPoint`` is consulted.
    """

    def __init__(
        self,
        root: tk.Tk,
        monitors: list[Monitor],
        on_picked: Callable[[int], None],
        on_cancelled: Callable[[], None],
    ) -> None:
        self.root = root
        self.monitors = monitors
        self.primary = primary_monitor(monitors)
        self.on_picked = on_picked
        self.on_cancelled = on_cancelled
        self.own_pid = get_current_process_id()
        self.overlays: list[_Overlay] = []
        self.banner: tk.Toplevel | None = None
        self.banner_hwnd = 0
        self.banner_label: tk.Label | None = None
        self._closed = False
        self._busy = False

        self._create_overlays()
        self._create_banner()
        self._show_all()
        self.root.after_idle(self._focus_primary)

    # ---- construction ----------------------------------------------------

    def _create_overlays(self) -> None:
        for monitor in self.monitors:
            top = tk.Toplevel(self.root)
            top.withdraw()
            top.overrideredirect(True)
            top.attributes("-topmost", True)
            top.attributes("-alpha", 0.0)
            top.configure(bg=DIM_COLOR, cursor="crosshair")
            top.geometry(f"{monitor.width}x{monitor.height}+0+0")
            top.bind("<Button-1>", self._on_click)
            top.bind("<Button-3>", self._on_cancel)
            top.bind("<Escape>", self._on_cancel)
            top.deiconify()
            top.update_idletasks()
            self.overlays.append(
                _Overlay(top, _native_hwnd(top), Rect(monitor.left, monitor.top, monitor.right, monitor.bottom))
            )

    def _create_banner(self) -> None:
        top = tk.Toplevel(self.root)
        top.withdraw()
        top.overrideredirect(True)
        top.attributes("-topmost", True)
        top.attributes("-alpha", 0.0)
        top.configure(bg=BANNER_BG)
        top.geometry("10x10+0+0")
        top.configure(cursor="arrow")

        size = 12
        try:
            size = max(10, abs(int(tkfont.nametofont("TkDefaultFont").actual("size")))) + 1
        except tk.TclError:
            pass
        label = tk.Label(
            top,
            text=HINT_DEFAULT,
            bg=BANNER_BG,
            fg=BANNER_FG,
            font=("Microsoft YaHei UI", size, "bold"),
            padx=18,
            pady=10,
            cursor="arrow",
        )
        label.pack()
        for widget in (top, label):
            widget.bind("<Button-1>", self._on_banner_click)
            widget.bind("<Button-3>", self._on_cancel)
            widget.bind("<Escape>", self._on_cancel)
        top.deiconify()
        top.update_idletasks()

        self.banner = top
        self.banner_label = label
        self.banner_hwnd = _native_hwnd(top)

    # ---- geometry helpers ------------------------------------------------

    def _banner_rect(self) -> Rect:
        assert self.banner is not None
        self.banner.update_idletasks()
        width = max(360, self.banner.winfo_reqwidth())
        width = min(width, max(120, self.primary.width - 32))
        height = max(36, self.banner.winfo_reqheight())
        x = self.primary.left + (self.primary.width - width) // 2
        y = self.primary.top + 36
        return Rect(x, y, x + width, y + height)

    # ---- visibility / focus ---------------------------------------------

    def _show_all(self) -> None:
        for overlay in self.overlays:
            show_topmost_window(overlay.hwnd, overlay.rect)
            overlay.window.attributes("-alpha", DIM_ALPHA)
        if self.banner is not None:
            show_topmost_window(self.banner_hwnd, self._banner_rect())
            self.banner.attributes("-alpha", BANNER_ALPHA)

    def _hide_all(self) -> None:
        for overlay in self.overlays:
            hide_window(overlay.hwnd)
        if self.banner is not None:
            hide_window(self.banner_hwnd)

    def _focus_primary(self) -> None:
        if self._closed:
            return
        overlay = self._primary_overlay()
        try:
            overlay.window.focus_force()
        except tk.TclError:
            pass

    def _primary_overlay(self) -> _Overlay:
        for overlay in self.overlays:
            if (
                overlay.rect.left == self.primary.left
                and overlay.rect.top == self.primary.top
                and overlay.rect.width == self.primary.width
            ):
                return overlay
        return self.overlays[0]

    def _set_hint(self, text: str) -> None:
        if self.banner_label is None or self.banner is None:
            return
        self.banner_label.configure(text=text)
        # Re-assert the banner above the dim overlays after a click.
        show_topmost_window(self.banner_hwnd, self._banner_rect())
        self.banner.attributes("-alpha", BANNER_ALPHA)

    # ---- events ----------------------------------------------------------

    def _on_click(self, event: tk.Event) -> None:
        self._handle_click(int(event.x_root), int(event.y_root))

    def _on_banner_click(self, _event: tk.Event) -> None:
        if self._closed or self._busy:
            return
        self._set_hint(HINT_BANNER)
        try:
            if self.banner is not None:
                self.banner.focus_force()
        except tk.TclError:
            pass

    def _on_cancel(self, _event: tk.Event | None = None) -> None:
        if self._closed:
            return
        self._finish(cancelled=True)

    def _handle_click(self, x: int, y: int) -> None:
        if self._closed or self._busy:
            return
        self._busy = True
        try:
            self._hide_all()
            hwnd, reason = resolve_target_window(x, y, self.own_pid)
            if hwnd:
                self._finish(hwnd=hwnd)
                return

            if reason == "own":
                hint = HINT_OWN
            elif reason == "shell":
                hint = HINT_SHELL
            else:
                hint = HINT_EMPTY
            self._show_all()
            self._set_hint(hint)
            try:
                self._primary_overlay().window.focus_force()
            except tk.TclError:
                pass
        finally:
            self._busy = False

    # ---- teardown --------------------------------------------------------

    def _finish(self, hwnd: int = 0, cancelled: bool = False) -> None:
        if self._closed:
            return
        self._closed = True
        for overlay in self.overlays:
            try:
                overlay.window.destroy()
            except tk.TclError:
                pass
        self.overlays.clear()
        if self.banner is not None:
            try:
                self.banner.destroy()
            except tk.TclError:
                pass
        self.banner = None
        self.banner_label = None

        if cancelled:
            self.root.after(0, self.on_cancelled)
        else:
            self.root.after(0, lambda target=hwnd: self.on_picked(target))

    def cancel(self) -> None:
        self._finish(cancelled=True)
