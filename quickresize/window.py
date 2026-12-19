"""Windows API helpers used by QuickResize.

All coordinates and sizes handled here are physical pixels (the process opts
into per-monitor DPI awareness before Tk is created).
"""

from __future__ import annotations

import ctypes
import sys
import time
from ctypes import wintypes
from dataclasses import dataclass

user32 = ctypes.WinDLL("user32", use_last_error=True)
try:
    dwmapi = ctypes.WinDLL("dwmapi", use_last_error=True)
except OSError:  # pragma: no cover - dwmapi exists on every supported Windows
    dwmapi = None

LRESULT = ctypes.c_ssize_t
LONG_PTR = ctypes.c_ssize_t

GWL_STYLE = -16
WS_THICKFRAME = 0x00040000
WS_DLGFRAME = 0x00400000
WS_BORDER = 0x00800000
GA_ROOT = 2

SM_CXBORDER = 5
SM_CYBORDER = 6

SW_HIDE = 0
SW_SHOWNOACTIVATE = 4
SW_RESTORE = 9
SW_MAXIMIZE = 3

SWP_NOSIZE = 0x0001
SWP_NOMOVE = 0x0002
SWP_NOZORDER = 0x0004
SWP_NOACTIVATE = 0x0010
SWP_SHOWWINDOW = 0x0040
HWND_TOPMOST = -1

MONITORINFOF_PRIMARY = 0x0001
MONITOR_DEFAULTTONEAREST = 2
DWMWA_EXTENDED_FRAME_BOUNDS = 9
DWMWA_CLOAKED = 14
DWMWA_VISIBLE_FRAME_BORDER_THICKNESS = 37

ERROR_ACCESS_DENIED = 5

# How long to wait for a window procedure to settle after a resize request.
SETTLE_SECONDS = 0.18
RESTORE_SETTLE_SECONDS = 0.10

# Windows that make up the shell/desktop and must never be resize targets.
SHELL_CLASS_NAMES = {
    "Progman",
    "WorkerW",
    "Shell_TrayWnd",
    "Shell_SecondaryTrayWnd",
    "Windows.UI.Core.CoreWindow",
    "MultitaskingViewFrame",
    "ForegroundStaging",
    "XamlExplorerHostIslandWindow",
    "TaskListThumbnailWnd",
    "DV2ControlHost",
    "SysShadow",
    "tooltips_class32",
    "#32768",  # system menu
}


class RECT(ctypes.Structure):
    _fields_ = [
        ("left", wintypes.LONG),
        ("top", wintypes.LONG),
        ("right", wintypes.LONG),
        ("bottom", wintypes.LONG),
    ]


class POINT(ctypes.Structure):
    _fields_ = [("x", wintypes.LONG), ("y", wintypes.LONG)]


class MONITORINFOEXW(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("rcMonitor", RECT),
        ("rcWork", RECT),
        ("dwFlags", wintypes.DWORD),
        ("szDevice", wintypes.WCHAR * 32),
    ]


class OSVERSIONINFOW(ctypes.Structure):
    _fields_ = [
        ("dwOSVersionInfoSize", wintypes.DWORD),
        ("dwMajorVersion", wintypes.DWORD),
        ("dwMinorVersion", wintypes.DWORD),
        ("dwBuildNumber", wintypes.DWORD),
        ("dwPlatformId", wintypes.DWORD),
        ("szCSDVersion", wintypes.WCHAR * 128),
    ]


MONITORENUMPROC = ctypes.WINFUNCTYPE(
    wintypes.BOOL,
    wintypes.HMONITOR,
    wintypes.HDC,
    ctypes.POINTER(RECT),
    wintypes.LPARAM,
)

# ---- function prototypes -------------------------------------------------

user32.EnumDisplayMonitors.argtypes = [
    wintypes.HWND,
    wintypes.HDC,
    MONITORENUMPROC,
    wintypes.LPARAM,
]
user32.EnumDisplayMonitors.restype = wintypes.BOOL

user32.GetMonitorInfoW.argtypes = [wintypes.HMONITOR, ctypes.POINTER(MONITORINFOEXW)]
user32.GetMonitorInfoW.restype = wintypes.BOOL

user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(RECT)]
user32.GetWindowRect.restype = wintypes.BOOL

user32.GetClientRect.argtypes = [wintypes.HWND, ctypes.POINTER(RECT)]
user32.GetClientRect.restype = wintypes.BOOL

user32.ClientToScreen.argtypes = [wintypes.HWND, ctypes.POINTER(POINT)]
user32.ClientToScreen.restype = wintypes.BOOL

user32.WindowFromPoint.argtypes = [POINT]
user32.WindowFromPoint.restype = wintypes.HWND

user32.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
user32.GetAncestor.restype = wintypes.HWND

user32.SetWindowPos.argtypes = [
    wintypes.HWND,
    wintypes.HWND,
    ctypes.c_int,
    ctypes.c_int,
    ctypes.c_int,
    ctypes.c_int,
    wintypes.UINT,
]
user32.SetWindowPos.restype = wintypes.BOOL

user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
user32.ShowWindow.restype = wintypes.BOOL

user32.IsWindow.argtypes = [wintypes.HWND]
user32.IsWindow.restype = wintypes.BOOL

user32.IsWindowVisible.argtypes = [wintypes.HWND]
user32.IsWindowVisible.restype = wintypes.BOOL

user32.IsIconic.argtypes = [wintypes.HWND]
user32.IsIconic.restype = wintypes.BOOL

user32.IsZoomed.argtypes = [wintypes.HWND]
user32.IsZoomed.restype = wintypes.BOOL

user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
user32.GetWindowTextLengthW.restype = ctypes.c_int

user32.GetWindowTextW.argtypes = [
    wintypes.HWND,
    wintypes.LPWSTR,
    ctypes.c_int,
]
user32.GetWindowTextW.restype = ctypes.c_int

user32.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
user32.GetClassNameW.restype = ctypes.c_int

user32.GetWindowThreadProcessId.argtypes = [
    wintypes.HWND,
    ctypes.POINTER(wintypes.DWORD),
]
user32.GetWindowThreadProcessId.restype = wintypes.DWORD

_get_window_long = getattr(user32, "GetWindowLongPtrW", user32.GetWindowLongW)
_get_window_long.argtypes = [wintypes.HWND, ctypes.c_int]
_get_window_long.restype = LONG_PTR

user32.GetSystemMetrics.argtypes = [ctypes.c_int]
user32.GetSystemMetrics.restype = ctypes.c_int

# Windows 10 1607+ only; callers guard against None for older systems.
_get_dpi_for_window = getattr(user32, "GetDpiForWindow", None)
if _get_dpi_for_window is not None:
    _get_dpi_for_window.argtypes = [wintypes.HWND]
    _get_dpi_for_window.restype = wintypes.UINT

_get_metrics_for_dpi = getattr(user32, "GetSystemMetricsForDpi", None)
if _get_metrics_for_dpi is not None:
    _get_metrics_for_dpi.argtypes = [ctypes.c_int, wintypes.UINT]
    _get_metrics_for_dpi.restype = ctypes.c_int

kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
kernel32.GetCurrentProcessId.argtypes = []
kernel32.GetCurrentProcessId.restype = wintypes.DWORD

try:
    ntdll = ctypes.WinDLL("ntdll")
    ntdll.RtlGetVersion.argtypes = [ctypes.POINTER(OSVERSIONINFOW)]
    ntdll.RtlGetVersion.restype = ctypes.c_long
except (AttributeError, OSError):  # pragma: no cover
    ntdll = None

shell32 = ctypes.WinDLL("shell32", use_last_error=True)
shell32.ShellExecuteW.argtypes = [
    wintypes.HWND,
    wintypes.LPCWSTR,
    wintypes.LPCWSTR,
    wintypes.LPCWSTR,
    wintypes.LPCWSTR,
    ctypes.c_int,
]
shell32.ShellExecuteW.restype = ctypes.c_void_p

if dwmapi is not None:
    dwmapi.DwmGetWindowAttribute.argtypes = [
        wintypes.HWND,
        wintypes.DWORD,
        wintypes.LPVOID,
        wintypes.DWORD,
    ]
    dwmapi.DwmGetWindowAttribute.restype = ctypes.c_long


# ---- data types ----------------------------------------------------------


@dataclass(frozen=True)
class Rect:
    left: int
    top: int
    right: int
    bottom: int

    @property
    def width(self) -> int:
        return self.right - self.left

    @property
    def height(self) -> int:
        return self.bottom - self.top

    @property
    def center(self) -> tuple[int, int]:
        return ((self.left + self.right) // 2, (self.top + self.bottom) // 2)


@dataclass(frozen=True)
class BorderThickness:
    """Effective border per side between DWM's frame and the window body.

    This is the OS-version-dependent visible border, clipped per side so that
    client-side-decorated windows which draw their own title bar into the
    frame edge are not charged a border on that side.
    """

    left: int = 0
    top: int = 0
    right: int = 0
    bottom: int = 0

    def __bool__(self) -> bool:
        return any((self.left, self.top, self.right, self.bottom))


@dataclass(frozen=True)
class WindowsVersion:
    major: int
    minor: int
    build: int
    platform_id: int = 2

    @property
    def name(self) -> str:
        if self.major == 10 and self.minor == 0:
            if self.build >= 22000:
                return "Windows 11"
            if self.build >= 10240:
                return "Windows 10"
        if self.major == 6:
            legacy = {3: "Windows 8.1", 2: "Windows 8", 1: "Windows 7", 0: "Windows Vista"}
            if self.minor in legacy:
                return legacy[self.minor]
        return f"Windows {self.major}.{self.minor}"

    @property
    def is_windows_11(self) -> bool:
        # Windows 11 shares major 10 / minor 0 with Windows 10; build 22000 is
        # the first Windows 11 release (21H2).
        return self.major == 10 and self.minor == 0 and self.build >= 22000

    @property
    def is_windows_10(self) -> bool:
        return self.major == 10 and self.minor == 0 and 10240 <= self.build < 22000

    @property
    def border_mode(self) -> str:
        """How the visible frame border must be measured on this version.

        * Windows 11: DWM reports the thickness it draws around the window
          (DPI dependent, normally 1 px).
        * Windows 10: the DWM attribute does not exist; the DPI-aware system
          border metrics (SM_CXBORDER / SM_CYBORDER) give the visible 1 px line.
        * Older systems: DWM's extended frame is used as-is.
        """
        if self.is_windows_11:
            return "dwm-visible-border"
        if self.is_windows_10:
            return "dpi-system-metrics"
        return "extended-frame"

    def __str__(self) -> str:
        return f"{self.name}（Build {self.build}）"


@dataclass(frozen=True)
class Monitor:
    left: int
    top: int
    right: int
    bottom: int
    primary: bool
    device: str = ""

    @property
    def width(self) -> int:
        return self.right - self.left

    @property
    def height(self) -> int:
        return self.bottom - self.top

    def intersection_area(self, rect: Rect) -> int:
        w = min(rect.right, self.right) - max(rect.left, self.left)
        h = min(rect.bottom, self.bottom) - max(rect.top, self.top)
        return w * h if w > 0 and h > 0 else 0

    def distance_sq(self, x: int, y: int) -> int:
        dx = 0
        if x < self.left:
            dx = self.left - x
        elif x > self.right:
            dx = x - self.right
        dy = 0
        if y < self.top:
            dy = self.top - y
        elif y > self.bottom:
            dy = y - self.bottom
        return dx * dx + dy * dy


@dataclass(frozen=True)
class _FrameInsets:
    """Difference between the native window rect and what is actually visible.

    Windows 10/11 draws an invisible resize border outside the visible frame.
    ``GetWindowRect`` / ``SetWindowPos`` include that border, while DWM's
    extended frame bounds do not.
    """

    left: int
    top: int
    right: int
    bottom: int


@dataclass(frozen=True)
class ResizeResult:
    ok: bool
    code: str
    message: str = ""
    final_rect: Rect | None = None
    restored: bool = True


# ---- DPI -----------------------------------------------------------------


def enable_dpi_awareness() -> str:
    """Opt into per-monitor DPI awareness. Call before creating the Tk root."""
    try:
        set_context = user32.SetProcessDpiAwarenessContext
        set_context.argtypes = [ctypes.c_void_p]
        set_context.restype = wintypes.BOOL
        # DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2 == (HANDLE)-4
        if set_context(ctypes.c_void_p(-4)):
            return "per-monitor-v2"
    except (AttributeError, OSError):
        pass
    try:
        shcore = ctypes.WinDLL("shcore", use_last_error=True)
        shcore.SetProcessDpiAwareness.argtypes = [ctypes.c_int]
        shcore.SetProcessDpiAwareness.restype = ctypes.c_long
        if shcore.SetProcessDpiAwareness(2) == 0:
            return "per-monitor"
    except (AttributeError, OSError):
        pass
    try:
        if user32.SetProcessDPIAware():
            return "system"
    except (AttributeError, OSError):
        pass
    return "unaware"


# ---- Windows version -----------------------------------------------------


def get_windows_version() -> WindowsVersion:
    """Return the real Windows version.

    ``GetVersionEx`` and ``platform.release()`` can report Windows 10 on
    Windows 11 for unmanifested executables, so ``RtlGetVersion`` is used: it
    always returns the true major/minor/build numbers.
    """
    if ntdll is not None:
        info = OSVERSIONINFOW()
        info.dwOSVersionInfoSize = ctypes.sizeof(OSVERSIONINFOW)
        try:
            status = ntdll.RtlGetVersion(ctypes.byref(info))
            if status == 0:
                return WindowsVersion(
                    major=int(info.dwMajorVersion),
                    minor=int(info.dwMinorVersion),
                    build=int(info.dwBuildNumber),
                    platform_id=int(info.dwPlatformId),
                )
        except OSError:
            pass
    # Fallback: Python's own version tuple.
    v = sys.getwindowsversion()
    return WindowsVersion(int(v.major), int(v.minor), int(v.build), int(v.platform))


# ---- monitors ------------------------------------------------------------


def get_monitors() -> list[Monitor]:
    monitors: list[Monitor] = []

    @MONITORENUMPROC
    def _callback(hmonitor, _hdc, _rect, _data):
        info = MONITORINFOEXW()
        info.cbSize = ctypes.sizeof(MONITORINFOEXW)
        if user32.GetMonitorInfoW(hmonitor, ctypes.byref(info)):
            rc = info.rcMonitor
            monitors.append(
                Monitor(
                    left=rc.left,
                    top=rc.top,
                    right=rc.right,
                    bottom=rc.bottom,
                    primary=bool(info.dwFlags & MONITORINFOF_PRIMARY),
                    device=info.szDevice,
                )
            )
        return True

    user32.EnumDisplayMonitors(None, None, _callback, 0)
    if not monitors:
        # Extremely defensive fallback: metrics of the primary display.
        w = user32.GetSystemMetrics(0) or 1024
        h = user32.GetSystemMetrics(1) or 768
        monitors.append(Monitor(0, 0, w, h, True, "PRIMARY"))
    return monitors


def primary_monitor(monitors: list[Monitor] | None = None) -> Monitor:
    monitors = monitors or get_monitors()
    for monitor in monitors:
        if monitor.primary:
            return monitor
    return monitors[0]


def monitor_for_rect(rect: Rect, monitors: list[Monitor] | None = None) -> Monitor:
    """Return the monitor on which the window has the largest visible area."""
    monitors = monitors or get_monitors()
    best = max(monitors, key=lambda m: m.intersection_area(rect))
    if best.intersection_area(rect) > 0:
        return best
    cx, cy = rect.center
    return min(monitors, key=lambda m: m.distance_sq(cx, cy))


def monitor_for_point(x: int, y: int, monitors: list[Monitor] | None = None) -> Monitor:
    monitors = monitors or get_monitors()
    for monitor in monitors:
        if monitor.left <= x < monitor.right and monitor.top <= y < monitor.bottom:
            return monitor
    return min(monitors, key=lambda m: m.distance_sq(x, y))


# ---- window inspection ---------------------------------------------------


def get_current_process_id() -> int:
    return int(kernel32.GetCurrentProcessId())


def get_root_window(hwnd: int) -> int:
    if not hwnd:
        return 0
    root = user32.GetAncestor(hwnd, GA_ROOT)
    return int(root or hwnd)


def is_window(hwnd: int) -> bool:
    return bool(hwnd) and bool(user32.IsWindow(hwnd))


def get_window_rect(hwnd: int) -> Rect | None:
    """Return the native window rectangle (includes the invisible DWM border)."""
    rc = RECT()
    if not user32.GetWindowRect(hwnd, ctypes.byref(rc)):
        return None
    return Rect(rc.left, rc.top, rc.right, rc.bottom)


def get_client_rect(hwnd: int) -> Rect | None:
    """Return the client area rectangle in physical screen coordinates."""
    rc = RECT()
    if not user32.GetClientRect(hwnd, ctypes.byref(rc)):
        return None
    width = rc.right - rc.left
    height = rc.bottom - rc.top
    if width <= 0 or height <= 0:
        return Rect(0, 0, 0, 0)
    origin = POINT(0, 0)
    if not user32.ClientToScreen(hwnd, ctypes.byref(origin)):
        return None
    return Rect(origin.x, origin.y, origin.x + width, origin.y + height)


def get_extended_frame_rect(hwnd: int) -> Rect | None:
    """Return DWM's on-screen frame bounds.

    On Windows 10/11 a resizable window has an invisible resize border of
    roughly 7 px on the left, right and bottom. ``GetWindowRect`` includes it,
    so a window set to 700 x 500 natively only looks about 686 x 493. DWM's
    extended frame bounds exclude that invisible border.

    The returned rectangle still includes the visible outer frame border that
    DWM draws around the window (1 px per side on Windows 11 by default). Use
    :func:`get_body_rect` for the window area inside that border.
    """
    if dwmapi is not None:
        rc = RECT()
        hr = dwmapi.DwmGetWindowAttribute(
            hwnd,
            DWMWA_EXTENDED_FRAME_BOUNDS,
            ctypes.byref(rc),
            ctypes.sizeof(rc),
        )
        if hr == 0:
            frame = Rect(rc.left, rc.top, rc.right, rc.bottom)
            if frame.width > 0 and frame.height > 0:
                return frame
    return get_window_rect(hwnd)


def _dwm_border_thickness_px(hwnd: int) -> int | None:
    """Windows 11: ask DWM how thick the border it draws is (per side)."""
    if dwmapi is None:
        return None
    thickness = wintypes.UINT(0)
    hr = dwmapi.DwmGetWindowAttribute(
        hwnd,
        DWMWA_VISIBLE_FRAME_BORDER_THICKNESS,
        ctypes.byref(thickness),
        ctypes.sizeof(thickness),
    )
    if hr != 0:
        return None
    return max(0, int(thickness.value))


def _system_border_thickness(hwnd: int) -> BorderThickness:
    """Windows 10: visible 1 px line measured with DPI-aware system metrics.

    ``DWMWA_VISIBLE_FRAME_BORDER_THICKNESS`` does not exist before Windows 11.
    The horizontal and vertical border metrics give the visible outline there;
    a window without a border style has no such outline.
    """
    style = get_window_style(hwnd)
    if not (style & (WS_BORDER | WS_DLGFRAME)):
        return BorderThickness()

    dpi = 96
    if _get_dpi_for_window is not None:
        try:
            window_dpi = int(_get_dpi_for_window(hwnd))
            if window_dpi > 0:
                dpi = window_dpi
        except OSError:
            pass

    def metric(index: int) -> int:
        if _get_metrics_for_dpi is not None:
            try:
                value = int(_get_metrics_for_dpi(index, dpi))
                if value >= 0:
                    return value
            except OSError:
                pass
        return int(user32.GetSystemMetrics(index))

    horizontal = max(0, metric(SM_CXBORDER))  # left / right
    vertical = max(0, metric(SM_CYBORDER))  # top / bottom
    return BorderThickness(horizontal, vertical, horizontal, vertical)


def _nominal_border_thickness(
    hwnd: int, version: WindowsVersion
) -> BorderThickness:
    """OS-version-dependent border reported by DWM or system metrics."""
    mode = version.border_mode

    if mode == "dwm-visible-border":
        thickness = _dwm_border_thickness_px(hwnd)
        if thickness is not None:
            return BorderThickness(thickness, thickness, thickness, thickness)
        # Attribute unexpectedly unavailable (for example DWM composition
        # disabled): fall back to the same DPI-aware metrics as Windows 10.
        return _system_border_thickness(hwnd)

    if mode == "dpi-system-metrics":
        return _system_border_thickness(hwnd)

    return BorderThickness()


def _clip_border_rects(
    frame: Rect, client: Rect, nominal: BorderThickness
) -> BorderThickness:
    """Limit each nominal border side to the gap left outside the client area."""
    if not nominal:
        return BorderThickness()

    def clamp(gap: int, limit: int) -> int:
        return max(0, min(limit, gap))

    return BorderThickness(
        left=clamp(client.left - frame.left, nominal.left),
        top=clamp(client.top - frame.top, nominal.top),
        right=clamp(frame.right - client.right, nominal.right),
        bottom=clamp(frame.bottom - client.bottom, nominal.bottom),
    )


def _clip_border_to_client(
    hwnd: int, frame: Rect, nominal: BorderThickness
) -> BorderThickness:
    """Limit each side's border to the gap DWM leaves outside the client area.

    The DWM border attribute describes the border DWM *can* draw, uniformly on
    all four sides. Client-side-decorated windows (for example Tauri apps such
    as SolidCraft) draw their own title bar and extend their client area all
    the way to the top edge of the DWM frame. Their top gap is 0 px while the
    left, right and bottom gaps are still 1 px. Subtracting the uniform 1 px
    on top would make the actual client area (the visible window body) one
    pixel too tall.

    On ordinary windows with a system title bar the client top is far below
    the frame top, so the clamp keeps the nominal border there. The same clamp
    handles any side a custom frame lets its client cover.
    """
    if not nominal:
        return BorderThickness()
    client = get_client_rect(hwnd)
    if client is None or client.width <= 0 or client.height <= 0:
        return nominal
    return _clip_border_rects(frame, client, nominal)


def get_border_thickness(
    hwnd: int,
    version: WindowsVersion | None = None,
    *,
    frame: Rect | None = None,
) -> BorderThickness:
    """Return the effective outer border thickness per side.

    * Windows 11 measures the nominal DWM border with
      ``DWMWA_VISIBLE_FRAME_BORDER_THICKNESS`` (1 px per side at 100% DPI).
    * Windows 10 uses DPI-aware ``SM_CXBORDER`` / ``SM_CYBORDER`` metrics,
      because the DWM attribute is not available there.
    * Older Windows versions have no extra DWM outline inside the extended
      frame, so nothing is subtracted.

    The nominal thickness is then clipped per side against the real client
    rectangle (see :func:`_clip_border_to_client`), because windows with a
    custom client-drawn title bar can occupy part of that border area.
    """
    version = version or get_windows_version()
    nominal = _nominal_border_thickness(hwnd, version)
    if not nominal:
        return nominal
    if frame is None:
        frame = get_extended_frame_rect(hwnd)
    if frame is None:
        return nominal
    return _clip_border_to_client(hwnd, frame, nominal)


def get_body_rect(hwnd: int, version: WindowsVersion | None = None) -> Rect | None:
    """Return the window body: the DWM frame minus its effective border.

    The nominal border thickness is chosen according to the detected Windows
    version and clipped per side against the client area (see
    :func:`get_border_thickness`). This body region - for client-side-decorated
    windows, the client area itself - is what QuickResize matches to the
    requested width and height.
    """
    frame = get_extended_frame_rect(hwnd)
    if frame is None:
        return None
    border = get_border_thickness(hwnd, version, frame=frame)
    body = _body_from_frame(frame, border)
    if body.width > 0 and body.height > 0:
        return body
    return frame


def get_window_title(hwnd: int) -> str:
    length = user32.GetWindowTextLengthW(hwnd)
    if length <= 0:
        return ""
    buffer = ctypes.create_unicode_buffer(length + 2)
    user32.GetWindowTextW(hwnd, buffer, len(buffer))
    return buffer.value


def get_class_name(hwnd: int) -> str:
    buffer = ctypes.create_unicode_buffer(256)
    user32.GetClassNameW(hwnd, buffer, len(buffer))
    return buffer.value


def get_window_pid(hwnd: int) -> int:
    pid = wintypes.DWORD(0)
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    return int(pid.value)


def get_window_style(hwnd: int) -> int:
    ctypes.set_last_error(0)
    return int(_get_window_long(hwnd, GWL_STYLE))


def is_window_cloaked(hwnd: int) -> bool:
    if dwmapi is None:
        return False
    cloaked = wintypes.DWORD(0)
    hr = dwmapi.DwmGetWindowAttribute(
        hwnd, DWMWA_CLOAKED, ctypes.byref(cloaked), ctypes.sizeof(cloaked)
    )
    return hr == 0 and cloaked.value != 0


def is_iconic(hwnd: int) -> bool:
    return bool(user32.IsIconic(hwnd))


def is_zoomed(hwnd: int) -> bool:
    return bool(user32.IsZoomed(hwnd))


def window_from_point(x: int, y: int) -> int:
    return int(user32.WindowFromPoint(POINT(int(x), int(y))) or 0)


def show_topmost_window(hwnd: int, rect: Rect) -> bool:
    """Place a native window at absolute physical pixels and show it topmost.

    Tk's own geometry strings interpret negative offsets relative to the right
    or bottom screen edge, which is wrong for monitors left of / above the
    primary display. Native placement avoids that ambiguity.
    """
    return bool(
        user32.SetWindowPos(
            hwnd,
            wintypes.HWND(HWND_TOPMOST),
            rect.left,
            rect.top,
            rect.width,
            rect.height,
            SWP_NOACTIVATE | SWP_SHOWWINDOW,
        )
    )


def hide_window(hwnd: int) -> None:
    user32.ShowWindow(hwnd, SW_HIDE)


def open_url(url: str) -> bool:
    """Open an http(s) URL with the user's default browser via ShellExecute.

    Using the shell directly avoids pulling Python's ``webbrowser``, ``urllib``
    and ``ssl`` modules into the packaged executable.
    """
    try:
        result = shell32.ShellExecuteW(None, "open", url, None, None, 1)
    except OSError:
        return False
    return int(result or 0) > 32


def resolve_target_window(x: int, y: int, own_pid: int | None = None) -> tuple[int, str]:
    """Resolve a screen point to a selectable top-level application window.

    Returns ``(hwnd, reason)``. When no usable window is found ``hwnd`` is 0 and
    ``reason`` is one of ``gone``, ``own``, ``shell``, ``cloaked`` or ``small``.
    """
    hwnd = window_from_point(x, y)
    if not hwnd:
        return 0, "gone"
    hwnd = get_root_window(hwnd)
    if not is_window(hwnd) or not user32.IsWindowVisible(hwnd):
        return 0, "gone"

    if own_pid is None:
        own_pid = get_current_process_id()
    if get_window_pid(hwnd) == own_pid:
        return 0, "own"
    class_name = get_class_name(hwnd)
    if class_name in SHELL_CLASS_NAMES:
        return 0, "shell"
    if is_window_cloaked(hwnd):
        return 0, "cloaked"
    rect = get_window_rect(hwnd)
    if rect is None or rect.width <= 0 or rect.height <= 0:
        return 0, "small"
    return hwnd, "ok"


# ---- resizing ------------------------------------------------------------


def describe_window(hwnd: int) -> tuple[str, str]:
    """Return (display title, class name) for a top-level window."""
    title = get_window_title(hwnd).strip()
    class_name = get_class_name(hwnd)
    return (title or class_name or "所选窗口"), class_name


def _set_window_rect(hwnd: int, rect: Rect) -> bool:
    ctypes.set_last_error(0)
    return bool(
        user32.SetWindowPos(
            hwnd,
            None,
            rect.left,
            rect.top,
            rect.width,
            rect.height,
            SWP_NOZORDER | SWP_NOACTIVATE,
        )
    )


def _is_original_placement(hwnd: int, rect: Rect, was_maximized: bool) -> bool:
    if not is_window(hwnd):
        return False
    if was_maximized:
        return is_zoomed(hwnd)
    current = get_window_rect(hwnd)
    return current == rect


def _restore_original(hwnd: int, rect: Rect, was_maximized: bool) -> bool:
    """Put a window back to the placement captured before a failed attempt.

    If the failed request changed nothing (for example access was denied),
    the window already matches its original placement and is left alone.
    """
    if not is_window(hwnd):
        return False
    if _is_original_placement(hwnd, rect, was_maximized):
        return True
    _set_window_rect(hwnd, rect)
    if was_maximized:
        user32.ShowWindow(hwnd, SW_MAXIMIZE)
        time.sleep(RESTORE_SETTLE_SECONDS)
        return is_window(hwnd) and is_zoomed(hwnd)
    time.sleep(RESTORE_SETTLE_SECONDS)
    return _is_original_placement(hwnd, rect, was_maximized)


def _placed_rect(current: Rect, width: int, height: int, monitor: Monitor) -> Rect:
    """Keep the current top-left corner, shifting the window only if needed."""
    x, y = current.left, current.top
    if x < monitor.left:
        x = monitor.left
    if x + width > monitor.right:
        x = monitor.right - width
    if y < monitor.top:
        y = monitor.top
    if y + height > monitor.bottom:
        y = monitor.bottom - height
    return Rect(x, y, x + width, y + height)


def _frame_insets(native: Rect, visible: Rect) -> _FrameInsets:
    """Measure how far the native window rect extends past the visible frame."""
    return _FrameInsets(
        left=max(0, visible.left - native.left),
        top=max(0, visible.top - native.top),
        right=max(0, native.right - visible.right),
        bottom=max(0, native.bottom - visible.bottom),
    )


def _frame_to_window_rect(frame: Rect, insets: _FrameInsets) -> Rect:
    """Expand a desired DWM frame rect to the native rect SetWindowPos expects."""
    return Rect(
        left=frame.left - insets.left,
        top=frame.top - insets.top,
        right=frame.right + insets.right,
        bottom=frame.bottom + insets.bottom,
    )


def _body_from_frame(frame: Rect, border: BorderThickness) -> Rect:
    """Strip the DWM-drawn outer border from an extended frame rectangle."""
    return Rect(
        frame.left + border.left,
        frame.top + border.top,
        frame.right - border.right,
        frame.bottom - border.bottom,
    )


def _frame_from_body(body: Rect, border: BorderThickness) -> Rect:
    """Expand a desired body rectangle by the DWM-drawn outer border."""
    return Rect(
        body.left - border.left,
        body.top - border.top,
        body.right + border.right,
        body.bottom + border.bottom,
    )


def resize_window(
    hwnd: int,
    width: int,
    height: int,
    *,
    settle_seconds: float = SETTLE_SECONDS,
    version: WindowsVersion | None = None,
) -> ResizeResult:
    """Resize a top-level window to an exact *window-body* size, or leave it untouched.

    ``width`` and ``height`` describe the window body the user sees: DWM's
    visible frame minus the thin visible border it draws around the window.
    Two corrections are applied to the native request:

    1. the invisible Windows 10/11 resize border (about 7 px left/right/bottom)
       included in ``GetWindowRect`` / ``SetWindowPos``, and
    2. the visible outer border inside DWM's extended frame bounds, measured
       according to the detected Windows version (Windows 11: DWM border
       thickness attribute; Windows 10: DPI-aware system border metrics;
       older: none). Without this a Windows 11 window is another 2 px short in
       both width and height.

    A window is only considered resizable when it has a sizing frame; after the
    request the resulting body rectangle is verified, and any rejected or
    clamped resize is rolled back to the original placement.

    ``version`` defaults to the detected Windows version and is mainly an
    override for tests.
    """
    version = version or get_windows_version()
    hwnd = get_root_window(hwnd)
    if not is_window(hwnd):
        return ResizeResult(False, "gone", "目标窗口已关闭，无法变更大小。")
    if not user32.IsWindowVisible(hwnd):
        return ResizeResult(False, "gone", "目标窗口当前不可见，无法变更大小。")
    if is_iconic(hwnd):
        return ResizeResult(False, "minimized", "最小化的窗口无法调整，请先还原该窗口。")
    if width < 100 or height < 100:
        return ResizeResult(False, "invalid", "窗口宽度和高度都不能小于 100 像素。")

    original = get_body_rect(hwnd, version)
    if original is None:
        return ResizeResult(False, "gone", "无法读取目标窗口的位置和大小。")

    monitors = get_monitors()
    monitor = monitor_for_rect(original, monitors)
    if width > monitor.width or height > monitor.height:
        return ResizeResult(
            False,
            "too_large",
            f"目标尺寸 {width} × {height} 像素超过该窗口所在屏幕的分辨率"
            f"（{monitor.width} × {monitor.height} 像素），无法变更。",
        )

    style = get_window_style(hwnd)
    if not (style & WS_THICKFRAME):
        return ResizeResult(
            False,
            "fixed",
            "该窗口为固定大小，无法变更。\n窗口保持原样。",
        )

    was_maximized = is_zoomed(hwnd)
    if was_maximized:
        user32.ShowWindow(hwnd, SW_RESTORE)
        time.sleep(RESTORE_SETTLE_SECONDS)
        if not is_window(hwnd):
            return ResizeResult(False, "gone", "目标窗口在还原时已关闭。")

    normal = get_window_rect(hwnd)
    normal_frame = get_extended_frame_rect(hwnd)
    if normal is None or normal_frame is None:
        return ResizeResult(False, "gone", "无法读取目标窗口的位置和大小。")

    border = get_border_thickness(hwnd, version)
    normal_body = _body_from_frame(normal_frame, border)
    if normal_body.width <= 0 or normal_body.height <= 0:
        normal_body = normal_frame

    # A normal window can straddle monitors; pick the one it mostly occupies.
    monitor = monitor_for_rect(normal_body, monitors)
    if width > monitor.width or height > monitor.height:
        # It was maximized and restored to another monitor (unusual, e.g. the
        # monitor layout changed): leave it maximized as it was.
        if was_maximized:
            user32.ShowWindow(hwnd, SW_MAXIMIZE)
        return ResizeResult(
            False,
            "too_large",
            f"目标尺寸 {width} × {height} 像素超过该窗口所在屏幕的分辨率"
            f"（{monitor.width} × {monitor.height} 像素），无法变更。",
        )

    # Build the desired body rectangle inside the monitor, grow it by the
    # visible DWM border to get the frame, then grow that by the invisible
    # resize border to get the native rectangle for SetWindowPos.
    insets = _frame_insets(normal, normal_frame)
    target_body = _placed_rect(normal_body, width, height, monitor)
    target_frame = _frame_from_body(target_body, border)
    target = _frame_to_window_rect(target_frame, insets)
    ctypes.set_last_error(0)
    ok = _set_window_rect(hwnd, target)
    error = ctypes.get_last_error() if not ok else 0

    if not ok:
        restored = _restore_original(hwnd, normal, was_maximized)
        suffix = "\n窗口保持原样。" if restored else "\n警告：尝试恢复窗口原大小时失败。"
        if error == ERROR_ACCESS_DENIED:
            return ResizeResult(
                False,
                "permission",
                "无法变更该窗口的大小：权限不足。\n"
                "目标窗口可能以管理员身份运行，请尝试以管理员身份运行本工具。" + suffix,
                restored=restored,
            )
        return ResizeResult(
            False,
            "failed",
            f"无法变更该窗口的大小（系统错误代码 {error}）。" + suffix,
            restored=restored,
        )

    if settle_seconds > 0:
        time.sleep(settle_seconds)

    if not is_window(hwnd):
        return ResizeResult(False, "gone", "目标窗口在调整过程中已关闭。")
    actual_body = get_body_rect(hwnd, version)
    if actual_body is not None and actual_body.width == width and actual_body.height == height:
        return ResizeResult(True, "ok", "", final_rect=actual_body)

    shown = f"{actual_body.width} × {actual_body.height}" if actual_body else "未知尺寸"
    restored = _restore_original(hwnd, normal, was_maximized)
    suffix = "\n窗口保持原样。" if restored else "\n警告：尝试恢复窗口原大小时失败。"
    return ResizeResult(
        False,
        "rejected",
        f"无法变更该窗口的大小：窗口程序限制了它的尺寸"
        f"（请求 {width} × {height}，实际为 {shown}）。" + suffix,
        final_rect=actual_body,
        restored=restored,
    )
