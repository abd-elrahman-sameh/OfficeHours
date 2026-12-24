"""Start the website:  python run.py   then open http://localhost:5000"""
import os
import sys

from officehours import config, create_app

app = create_app()

if __name__ == "__main__":
    port = int(os.getenv("PORT") or 5000)
    host = os.getenv("HOST") or "127.0.0.1"  # set HOST=0.0.0.0 to open the site from your phone on the same Wi-Fi
    print("\n  OfficeHours is starting...")
    print(f"  Open this in your browser:  http://localhost:{port}")
    if host == "0.0.0.0":
        import socket
        try:
            ip = socket.gethostbyname(socket.gethostname())
            print(f"  On your phone (same Wi-Fi): http://{ip}:{port}")
        except OSError:
            pass
    d = config.UNIVERSITY_DOMAINS[0]
    print(f"  Student emails:     firstname.middlename.studentid@{d}")
    print(f"  Instructor emails:  firstname.middlename@{d}")
    if not config.SMTP_ENABLED:
        print("  DEMO MODE: no email server set up. PIN codes will be printed in THIS window.")
    print("  Press Ctrl+C to stop.\n")
    try:
        app.run(host=host, port=port, debug=False, threaded=True)
    except OSError:
        sys.exit(f"Port {port} is busy. Close the other program or run:  set PORT=5001  (then python run.py)")
