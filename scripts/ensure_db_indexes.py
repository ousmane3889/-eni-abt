"""
Create missing DB indexes used by auth/admin queries.
Idempotent for MySQL and SQLite.
"""
import os
import sys
from sqlalchemy import inspect, text

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import app
from extensions import db


INDEX_SPECS = {
    "sessions": [
        ("ix_sessions_user_id_expires_at", ["user_id", "expires_at"]),
        ("ix_sessions_expires_at", ["expires_at"]),
    ],
    "login_history": [
        ("ix_login_history_created_at", ["created_at"]),
        ("ix_login_history_user_success_created_at", ["user_id", "success", "created_at"]),
    ],
}


def _quote_ident(name: str, dialect: str) -> str:
    if dialect == "mysql":
        return f"`{name}`"
    return f'"{name}"'


def _create_index_sql(dialect: str, table: str, index_name: str, columns: list[str]) -> str:
    cols = ", ".join(_quote_ident(c, dialect) for c in columns)
    idx = _quote_ident(index_name, dialect)
    tbl = _quote_ident(table, dialect)
    if dialect == "sqlite":
        return f"CREATE INDEX IF NOT EXISTS {idx} ON {tbl} ({cols})"
    # MySQL has no IF NOT EXISTS for CREATE INDEX on many versions.
    return f"CREATE INDEX {idx} ON {tbl} ({cols})"


def ensure_indexes() -> None:
    with app.app_context():
        inspector = inspect(db.engine)
        dialect = db.engine.dialect.name
        for table, indexes in INDEX_SPECS.items():
            existing = {i["name"] for i in inspector.get_indexes(table)}
            for index_name, cols in indexes:
                if index_name in existing:
                    continue
                sql = _create_index_sql(dialect, table, index_name, cols)
                db.session.execute(text(sql))
                db.session.commit()
                print(f"[OK] Created index {index_name} on {table}")


if __name__ == "__main__":
    ensure_indexes()
