"""Bungkus SIBASTA menjadi SIBASTA.exe.

Jalankan dari folder proyek dengan Python milik venv:

    venv\\Scripts\\python.exe scripts\\build_exe.py

Hasilnya ada di dist\\SIBASTA.exe. Berikan berkas itu ke pengguna.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _data(source: str, destination: str) -> str:
    return f"{ROOT / source}{os_sep()}{destination}"


def os_sep() -> str:
    # PyInstaller memakai titik koma di Windows dan titik dua di sistem lain.
    return ";" if sys.platform == "win32" else ":"


def main() -> None:
    try:
        import flask  # noqa: F401
    except ImportError:
        raise SystemExit(
            "Python ini belum punya Flask. Jalankan lewat venv:\\Scripts\\python.exe scripts\\build_exe.py"
        )

    subprocess.check_call(
        [sys.executable, "-m", "pip", "install", "pyinstaller"],
    )
    command = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onefile",
        "--console",
        "--name",
        "SIBASTA",
        "--paths",
        str(ROOT),
        "--add-data",
        _data("app/templates", "app/templates"),
        "--add-data",
        _data("app/static", "app/static"),
        "--add-data",
        _data("data", "data"),
        "--add-data",
        _data("database", "database"),
        "--collect-data",
        "tzdata",
        "--hidden-import",
        "scripts.init_db",
        "--hidden-import",
        "flask_migrate",
        "--hidden-import",
        "alembic",
        "--collect-submodules",
        "app",
        "--collect-submodules",
        "openpyxl",
        "--exclude-module",
        "pytest",
        "--exclude-module",
        "pandas",
        "--exclude-module",
        "numpy",
        "--exclude-module",
        "tkinter",
        str(ROOT / "run.py"),
    ]
    subprocess.check_call(command, cwd=ROOT)
    print()
    print(f"Selesai. Programnya ada di {ROOT / 'dist' / 'SIBASTA.exe'}")
    print("Salin berkas itu ke komputer pengguna, lalu klik dua kali.")
    print("Folder instance akan muncul di sampingnya. Di situlah catatan disimpan.")


if __name__ == "__main__":
    main()
