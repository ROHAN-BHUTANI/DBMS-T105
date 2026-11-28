import pandas as pd
from sqlalchemy import create_engine, text

DB_USER = "postgres"
DB_PASS = "postgres123"
DB_HOST = "localhost"
DB_PORT = "5432"
DB_NAME = "civicpulse_db"

DATABASE_URI = f"postgresql+psycopg2://{DB_USER}:{DB_PASS}@{DB_HOST}:{DB_PORT}/{DB_NAME}"
engine = create_engine(DATABASE_URI, future=True, echo=False)

print("🔄 Importing fresh data from CSVs...")

# Import in correct order (respecting foreign keys)
import_order = [
    ('departments', 'departments.csv'),
    ('categories', 'categories.csv'),
    ('citizens', 'citizens.csv'),
    ('complaints', 'complaints.csv'),
    ('admins', 'admins.csv'),
    ('summaries', 'summaries.csv'),
    ('audit_logs', 'audit_logs.csv'),
]

for table_name, csv_file in import_order:
    try:
        print(f"📥 Importing {csv_file}...")
        df = pd.read_csv(csv_file)
        
        # Rename columns if needed for database compatibility
        if table_name == 'summaries' and 'summaryid' in df.columns:
            df.rename(columns={'summaryid': 'id'}, inplace=True)
        if table_name == 'audit_logs' and 'logid' not in df.columns and 'id' in df.columns:
            df.rename(columns={'id': 'logid'}, inplace=True)
        
        df.to_sql(table_name, engine, if_exists='append', index=False)
        print(f"   ✅ Imported {len(df)} rows into {table_name}")
    except FileNotFoundError:
        print(f"   ⚠️  File {csv_file} not found, skipping...")
    except Exception as e:
        print(f"   ❌ Error importing {table_name}: {e}")

# Verify
print("\n📊 Final Database Counts:")
with engine.begin() as conn:
    for table in ['departments', 'categories', 'citizens', 'complaints', 'admins', 'summaries', 'audit_logs']:
        try:
            count = conn.execute(text(f"SELECT COUNT(*) FROM {table}")).scalar()
            print(f"   {table}: {count} rows")
        except Exception as e:
            print(f"   {table}: Error - {e}")

# VERIFY CATEGORY-DEPARTMENT MAPPING
print("\n🔍 Verifying Category-Department Mapping:")
with engine.begin() as conn:
    result = conn.execute(text("""
        SELECT c.categoryid, c.categoryname, c.departmentid, d.departmentname 
        FROM categories c 
        LEFT JOIN departments d ON c.departmentid = d.departmentid
        ORDER BY c.categoryid
    """))
    for row in result:
        print(f"   {row[0]} ({row[1]}) → {row[2]} ({row[3]})")

print("\n✅ DATABASE IMPORT COMPLETE!")
