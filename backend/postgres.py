class PostgresRow(dict):
    def __getitem__(self, key):
        if isinstance(key, int):
            return list(self.values())[key]
        return super().__getitem__(key)


class PostgresCursor:
    def __init__(self, cursor):
        self.cursor = cursor

    def fetchone(self):
        row = self.cursor.fetchone()
        return PostgresRow(row) if row is not None else None

    def fetchall(self):
        return [PostgresRow(row) for row in self.cursor.fetchall()]

    def __getattr__(self, name):
        return getattr(self.cursor, name)


class PostgresConnection:
    def __init__(self, database_url):
        import psycopg
        from psycopg.rows import dict_row

        self.connection = psycopg.connect(database_url, row_factory=dict_row, connect_timeout=10, prepare_threshold=None)

    def execute(self, query, parameters=None):
        cursor = self.connection.execute(query.replace("?", "%s"), parameters)
        return PostgresCursor(cursor)

    def __enter__(self):
        return self

    def __exit__(self, exception_type, exception, traceback):
        try:
            if exception_type:
                self.connection.rollback()
            else:
                self.connection.commit()
        finally:
            self.connection.close()
