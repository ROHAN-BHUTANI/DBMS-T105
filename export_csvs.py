import pandas as pd
from sqlalchemy import create_engine

# Configure these as per your database setup
DB_USER = "postgres"
DB_PASS = "postgres123"
DB_HOST = "localhost"
DB_PORT = "5432"
DB_NAME = "civicpulse_db"

DATABASE_URI = f"postgresql+psycopg2://{DB_USER}:{DB_PASS}@{DB_HOST}:{DB_PORT}/{DB_NAME}"
engine = create_engine(DATABASE_URI, future=True, echo=False)

# Define columns EXACTLY as per your ER diagram and DB schema
TABLES = {
    "citizens": ["citizenid", "phone", "created_at"],
    "departments": ["departmentid", "departmentname"],
    "categories": ["categoryid", "categoryname", "departmentid"],
    "complaints": ["complaintid", "citizenid", "departmentid", "categoryid", "complaintdetails", "complaintstatus", "created_at"],
    "admins": ["username", "password_hash", "role"],
    # NOTE: Use "id" instead of "summaryid" as per your DB, then rename to "summaryid" in output
    "summaries": ["id", "complaintid", "summary", "created_at"],
    "audit_logs": ["logid", "action", "actor", "timestamp"]
}

def export_all_csvs():
    for table_name, columns in TABLES.items():
        try:
            df = pd.read_sql(f"SELECT {', '.join(columns)} FROM {table_name};", engine)
            # For summaries, rename "id" to "summaryid" to match ERD and repo conventions
            if table_name == "summaries" and "id" in df.columns:
                df.rename(columns={"id": "summaryid"}, inplace=True)
            df.to_csv(f"{table_name}.csv", index=False)
            print(f"Exported: {table_name}.csv ({len(df)} rows)")
        except Exception as e:
            print(f"Error processing table '{table_name}': {e}")

if __name__ == "__main__":
    export_all_csvs()
