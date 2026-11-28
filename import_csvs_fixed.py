import pandas as pd
from sqlalchemy import create_engine, text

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

# Import CSVs in correct order
import_order = [
    ('departments', 'departments.csv'),
    ('categories', 'categories.csv'),
    ('citizens', 'citizens.csv'),
    ('complaints', 'complaints.csv'),
    ('admins', 'admins.csv'),
    ('summaries', 'summaries.csv'),
]

for table_name, csv_file in import_order:
    try:
        print(f"📥 Importing {csv_file}...")
        df = pd.read_csv(csv_file)
        
        # Special handling for summaries table
        if table_name == 'summaries' and 'summaryid' in df.columns:
            df.rename(columns={'summaryid': 'id'}, inplace=True)
        
        df.to_sql(table_name, engine, if_exists='append', index=False)
        print(f"   ✅ Imported {len(df)} rows into {table_name}")
    except Exception as e:
        print(f"   ❌ Error importing {table_name}: {e}")

# Special handling for audit_logs - check what columns the table actually has
print(f"📥 Importing audit_logs.csv...")
try:
    # Get the actual table structure first
    with engine.begin() as conn:
        result = conn.execute(text("""
            SELECT column_name 
            FROM information_schema.columns 
            WHERE table_name = 'audit_logs' 
            ORDER BY ordinal_position
        """))
        actual_columns = [row[0] for row in result]
        print(f"   ℹ️  Table columns: {actual_columns}")
    
    df = pd.read_csv('audit_logs.csv')
    
    # Rename columns to match table structure if needed
    csv_columns = df.columns.tolist()
    if csv_columns != actual_columns:
        # If table has 'id' but CSV has 'logid', rename
        column_mapping = {}
        if 'logid' in csv_columns and 'id' in actual_columns:
            column_mapping['logid'] = 'id'
        if column_mapping:
            df.rename(columns=column_mapping, inplace=True)
            print(f"   ℹ️  Renamed columns: {column_mapping}")
    
    df.to_sql('audit_logs', engine, if_exists='append', index=False)
    print(f"   ✅ Imported {len(df)} rows into audit_logs")
except Exception as e:
    print(f"   ❌ Error importing audit_logs: {e}")
    print(f"   💡 Try recreating the table with: DROP TABLE audit_logs CASCADE; then rerun")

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
