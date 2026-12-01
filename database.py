"""Small database adapter; all calls are serialized by the application's lock."""
import os, sqlite3, time
from pathlib import Path

class Database:
    def __init__(self, root):
        self.url = os.environ.get('DATABASE_URL', '').strip()
        self.pg = bool(self.url)
        self.path = Path(os.environ.get('RR_SQLITE_PATH', str(root / 'players.sqlite3')))
        self.conn = None
        if (os.environ.get('RAILWAY_ENVIRONMENT') or os.environ.get('RAILWAY_ENVIRONMENT_ID') or os.environ.get('RR_REQUIRE_POSTGRES') == '1') and not self.pg:
            raise RuntimeError('DATABASE_URL is required on Railway. Add the PostgreSQL reference variable.')
        if self.pg:
            import psycopg
            from psycopg.rows import dict_row
            self.driver, self.row_factory = psycopg, dict_row
        for attempt in range(12 if self.pg else 1):
            try:
                self.connect()
                self.initialize()
                break
            except Exception:
                self.close()
                if not self.pg or attempt == 11: raise
                print('Database not ready; retrying...', flush=True)
                time.sleep(3)

    def connect(self):
        if self.pg:
            self.conn = self.driver.connect(self.url, row_factory=self.row_factory, connect_timeout=5)
        else:
            self.conn = sqlite3.connect(self.path, check_same_thread=False, timeout=10)
            self.conn.row_factory = sqlite3.Row

    def close(self):
        if self.conn is not None:
            try: self.conn.close()
            except Exception: pass
        self.conn = None

    def ensure(self):
        if self.conn is None or (self.pg and self.conn.closed): self.connect()

    def execute(self, sql, params=()):
        self.ensure()
        if self.pg: sql = sql.replace('?', '%s')
        return self.conn.execute(sql, params)

    def commit(self): self.conn.commit()
    def rollback(self):
        if self.conn is not None:
            try: self.conn.rollback()
            except Exception: self.close()

    def initialize(self):
        self.execute('''CREATE TABLE IF NOT EXISTS users (
            id TEXT PRIMARY KEY, name TEXT NOT NULL, email TEXT,
            salt TEXT NOT NULL, hash TEXT NOT NULL, elo INTEGER NOT NULL DEFAULT 1000,
            wins INTEGER NOT NULL DEFAULT 0, games INTEGER NOT NULL DEFAULT 0,
            test_account INTEGER NOT NULL DEFAULT 0)''')
        if self.pg:
            self.execute('ALTER TABLE users ADD COLUMN IF NOT EXISTS email TEXT')
            self.execute('ALTER TABLE users ADD COLUMN IF NOT EXISTS test_account INTEGER NOT NULL DEFAULT 0')
        else:
            cols = {r['name'] for r in self.execute('PRAGMA table_info(users)')}
            if 'email' not in cols: self.execute('ALTER TABLE users ADD COLUMN email TEXT')
            if 'test_account' not in cols: self.execute('ALTER TABLE users ADD COLUMN test_account INTEGER NOT NULL DEFAULT 0')
        self.execute('CREATE UNIQUE INDEX IF NOT EXISTS rr_name_ci ON users (lower(name))')
        self.execute('CREATE UNIQUE INDEX IF NOT EXISTS rr_email_ci ON users (lower(email)) WHERE email IS NOT NULL')
        self.execute('CREATE INDEX IF NOT EXISTS rr_elo ON users (elo DESC, wins DESC)')
        self.commit()
