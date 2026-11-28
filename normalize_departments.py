# ============================================================
# normalize_departments.py — Ensures department/category data consistency
# Author: Rohan Bhutani
# ============================================================

from sqlalchemy import create_engine, text
import os

# Database connection (reuse same env vars as main app)
DB_USER = os.getenv("CIVIC_DB_USER", "postgres")
DB_PASS = os.getenv("CIVIC_DB_PASS", "postgres123")
DB_HOST = os.getenv("CIVIC_DB_HOST", "localhost")
DB_PORT = os.getenv("CIVIC_DB_PORT", "5432")
DB_NAME = os.getenv("CIVIC_DB_NAME", "civicpulse_db")

DATABASE_URI = f"postgresql+psycopg2://{DB_USER}:{DB_PASS}@{DB_HOST}:{DB_PORT}/{DB_NAME}"
engine = create_engine(DATABASE_URI, future=True, echo=False)


def normalize_database():
    """Ensure department/category tables are standardized."""
    with engine.connect() as conn:
        print("🧩 Normalizing department & category data...")

        # Normalize department names
        conn.execute(text("""
            UPDATE departments
            SET departmentname = TRIM(
                REPLACE(REPLACE(REPLACE(departmentname, 'Dept', 'Department'), '  ', ' '), '\n', '')
            )
            WHERE departmentname IS NOT NULL;
        """))

        # Ensure standard naming pattern for core departments
        dep_map = {
            'D001': 'Electricity',
            'D002': 'Roads & Transport',
            'D003': 'Water Supply',
            'D004': 'Sanitation',
            'D005': 'Street Lighting',
            'D006': 'Health & Safety'
        }
        for k, v in dep_map.items():
            conn.execute(text("""
                UPDATE departments SET departmentname = :v WHERE departmentid = :k
            """), {"k": k, "v": v})

        # Clean category names
        conn.execute(text("""
            UPDATE categories
            SET categoryname = REPLACE(REPLACE(REPLACE(categoryname, '_', ' '), '  ', ' '), '&', 'and')
            WHERE categoryname IS NOT NULL;
        """))

        # Fix empty department references (map known patterns)
        conn.execute(text("""
            UPDATE categories SET departmentid = 'D001'
            WHERE departmentid IS NULL AND (categoryid LIKE 'CAT_E_%' OR categoryname ILIKE '%power%');
        """))
        conn.execute(text("""
            UPDATE categories SET departmentid = 'D002'
            WHERE departmentid IS NULL AND (categoryid LIKE 'CAT_R_%' OR categoryname ILIKE '%road%' OR categoryname ILIKE '%transport%');
        """))
        conn.execute(text("""
            UPDATE categories SET departmentid = 'D003'
            WHERE departmentid IS NULL AND (categoryid LIKE 'CAT_W_%' OR categoryname ILIKE '%water%');
        """))
        conn.execute(text("""
            UPDATE categories SET departmentid = 'D004'
            WHERE departmentid IS NULL AND (categoryid LIKE 'CAT_S_%' OR categoryname ILIKE '%garbage%' OR categoryname ILIKE '%drain%');
        """))
        conn.execute(text("""
            UPDATE categories SET departmentid = 'D005'
            WHERE departmentid IS NULL AND (categoryid LIKE 'CAT_L_%' OR categoryname ILIKE '%street%' OR categoryname ILIKE '%light%');
        """))
        conn.execute(text("""
            UPDATE categories SET departmentid = 'D006'
            WHERE departmentid IS NULL AND (categoryid LIKE 'CAT_H_%' OR categoryname ILIKE '%health%' OR categoryname ILIKE '%medical%');
        """))

        conn.commit()
        print("✅ Department & category normalization complete.")
