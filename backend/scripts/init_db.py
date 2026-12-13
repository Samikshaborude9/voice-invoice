"""Create the Voice Invoice tables/columns on the database in DATABASE_URL (Neon) and load sample data.

Usage (from backend/):
    python scripts/init_db.py            # schema + seed   (safe to re-run)
    python scripts/init_db.py --schema   # schema only
    python scripts/init_db.py --seed     # seed only
    python scripts/init_db.py --reset    # DROP everything, then schema + seed (asks for confirmation)
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import psycopg2

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.core.config import settings  # noqa: E402

DB_DIR = ROOT / "db"
TABLES = [
    "receipts", "command_log", "stock_movements", "stock_batches", "bill_sequences", "invoice_items", "invoices",
    "acc_ledgers", "acc_groups", "stock_locations", "categories", "units",
    "firm_settings", "products", "parties",
]


def _dsn() -> str:
    url = settings.database_url
    if not url.startswith("postgresql"):
        sys.exit(f"DATABASE_URL must point to Postgres (Neon). Got: {url.split(':', 1)[0]}")
    # psycopg2 does not understand the SQLAlchemy "+driver" suffix
    return url.replace("postgresql+psycopg2://", "postgresql://", 1)


def _run(cur, filename: str) -> None:
    sql = (DB_DIR / filename).read_text(encoding="utf-8")
    print(f"-> applying {filename}")
    cur.execute(sql)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--schema", action="store_true", help="apply schema.sql only")
    parser.add_argument("--seed", action="store_true", help="apply seed.sql only")
    parser.add_argument("--reset", action="store_true", help="drop all app tables first")
    args = parser.parse_args()
    do_schema = args.schema or not args.seed
    do_seed = args.seed or not args.schema

    if args.reset:
        if input("This DROPS all Voice Invoice tables and data. Type 'yes' to continue: ").strip().lower() != "yes":
            sys.exit("aborted")

    conn = psycopg2.connect(_dsn())
    try:
        with conn, conn.cursor() as cur:  # one transaction: all or nothing
            if args.reset:
                for table in TABLES:
                    cur.execute(f'DROP TABLE IF EXISTS "{table}" CASCADE')
                print("-> dropped existing tables")
            if do_schema:
                _run(cur, "schema.sql")
                for migration in sorted((DB_DIR / "migrations").glob("*.sql")):
                    _run(cur, f"migrations/{migration.name}")
            if do_seed:
                _run(cur, "seed.sql")
            cur.execute("SELECT (SELECT count(*) FROM products), (SELECT count(*) FROM parties)")
            products, parties = cur.fetchone()
        print(f"done. products={products} parties={parties}")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
