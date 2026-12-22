# =========================================================
# SECUREX SAFE DATABASE MIGRATION SCRIPT
# =========================================================
# Creates ONLY missing new tables (media_analyses,
# detector_results, media_evidence, model_evaluations).
# NEVER drops, truncates, or modifies existing data in
# users, analyses, or awareness_patterns.
# =========================================================

from sqlalchemy import inspect, text
from database import engine, Base
import models  # noqa: F401 - register ORM models


def run_migration() -> dict:
    inspector = inspect(engine)
    existing_before = set(inspector.get_table_names())

    # Only create tables that do not already exist.
    Base.metadata.create_all(bind=engine, checkfirst=True)

    inspector_after = inspect(engine)
    existing_after = set(inspector_after.get_table_names())
    created = sorted(existing_after - existing_before)

    counts = {}
    with engine.connect() as conn:
        for table in sorted(existing_after):
            counts[table] = conn.execute(
                text(f'SELECT COUNT(*) FROM "{table}"')
            ).scalar()

    return {
        "tables_before": sorted(existing_before),
        "tables_created": created,
        "tables_after": sorted(existing_after),
        "row_counts": counts,
    }


if __name__ == "__main__":
    print("=" * 60)
    print("SECUREX SAFE POSTGRESQL MIGRATION")
    print("=" * 60)
    result = run_migration()
    print("Tables before :", result["tables_before"])
    print("Tables created:", result["tables_created"] or "None (already up to date)")
    print("Tables after  :", result["tables_after"])
    print("Row counts    :")
    for table, count in result["row_counts"].items():
        print(f"  - {table}: {count}")
    print("\nMigration completed safely. Existing data preserved.")
