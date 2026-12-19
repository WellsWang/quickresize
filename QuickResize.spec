# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller build definition for QuickResize (single-file windowed exe)."""

from pathlib import Path

ROOT = Path(SPECPATH)
ICON = ROOT / "assets" / "quickresize.ico"
VERSION_INFO = ROOT / "version_info.txt"

# QuickResize only uses tkinter + ctypes. PyInstaller's stdlib hooks otherwise
# pull in a large, unused networking/crypto/archive stack (OpenSSL, ssl,
# socket, email, urllib, http, zipfile, tarfile, logging, ...), which adds
# several megabytes to the executable. Excluding those modules also drops
# their extension modules and DLLs from the bundle.
EXCLUDES = [
    "PIL",
    "numpy",
    "pytest",
    "unittest",
    "tests",
    "tools",
    # networking / crypto / web stack
    "ssl",
    "_ssl",
    "socket",
    "_socket",
    "hashlib",
    "_hashlib",
    "email",
    "urllib",
    "http",
    "ftplib",
    "netrc",
    "ipaddress",
    "mimetypes",
    "base64",
    "stringprep",
    "selectors",
    "importlib.metadata",
    "importlib.resources",
    # archive / compression helpers (Tcl keeps its own zlib1.dll dependency).
    # zipfile and shutil must stay: PyInstaller's pyi_rth_inspect runtime hook
    # imports zipfile at startup to inspect base_library.zip.
    "tarfile",
    "gzip",
    "bz2",
    "_bz2",
    "lzma",
    "_lzma",
    "_zstd",
    "compression",
    "quopri",
    # unused general-purpose stdlib modules
    "argparse",
    "logging",
    "subprocess",
    "pickle",
    "difflib",
    "tempfile",
    "random",
    "statistics",
    "fractions",
    "decimal",
    "_decimal",
    "_pydecimal",
    "calendar",
    "datetime",
    "_pydatetime",
    "json",
    "csv",
    "pprint",
    "gettext",
    "tracemalloc",
    "getopt",
    "_compat_pickle",
    # only needed by the excluded email/IDNA stack; Tk handles Unicode itself
    "unicodedata",
]

a = Analysis(
    [str(ROOT / "main.py")],
    pathex=[str(ROOT)],
    binaries=[],
    datas=[
        (str(ICON), "assets"),
        (str(ROOT / "assets" / "quickresize.png"), "assets"),
    ],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=EXCLUDES,
    noarchive=False,
    optimize=0,
)

# Trim Tcl/Tk runtime data that this application never uses: timezone tables
# for Tcl's clock command, translated Tk message catalogs, and obsolete Tcl 8.5
# test/msgcat compatibility packages plus the unused http package. Core Tcl/Tk
# scripts, widgets, and all text encodings are kept.
def _unneeded_data(dest: str) -> bool:
    path = dest.replace("\\", "/")
    return (
        path.startswith("_tcl_data/tzdata/")
        or path.startswith("_tcl_data/msgs/")
        or path.startswith("_tk_data/msgs/")
        or path.startswith("tcl8/8.5/")
        or path.startswith("tcl8/8.6/http")
    )


a.datas = [entry for entry in a.datas if not _unneeded_data(entry[0])]

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="QuickResize",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=str(ICON),
    version=str(VERSION_INFO),
)
