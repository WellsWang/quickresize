"""Spawn a real Tk window in its own process for resize tests."""

from __future__ import annotations

import argparse
import sys
import tkinter as tk
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from quickresize.window import (  # noqa: E402
    SW_MAXIMIZE,
    enable_dpi_awareness,
    get_root_window,
    is_zoomed,
    user32,
)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("mode")
    parser.add_argument("--x", type=int, default=80)
    parser.add_argument("--y", type=int, default=80)
    parser.add_argument("--width", type=int, default=520)
    parser.add_argument("--height", type=int, default=420)
    args = parser.parse_args()

    enable_dpi_awareness()
    root = tk.Tk()
    root.title(f"QuickResizeTest-{args.mode}")
    root.geometry(f"{args.width}x{args.height}+{args.x}+{args.y}")

    if args.mode == "fixed":
        root.resizable(False, False)
    elif args.mode in ("minsize", "maxminsize"):
        root.resizable(True, True)
        root.minsize(420, 320)
    elif args.mode == "resizable":
        root.resizable(True, True)
    elif args.mode in ("maximized", "reset"):
        root.resizable(True, True)
    else:
        raise SystemExit(f"unknown mode: {args.mode}")

    root.update_idletasks()
    root.update()

    if args.mode in ("maximized", "maxminsize"):
        user32.ShowWindow(get_root_window(root.winfo_id()), SW_MAXIMIZE)
    if args.mode == "reset":
        # Simulate an application that snaps its size back shortly after any
        # external resize request.
        def reset_size() -> None:
            root.geometry(f"{args.width}x{args.height}")
            root.update_idletasks()

        # Scheduled well after the helper reports its HWND to the test.
        root.after(320, reset_size)

    def report() -> None:
        root.update_idletasks()
        hwnd = get_root_window(root.winfo_id())
        print(f"{hwnd} {int(is_zoomed(hwnd))}", flush=True)

    root.after(120, report)
    root.mainloop()


if __name__ == "__main__":
    main()
