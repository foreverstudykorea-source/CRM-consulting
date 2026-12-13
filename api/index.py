from backend.database import Database
from backend.server import CRMHandler


database = Database()
database.initialize()


class handler(CRMHandler):
    pass


handler.database = database
