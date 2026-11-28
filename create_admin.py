# create_admin.py
import os
from sqlalchemy import create_engine, text
import bcrypt
import getpass

DB_USER = os.getenv("CIVIC_DB_USER", "postgres")
DB_PASS = os.getenv("CIVIC_DB_PASS", "postgres123")
DB_HOST = os.getenv("CIVIC_DB_HOST", "localhost")
DB_PORT = os.getenv("CIVIC_DB_PORT", "5432")
DB_NAME = os.getenv("CIVIC_DB_NAME", "civicpulse_db")

DATABASE_URI = f"postgresql+psycopg2://{DB_USER}:{DB_PASS}@{DB_HOST}:{DB_PORT}/{DB_NAME}"
engine = create_engine(DATABASE_URI)

def create_admin(username, password, role="admin"):
    hashed = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()
    with engine.begin() as conn:
        conn.execute(text("INSERT INTO admins (username, password_hash, role) VALUES (:u,:h,:r) ON CONFLICT (username) DO UPDATE SET password_hash = EXCLUDED.password_hash, role = EXCLUDED.role"),
                     {"u": username, "h": hashed, "r": role})
    print("Admin created/updated:", username)

if __name__ == "__main__":
    user = input("Admin username: ").strip()
    pwd = getpass.getpass("Admin password (hidden): ")
    create_admin(user, pwd)
