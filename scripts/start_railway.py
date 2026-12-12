"""Siapkan database pada volume Railway sebelum menjalankan Gunicorn."""

import os
from pathlib import Path

from app import create_app
from scripts.init_db import initialize_database


def main():
    volume = Path(os.environ.get("RAILWAY_VOLUME_MOUNT_PATH", ""))
    if not volume.is_absolute() or not volume.is_dir():
        raise SystemExit("Pasang volume persisten pada service SIBASTA sebelum deploy.")

    if len(os.environ.get("SIBASTA_SECRET_KEY", "")) < 32:
        raise SystemExit("Isi SIBASTA_SECRET_KEY dengan nilai acak minimal 32 karakter.")
    if os.environ.get("SIBASTA_HTTPS") != "1":
        raise SystemExit("Atur SIBASTA_HTTPS=1 untuk mengamankan cookie sesi.")

    try:
        port = int(os.environ["PORT"])
        if not 1 <= port <= 65535:
            raise ValueError
    except (KeyError, ValueError):
        raise SystemExit("PORT Railway tidak tersedia atau tidak valid.") from None

    os.environ["FLASK_DEBUG"] = "0"
    app = create_app()
    initialize_database(db_file=Path(app.instance_path) / "sibasta.db")
    os.execvp("gunicorn", [
        "gunicorn", "--workers", "1", "--threads", "2",
        "--bind", f"0.0.0.0:{port}", "run:app",
    ])


if __name__ == "__main__":
    main()
