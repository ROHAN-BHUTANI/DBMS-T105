# ============================================================
# fix_category_ids.py — Standardize & Merge Duplicate Categories
# Author: Rohan Bhutani
# ============================================================

from sqlalchemy import create_engine, text
import os
import re

DB_USER = os.getenv("CIVIC_DB_USER", "postgres")
DB_PASS = os.getenv("CIVIC_DB_PASS", "postgres123")
DB_HOST = os.getenv("CIVIC_DB_HOST", "localhost")
DB_PORT = os.getenv("CIVIC_DB_PORT", "5432")
DB_NAME = os.getenv("CIVIC_DB_NAME", "civicpulse_db")

DATABASE_URI = f"postgresql+psycopg2://{DB_USER}:{DB_PASS}@{DB_HOST}:{DB_PORT}/{DB_NAME}"
engine = create_engine(DATABASE_URI, future=True, echo=False)

def standardize_and_merge_categories():
    with engine.connect() as conn:
        print("🔄 Normalizing & merging category IDs...")

        dep_map = {
            "D001": "E",  # Electricity
            "D002": "R",  # Roads & Transport
            "D003": "W",  # Water Supply
            "D004": "S",  # Sanitation
            "D005": "L",  # Street Lighting
            "D006": "H"   # Health & Safety
        }

        # Step 1️⃣ — Normalize category names
        conn.execute(text("""
            UPDATE categories
            SET categoryname = INITCAP(REPLACE(REPLACE(categoryname, '_', ' '), '&', 'and'))
            WHERE categoryname IS NOT NULL;
        """))
        conn.commit()

        # Step 2️⃣ — Fetch all categories
        cats = conn.execute(text("""
            SELECT categoryid, categoryname, departmentid
            FROM categories
            ORDER BY departmentid, categoryid;
        """)).fetchall()

        # Step 3️⃣ — Build index of official category IDs per dept
        counters = {k: 0 for k in dep_map.keys()}
        for cid, _, dep in cats:
            match = re.match(r"CAT_[A-Z]_([0-9]{3})", cid or "")
            if match and dep in counters:
                counters[dep] = max(counters[dep], int(match.group(1)))

        # Step 4️⃣ — Detect duplicates (same name, different IDs)
        name_map = {}
        for cid, cname, dep in cats:
            key = (cname.strip().lower(), dep)
            if key in name_map:
                existing_id = name_map[key]
                # Merge complaints to use the existing ID
                conn.execute(text("""
                    UPDATE complaints SET categoryid = :new WHERE categoryid = :old
                """), {"new": existing_id, "old": cid})
                conn.execute(text("DELETE FROM categories WHERE categoryid = :c"), {"c": cid})
                print(f"🧩 Merged duplicate '{cname}' → {existing_id}")
            else:
                name_map[key] = cid

        # Step 5️⃣ — Standardize IDs (fix ones not in CAT_X_### format)
        updated = 0
        for cid, cname, dep in cats:
            if not dep or dep not in dep_map:
                continue
            if not re.match(r"^CAT_[A-Z]_[0-9]{3}$", cid or ""):
                counters[dep] += 1
                new_id = f"CAT_{dep_map[dep]}_{counters[dep]:03d}"

                # Update complaints first
                conn.execute(text("""
                    UPDATE complaints SET categoryid = :new WHERE categoryid = :old
                """), {"old": cid, "new": new_id})

                # Then update category ID
                conn.execute(text("""
                    UPDATE categories SET categoryid = :new WHERE categoryid = :old
                """), {"old": cid, "new": new_id})
                updated += 1
                print(f"🧠 Updated {cid} → {new_id} ({cname})")

        conn.commit()
        print(f"✅ Done — {updated} IDs standardized and duplicates merged successfully.")

if __name__ == "__main__":
    standardize_and_merge_categories()
