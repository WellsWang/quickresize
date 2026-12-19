"""Backend tests for window resizing. Run: python -m unittest discover -s tests -v"""

from __future__ import annotations

import subprocess
import sys
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from quickresize.validation import ValidationError, validate_inputs  # noqa: E402
from quickresize.window import (  # noqa: E402
    BorderThickness,
    Monitor,
    Rect,
    WindowsVersion,
    _clip_border_rects,
    enable_dpi_awareness,
    get_body_rect,
    get_border_thickness,
    get_class_name,
    get_extended_frame_rect,
    get_monitors,
    get_window_rect,
    get_windows_version,
    is_zoomed,
    monitor_for_rect,
    resize_window,
    resolve_target_window,
    user32,
)

HELPER = ROOT / "tests" / "helper_window.py"


class HelperWindow:
    """A real Tk window living in its own process."""

    def __init__(self, mode: str, **geometry: int) -> None:
        cmd = [sys.executable, str(HELPER), mode]
        for key, value in geometry.items():
            cmd += [f"--{key}", str(value)]
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        self.proc = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            creationflags=flags,
        )
        assert self.proc.stdout is not None
        line = self.proc.stdout.readline().strip()
        if not line:
            err = self.proc.stderr.read() if self.proc.stderr else ""
            raise RuntimeError(f"helper failed to start: {err}")
        parts = line.split()
        self.hwnd = int(parts[0])
        self.zoomed_at_start = parts[1] == "1"

    def close(self) -> None:
        if self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait(timeout=3)
        for stream in (self.proc.stdout, self.proc.stderr):
            if stream is not None:
                stream.close()

    def __enter__(self) -> "HelperWindow":
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()


class WindowsVersionTests(unittest.TestCase):
    def test_windows_11_is_distinguished_from_windows_10_by_build(self) -> None:
        win10 = WindowsVersion(10, 0, 19045)
        self.assertEqual(win10.name, "Windows 10")
        self.assertTrue(win10.is_windows_10)
        self.assertFalse(win10.is_windows_11)
        self.assertEqual(win10.border_mode, "dpi-system-metrics")

        win10_first = WindowsVersion(10, 0, 10240)
        self.assertEqual(win10_first.name, "Windows 10")
        self.assertEqual(win10_first.border_mode, "dpi-system-metrics")

        win11_first = WindowsVersion(10, 0, 22000)
        self.assertEqual(win11_first.name, "Windows 11")
        self.assertTrue(win11_first.is_windows_11)
        self.assertFalse(win11_first.is_windows_10)
        self.assertEqual(win11_first.border_mode, "dwm-visible-border")

        win11_current = WindowsVersion(10, 0, 26300)
        self.assertEqual(win11_current.name, "Windows 11")
        self.assertTrue(win11_current.is_windows_11)
        self.assertEqual(str(win11_current), "Windows 11（Build 26300）")

    def test_legacy_versions_keep_extended_frame(self) -> None:
        for version, name in [
            (WindowsVersion(6, 3, 9600), "Windows 8.1"),
            (WindowsVersion(6, 2, 9200), "Windows 8"),
            (WindowsVersion(6, 1, 7601), "Windows 7"),
            (WindowsVersion(6, 0, 6002), "Windows Vista"),
        ]:
            with self.subTest(name=name):
                self.assertEqual(version.name, name)
                self.assertFalse(version.is_windows_10)
                self.assertFalse(version.is_windows_11)
                self.assertEqual(version.border_mode, "extended-frame")

    def test_live_version_detection(self) -> None:
        version = get_windows_version()
        self.assertGreaterEqual(version.major, 6)
        self.assertGreater(version.build, 0)
        self.assertEqual(version.name, str(version).split("（")[0])
        if version.major == 10 and version.minor == 0:
            if version.build >= 22000:
                self.assertTrue(version.is_windows_11)
                self.assertEqual(version.border_mode, "dwm-visible-border")
            elif version.build >= 10240:
                self.assertTrue(version.is_windows_10)
                self.assertEqual(version.border_mode, "dpi-system-metrics")


class BorderClippingTests(unittest.TestCase):
    """The DWM border is uniform, but custom client-drawn frames can cover it."""

    def setUp(self) -> None:
        # Geometry measured on a real custom-framed window (SolidCraft):
        # native 1936 x 1089, DWM frame 1922 x 1082, nominal border 1 px.
        self.frame = Rect(422, 201, 2344, 1283)
        self.nominal = BorderThickness(1, 1, 1, 1)

    def test_standard_titlebar_window_keeps_nominal_border_on_every_side(self) -> None:
        # Ordinary Tk/Win32 window: client is 31 px below the frame top, and
        # 1 px inside the other three edges.
        client = Rect(423, 232, 2343, 1282)
        self.assertEqual(
            _clip_border_rects(self.frame, client, self.nominal),
            BorderThickness(1, 1, 1, 1),
        )

    def test_client_drawn_titlebar_covering_top_edge_has_no_top_border(self) -> None:
        # SolidCraft-style custom frame: the client starts at the frame's top
        # edge, so subtracting a top border made it one pixel too tall.
        client = Rect(423, 201, 2343, 1282)
        self.assertEqual(
            _clip_border_rects(self.frame, client, self.nominal),
            BorderThickness(left=1, top=0, right=1, bottom=1),
        )

    def test_client_covering_all_frame_edges_removes_every_border(self) -> None:
        self.assertEqual(
            _clip_border_rects(self.frame, self.frame, self.nominal),
            BorderThickness(0, 0, 0, 0),
        )

    def test_clip_never_exceeds_nominal_and_handles_zero_nominal(self) -> None:
        # A non-client thick frame (client far inside) still subtracts only the
        # nominal DWM border, never the full non-client frame.
        client = Rect(430, 240, 2330, 1260)
        self.assertEqual(
            _clip_border_rects(self.frame, client, self.nominal),
            BorderThickness(1, 1, 1, 1),
        )
        self.assertEqual(
            _clip_border_rects(self.frame, self.frame, BorderThickness()),
            BorderThickness(0, 0, 0, 0),
        )


class ValidationTests(unittest.TestCase):
    def test_accepts_boundary_and_regular_values(self) -> None:
        self.assertEqual(validate_inputs("100", "100", 1920, 1080), (100, 100))
        self.assertEqual(validate_inputs(" 800 ", " 600\n", 1920, 1080), (800, 600))
        self.assertEqual(validate_inputs("00800", "00600"), (800, 600))
        self.assertEqual(validate_inputs("1920", "1080", 1920, 1080), (1920, 1080))

    def test_rejects_empty_and_non_integers(self) -> None:
        for width, height in [
            ("", "600"),
            ("800", ""),
            ("  ", "600"),
            ("abc", "600"),
            ("800.0", "600"),
            ("-800", "600"),
            ("800", "6e2"),
            ("800", "+600"),
            ("８００", "600"),
        ]:
            with self.subTest(width=width, height=height):
                with self.assertRaises(ValidationError):
                    validate_inputs(width, height)

    def test_rejects_below_minimum(self) -> None:
        for width, height in [("99", "600"), ("800", "99"), ("0", "0"), ("-100", "600")]:
            with self.subTest(width=width, height=height):
                with self.assertRaises(ValidationError):
                    validate_inputs(width, height)

    def test_rejects_above_screen_and_absurd_values(self) -> None:
        for width, height in [
            ("1921", "1080"),
            ("1920", "1081"),
            ("99999999999999999999999999", "600"),
            ("800", "9" * 5000),
        ]:
            with self.subTest(width=width[:12], height=height[:12]):
                with self.assertRaises(ValidationError):
                    validate_inputs(width, height, 1920, 1080)

    def test_absurd_value_rejected_even_without_limits(self) -> None:
        with self.assertRaises(ValidationError):
            validate_inputs("9" * 5000, "600")


class MonitorSelectionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.monitors = [
            Monitor(0, 0, 1920, 1080, True, "PRIMARY"),
            Monitor(-2560, 0, 0, 1440, False, "LEFT"),
            Monitor(1920, 0, 4480, 1440, False, "RIGHT"),
        ]

    def test_largest_intersection_wins(self) -> None:
        rect = Rect(-300, 100, 500, 700)  # 300 px on left, 500 px on primary
        self.assertEqual(monitor_for_rect(rect, self.monitors).device, "PRIMARY")
        rect = Rect(-600, 100, 100, 700)  # 600 px on left
        self.assertEqual(monitor_for_rect(rect, self.monitors).device, "LEFT")

    def test_offscreen_rect_falls_back_to_nearest(self) -> None:
        self.assertEqual(monitor_for_rect(Rect(5000, 100, 5200, 300), self.monitors).device, "RIGHT")
        self.assertEqual(monitor_for_rect(Rect(-3500, -500, -3200, -200), self.monitors).device, "LEFT")


class ResizeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        enable_dpi_awareness()
        cls.monitors = get_monitors()
        cls.primary = next((m for m in cls.monitors if m.primary), cls.monitors[0])

    def assert_body_size(self, hwnd: int, width: int, height: int) -> None:
        actual = get_body_rect(hwnd)
        self.assertEqual(
            (actual.width, actual.height),
            (width, height),
            f"window body {actual} does not match requested {width} x {height}",
        )

    def test_resizable_window_gets_exact_body_size_and_position_is_clamped(self) -> None:
        with HelperWindow("resizable", x=120, y=100, width=500, height=400) as helper:
            before_body = get_body_rect(helper.hwnd)
            before_native = get_window_rect(helper.hwnd)
            before_frame = get_extended_frame_rect(helper.hwnd)
            hidden_w = before_native.width - before_frame.width
            hidden_h = before_native.height - before_frame.height
            border = get_border_thickness(helper.hwnd)
            self.assertIsInstance(border, BorderThickness)
            border_w = border.left + border.right
            border_h = border.top + border.bottom
            self.assertGreater(border_w, 0)
            self.assertGreater(border_h, 0)

            result = resize_window(helper.hwnd, 640, 480, settle_seconds=0.25)
            self.assertTrue(result.ok, result)
            self.assertEqual((result.final_rect.width, result.final_rect.height), (640, 480))
            # The window body inside the DWM-drawn border matches exactly.
            self.assert_body_size(helper.hwnd, 640, 480)
            actual = get_body_rect(helper.hwnd)
            frame = get_extended_frame_rect(helper.hwnd)
            # DWM's frame adds the visible border on every side (1 px per side
            # on Windows 11), so a 640 x 480 body has a 642 x 482 frame.
            self.assertEqual(
                (frame.width, frame.height),
                (640 + border_w, 480 + border_h),
            )
            # Window starts inside the primary monitor, so its body top-left is
            # kept. The native rect is still larger by the invisible resize
            # border measured above (7 px left/right and bottom at 100% DPI).
            self.assertEqual((actual.left, actual.top), (before_body.left, before_body.top))
            native = get_window_rect(helper.hwnd)
            self.assertEqual(
                (native.width, native.height),
                (640 + border_w + hidden_w, 480 + border_h + hidden_h),
            )
            self.assertGreater(native.width, actual.width)
            self.assertGreater(native.height, actual.height)
            self.assertEqual(native.left, before_native.left)
            self.assertEqual(native.top, before_native.top)

            # Changing to another size stays exact, including at a smaller size.
            # (Tk itself will not make this titled window narrower than 136 px
            # natively; 160 is comfortably above that.)
            result = resize_window(helper.hwnd, 160, 100, settle_seconds=0.25)
            self.assertTrue(result.ok, result)
            self.assert_body_size(helper.hwnd, 160, 100)

            # A size that would run off the screen keeps the requested body
            # size but shifts the window fully inside the monitor.
            result = resize_window(
                helper.hwnd,
                self.primary.width - 50,
                self.primary.height - 50,
                settle_seconds=0.25,
            )
            self.assertTrue(result.ok, result)
            self.assert_body_size(helper.hwnd, self.primary.width - 50, self.primary.height - 50)
            actual = get_body_rect(helper.hwnd)
            self.assertGreaterEqual(actual.left, self.primary.left)
            self.assertGreaterEqual(actual.top, self.primary.top)
            self.assertLessEqual(actual.right, self.primary.right)
            self.assertLessEqual(actual.bottom, self.primary.bottom)

            # Shrinking again after being at the screen edge still gives the
            # exact body size (position may legitimately stay near the edge).
            result = resize_window(helper.hwnd, 700, 500, settle_seconds=0.25)
            self.assertTrue(result.ok, result)
            self.assert_body_size(helper.hwnd, 700, 500)

    def test_visible_border_measurement_depends_on_windows_version(self) -> None:
        win11 = WindowsVersion(10, 0, 22631)
        win10 = WindowsVersion(10, 0, 19045)
        win7 = WindowsVersion(6, 1, 7601)
        with HelperWindow("resizable", x=130, y=110, width=500, height=400) as helper:
            border_11 = get_border_thickness(helper.hwnd, win11)
            border_10 = get_border_thickness(helper.hwnd, win10)
            border_legacy = get_border_thickness(helper.hwnd, win7)

            # Windows 11 uses the DWM border attribute, Windows 10 the
            # DPI-aware system metrics; on a standard bordered window they
            # agree (1 px on every side at 100% DPI).
            self.assertGreater(border_11.left + border_11.right, 0)
            self.assertEqual(border_10, border_11)

            # Legacy versions keep DWM's extended frame untouched.
            self.assertEqual(border_legacy, BorderThickness(0, 0, 0, 0))

            body_11 = get_body_rect(helper.hwnd, win11)
            legacy = get_body_rect(helper.hwnd, win7)
            self.assertEqual(legacy.width, body_11.width + border_11.left + border_11.right)
            self.assertEqual(legacy.height, body_11.height + border_11.top + border_11.bottom)

    def test_windows_10_measurement_path_gives_exact_body_size(self) -> None:
        win10 = WindowsVersion(10, 0, 19045)
        with HelperWindow("resizable", x=140, y=120, width=500, height=400) as helper:
            result = resize_window(
                helper.hwnd, 700, 500, settle_seconds=0.3, version=win10
            )
            self.assertTrue(result.ok, result)
            body = get_body_rect(helper.hwnd, win10)
            frame = get_extended_frame_rect(helper.hwnd)
            border = get_border_thickness(helper.hwnd, win10)
            self.assertEqual((body.width, body.height), (700, 500))
            self.assertEqual(
                (frame.width, frame.height),
                (
                    700 + border.left + border.right,
                    500 + border.top + border.bottom,
                ),
            )

    def test_fixed_window_is_reported_unchanged(self) -> None:
        with HelperWindow("fixed", x=150, y=120, width=360, height=220) as helper:
            before = get_window_rect(helper.hwnd)
            result = resize_window(helper.hwnd, 640, 480, settle_seconds=0.25)
            self.assertFalse(result.ok)
            self.assertEqual(result.code, "fixed")
            self.assertIn("固定大小", result.message)
            after = get_window_rect(helper.hwnd)
            self.assertEqual((after.left, after.top, after.width, after.height),
                             (before.left, before.top, before.width, before.height))

    def test_minimum_size_constraint_is_rolled_back(self) -> None:
        with HelperWindow("minsize", x=180, y=140, width=520, height=420) as helper:
            before = get_window_rect(helper.hwnd)
            result = resize_window(helper.hwnd, 150, 150, settle_seconds=0.3)
            self.assertFalse(result.ok)
            self.assertEqual(result.code, "rejected")
            self.assertTrue(result.restored)
            after = get_window_rect(helper.hwnd)
            self.assertEqual((after.left, after.top, after.width, after.height),
                             (before.left, before.top, before.width, before.height))
            self.assertEqual((result.final_rect.width, result.final_rect.height) > (150, 150), True)

            # The same window still resizes fine to a permitted size.
            result = resize_window(helper.hwnd, 700, 560, settle_seconds=0.3)
            self.assertTrue(result.ok, result)
            after = get_body_rect(helper.hwnd)
            self.assertEqual((after.width, after.height), (700, 560))

    def test_window_that_snaps_back_is_detected_and_rolled_back(self) -> None:
        with HelperWindow("reset", x=200, y=160, width=520, height=420) as helper:
            before = get_window_rect(helper.hwnd)
            result = resize_window(helper.hwnd, 700, 500, settle_seconds=0.6)
            self.assertFalse(result.ok)
            self.assertEqual(result.code, "rejected")
            self.assertTrue(result.restored)
            after = get_window_rect(helper.hwnd)
            self.assertEqual((after.left, after.top, after.width, after.height),
                             (before.left, before.top, before.width, before.height))

    def test_maximized_window_is_restored_then_resized(self) -> None:
        with HelperWindow("maximized", x=220, y=180, width=520, height=420) as helper:
            self.assertTrue(helper.zoomed_at_start)
            self.assertTrue(is_zoomed(helper.hwnd))
            result = resize_window(helper.hwnd, 700, 500, settle_seconds=0.3)
            self.assertTrue(result.ok, result)
            self.assertFalse(is_zoomed(helper.hwnd))
            actual = get_body_rect(helper.hwnd)
            self.assertEqual((actual.width, actual.height), (700, 500))
            bounds = monitor_for_rect(actual, self.monitors)
            self.assertGreaterEqual(actual.left, bounds.left)
            self.assertGreaterEqual(actual.top, bounds.top)
            self.assertLessEqual(actual.right, bounds.right)
            self.assertLessEqual(actual.bottom, bounds.bottom)

    def test_failed_resize_remaximizes_window(self) -> None:
        with HelperWindow("maxminsize", x=240, y=200, width=520, height=420) as helper:
            self.assertTrue(is_zoomed(helper.hwnd))
            result = resize_window(helper.hwnd, 150, 150, settle_seconds=0.3)
            self.assertFalse(result.ok)
            self.assertEqual(result.code, "rejected")
            self.assertTrue(result.restored, result.message)
            self.assertTrue(is_zoomed(helper.hwnd))

    def test_too_large_for_target_monitor_changes_nothing(self) -> None:
        with HelperWindow("resizable", x=260, y=220, width=520, height=420) as helper:
            before = get_window_rect(helper.hwnd)
            result = resize_window(
                helper.hwnd, self.primary.width + 1, 600, settle_seconds=0.2
            )
            self.assertFalse(result.ok)
            self.assertEqual(result.code, "too_large")
            after = get_window_rect(helper.hwnd)
            self.assertEqual((after.left, after.top, after.width, after.height),
                             (before.left, before.top, before.width, before.height))

    def test_iconic_window_is_not_touched(self) -> None:
        with HelperWindow("resizable", x=280, y=240, width=520, height=420) as helper:
            before = get_window_rect(helper.hwnd)
            user32.ShowWindow(helper.hwnd, 6)  # SW_MINIMIZE
            time.sleep(0.25)
            result = resize_window(helper.hwnd, 640, 480, settle_seconds=0.2)
            self.assertFalse(result.ok)
            self.assertEqual(result.code, "minimized")

    def test_resolve_rejects_shell_and_own_windows(self) -> None:
        # Desktop background is never a resize target.
        point = (self.primary.right - 5, self.primary.bottom // 2)
        hwnd, reason = resolve_target_window(*point, own_pid=0)
        if hwnd and reason == "ok":
            # The exact taskbar/desktop window depends on Windows version and
            # which monitor hosts the taskbar; whatever is resolved must at
            # least not be one of the shell window classes.
            self.assertNotIn(
                get_class_name(hwnd), {"Progman", "WorkerW", "Shell_TrayWnd"}
            )
        else:
            self.assertEqual(hwnd, 0)
            self.assertIn(reason, {"shell", "gone", "cloaked", "small"})


if __name__ == "__main__":
    unittest.main(verbosity=2)
