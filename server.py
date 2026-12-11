import os

from backend.config import APP_ENV
from backend.server import create_server


def main():
    host = os.getenv("HOST", "0.0.0.0" if APP_ENV == "production" else "127.0.0.1")
    port = int(os.getenv("PORT", "4173"))
    server = create_server(host, port)
    print(f"Forever CRM: http://{host}:{port} ({APP_ENV})")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
