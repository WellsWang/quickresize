"""QuickResize entry point.

Run with:  python main.py
"""

from __future__ import annotations

import sys


def main() -> int:
    if sys.platform != "win32":
        print("QuickResize 仅支持 Windows。", file=sys.stderr)
        return 1

    from quickresize.window import enable_dpi_awareness

    # Must happen before Tk creates any window so that entry values, monitor
    # bounds and window rectangles all use physical pixels.
    enable_dpi_awareness()

    import tkinter as tk

    from quickresize.app import QuickResizeApp

    root = tk.Tk()
    QuickResizeApp(root)
    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
