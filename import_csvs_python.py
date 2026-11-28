import pandas as pd
from sqlalchemy import create_engine, text

# Database connection
DB_USER = "postgres"
DB_PASS = "postgres123"
DB_HOST = "localhost"
DB_PORT = "5432"
DB_NAME = "civicpulse_db"

DATABASE_URI = f"postgresql+psycopg2://{DB_USER}:{DB_PASS}@{DB_HOST}:{DB_PORT}/{DB_NAME}"
engine = create_engine(DATABASE_URI, future=True, echo=False)

print("🔄 Clearing existing data...")
with engine.begin() as conn:
    try:
        conn.execute(text("TRUNCATE TABLE summaries CASCADE"))
        conn.execute(text("TRUNCATE TABLE audit_logs CASCADE"))
        conn.execute(text("TRUNCATE TABLE complaints CASCADE"))
        conn.execute(text("TRUNCATE TABLE categories CASCADE"))
        conn.execute(text("TRUNCATE TABLE citizens CASCADE"))
        conn.execute(text("TRUNCATE TABLE departments CASCADE"))
        conn.execute(text("TRUNCATE TABLE admins CASCADE"))
        print("✅ Tables cleared successfully")
    except Exception as e:
        print(f"⚠️  Clear warning: {e}")

# Import CSVs in correct order (respecting foreign keys)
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
        
        # Special handling for summaries table (id vs summaryid)
        if table_name == 'summaries' and 'summaryid' in df.columns:
            df.rename(columns={'summaryid': 'id'}, inplace=True)
        
        df.to_sql(table_name, engine, if_exists='append', index=False)
        print(f"   ✅ Imported {len(df)} rows into {table_name}")
    except Exception as e:
        print(f"   ❌ Error importing {table_name}: {e}")

# Verify final counts
print("\n📊 Database Row Counts:")
with engine.begin() as conn:
    for table in ['departments', 'categories', 'citizens', 'complaints', 'admins', 'summaries', 'audit_logs']:
        try:
            count = conn.execute(text(f"SELECT COUNT(*) FROM {table}")).scalar()
            print(f"   {table}: {count} rows")
        except Exception as e:
            print(f"   {table}: Error - {e}")

print("\n✅ DATABASE IMPORT COMPLETE!")
