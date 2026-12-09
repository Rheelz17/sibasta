import socket
import sys
import threading
import webbrowser
from pathlib import Path

from app import create_app

app = create_app()


def _free_port(start=5000, attempts=20):
    for port in range(start, start + attempts):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            try:
                sock.bind(("127.0.0.1", port))
            except OSError:
                continue
            return port
    raise SystemExit("Tidak menemukan port kosong untuk menjalankan SIBASTA.")


def _open_when_ready(url):
    webbrowser.open(url)


def main():
    frozen = getattr(sys, "frozen", False)
    if frozen:
        from scripts.init_db import initialize_database

        db_file = Path(sys.executable).resolve().parent / "instance" / "sibasta.db"
        initialize_database(db_file=db_file)
        port = _free_port()
        url = f"http://127.0.0.1:{port}"
        print("SIBASTA sedang berjalan.")
        print(f"Kalau peramban tidak terbuka sendiri, buka alamat ini: {url}")
        print("Jangan tutup jendela ini selama aplikasi dipakai.")
        print("Untuk berhenti, tutup jendela ini atau tekan Ctrl+C.")
        threading.Timer(1.2, _open_when_ready, args=(url,)).start()
        app.run(host="127.0.0.1", port=port, debug=False, use_reloader=False)
        return

    app.run(host="127.0.0.1", port=5000, debug=True)


if __name__ == "__main__":
    main()
