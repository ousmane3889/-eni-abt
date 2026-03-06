"""Print indexes for key auth tables."""
import os
import sys
import json
from sqlalchemy import inspect

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import app
from extensions import db


def main() -> None:
    with app.app_context():
        insp = inspect(db.engine)
        for table in ("sessions", "login_history"):
            indexes = insp.get_indexes(table)
            print(f"{table}: {json.dumps(indexes, ensure_ascii=False)}")


if __name__ == "__main__":
    main()
