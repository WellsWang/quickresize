"""UI tests for the About dialog. Run: python -m unittest discover -s tests -v"""

from __future__ import annotations

import sys
import time
import tkinter as tk
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import quickresize.app as app_module  # noqa: E402
from quickresize import __version__  # noqa: E402
from quickresize.app import LICENSE_NAME, PROJECT_URL, QuickResizeApp  # noqa: E402
from quickresize.window import enable_dpi_awareness  # noqa: E402


def widget_texts(widget: tk.Misc) -> list[str]:
    texts: list[str] = []
    try:
        text = widget.cget("text")
    except tk.TclError:
        text = ""
    if text:
        texts.append(str(text))
    for child in widget.winfo_children():
        texts.extend(widget_texts(child))
    return texts


class AboutDialogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        enable_dpi_awareness()

    def setUp(self) -> None:
        self.root = tk.Tk()
        self.app = QuickResizeApp(self.root)
        self.root.update()
        # Let the startup focus callback run while this root still exists.
        time.sleep(0.11)
        self.root.update()

    def tearDown(self) -> None:
        try:
            if self.app._about_dialog is not None:
                self.app._about_dialog.grab_release()
        except tk.TclError:
            pass
        # Flush any short "after" focus callbacks before destroying the root.
        time.sleep(0.06)
        try:
            self.root.update()
            self.root.destroy()
        except tk.TclError:
            pass

    def test_about_button_opens_dialog_with_project_url_and_license(self) -> None:
        self.app.about_button.invoke()
        self.root.update()
        dialog = self.app._about_dialog
        self.assertIsNotNone(dialog)
        self.assertTrue(dialog.winfo_exists())
        self.assertEqual(dialog.title(), "关于 QuickResize")

        texts = widget_texts(dialog)
        self.assertIn("QuickResize", texts)
        self.assertIn(__version__, texts)
        self.assertIn(str(self.app.windows_version), texts)
        self.assertIn("GitHub 项目地址：", texts)
        self.assertIn(PROJECT_URL, texts)
        self.assertEqual(PROJECT_URL, "https://github.com/WellsWang/quickresize")
        self.assertIn(LICENSE_NAME, texts)
        self.assertIn("GNU General Public License v3.0", " ".join(texts))

    def test_project_link_opens_url_from_shell(self) -> None:
        self.app.show_about()
        self.root.update()
        calls: list[str] = []
        original = app_module.open_url
        app_module.open_url = lambda url: calls.append(url) or True
        try:
            self.app.about_link.event_generate("<Button-1>", x=5, y=5)
            self.root.update()
        finally:
            app_module.open_url = original
        self.assertEqual(calls, [PROJECT_URL])

    def test_f1_shortcut_opens_about_dialog(self) -> None:
        self.root.focus_force()
        self.app.width_entry.focus_set()
        self.root.update()
        self.app.width_entry.event_generate("<KeyPress-F1>", when="tail")
        self.root.update()
        self.assertIsNotNone(self.app._about_dialog)
        self.assertTrue(self.app._about_dialog.winfo_exists())

    def test_about_dialog_closes_with_escape_and_button(self) -> None:
        self.app.show_about()
        self.root.update()
        dialog = self.app._about_dialog
        self.assertIsNotNone(dialog)
        dialog.event_generate("<Escape>")
        self.root.update()
        self.assertIsNone(self.app._about_dialog)

        self.app.show_about()
        self.root.update()
        self.assertIsNotNone(self.app._about_dialog)
        self.app.show_about()  # second click only raises the existing dialog
        self.root.update()
        self.assertTrue(self.app._about_dialog.winfo_exists())
        self.app._close_about()
        self.root.update()
        self.assertIsNone(self.app._about_dialog)


if __name__ == "__main__":
    unittest.main(verbosity=2)
