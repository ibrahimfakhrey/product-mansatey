"""
One-shot migration script — safe to run multiple times (idempotent).

Run on production AFTER pulling new code and BEFORE restarting the server:
    python3 migrate.py

What it does:
  1. Creates any missing tables (e.g. product_categories).
  2. Adds the category_id column to the products table if missing
     (with FK to product_categories, ON DELETE SET NULL).

Reads the same DATABASE_URL / instance/manasety.db that the app uses.
"""
from sqlalchemy import inspect, text

from flask_app import create_app
from extensions import db


def main():
    app = create_app()
    with app.app_context():
        inspector = inspect(db.engine)

        tables = set(inspector.get_table_names())
        print(f"Tables present: {', '.join(sorted(tables))}")

        # create_app() already calls db.create_all() + _ensure_product_category_column().
        # We re-check here so this script also prints a clear status report.
        inspector = inspect(db.engine)
        tables = set(inspector.get_table_names())
        product_cols = {c["name"] for c in inspector.get_columns("products")}

        ok = True
        if "product_categories" in tables:
            print("[OK]  product_categories table exists")
        else:
            print("[!!]  product_categories table is MISSING — creating now...")
            db.create_all()
            ok = False

        if "category_id" in product_cols:
            print("[OK]  products.category_id column exists")
        else:
            print("[!!]  products.category_id column is MISSING — adding now...")
            with db.engine.begin() as conn:
                conn.execute(text(
                    "ALTER TABLE products ADD COLUMN category_id INTEGER "
                    "REFERENCES product_categories(id) ON DELETE SET NULL"
                ))
            ok = False

        if ok:
            print("\nSchema is already up to date. Nothing to do.")
        else:
            print("\nMigration applied successfully.")


if __name__ == "__main__":
    main()
