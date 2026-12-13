from backend.database import Database
from backend.server import CRMHandler


database = Database()
database.initialize()


class handler(CRMHandler):
    def handle_request(self):
        try:
            super().handle_request()
        except Exception as error:
            self.send_json(500, {"error": "Backend diagnostikasi", "detail": f"{type(error).__name__}: {error}"})


handler.database = database
