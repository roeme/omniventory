#!/usr/bin/env python3
"""Create the database schema from schema_sqlite.sql / schema_postgres.sql.

Usage:
    DATABASE_URL=sqlite:///./omniventory.db python scripts/init_db.py [--reset]
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import inspect  # noqa: E402

from omniventory.config import Settings  # noqa: E402
from omniventory.db import TABLES, create_schema, drop_schema, make_engine, schema_file_for  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--database-url", help="overrides $DATABASE_URL")
    parser.add_argument("--reset", action="store_true", help="DROP existing tables first (destroys data)")
    args = parser.parse_args()

    settings = Settings.from_env()
    engine = make_engine(args.database_url or settings.database_url)

    if args.reset:
        drop_schema(engine)
        print("Dropped existing tables.")

    existing = set(inspect(engine).get_table_names()) & set(TABLES)
    if existing:
        print(f"Tables already exist ({', '.join(sorted(existing))}); nothing to do. Use --reset to recreate.")
        return 0

    create_schema(engine)
    print(f"Created schema from {schema_file_for(engine).name} on {engine.url.render_as_string(hide_password=True)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
