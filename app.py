# ============================================================
# CivicPulse Dashboard (Final Stable Version – Nov 2025)
# Author: Rohan Bhutani
# ============================================================
# ✅ Fixes all previous issues:
# - No Transaction() or rollback errors
# - Automatic schema + primary key checks
# - Safe UPSERTs with PostgreSQL
# - Dynamic citizen + admin portals
# ============================================================

import os
import sys
import time
import random
import traceback
import html
from datetime import datetime, date, timedelta
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components
import altair as alt
from sqlalchemy import create_engine, text
from sqlalchemy.exc import DBAPIError

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
# ------------------------------------------------------------
# 1️⃣ ENV + CONFIG
# ------------------------------------------------------------
try:
    from dotenv import load_dotenv
    load_dotenv(os.path.join(os.path.dirname(os.path.dirname(__file__)), ".env"))
except Exception:
    pass

DB_USER = os.getenv("CIVIC_DB_USER", "postgres")
DB_PASS = os.getenv("CIVIC_DB_PASS", "postgres123")
DB_HOST = os.getenv("CIVIC_DB_HOST", "localhost")
DB_PORT = os.getenv("CIVIC_DB_PORT", "5432")
DB_NAME = os.getenv("CIVIC_DB_NAME", "civicpulse_db")

DATABASE_URI = f"postgresql+psycopg2://{DB_USER}:{DB_PASS}@{DB_HOST}:{DB_PORT}/{DB_NAME}"
engine = create_engine(DATABASE_URI, future=True, echo=False)

# ------------------------------------------------------------
# 2️⃣ BASIC PATHS + SECURITY
# ------------------------------------------------------------
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DATA_STRUCTURED = os.path.join(PROJECT_ROOT, "data", "structured")
os.makedirs(DATA_STRUCTURED, exist_ok=True)

try:
    import bcrypt
    BCRYPT_AVAILABLE = True
except Exception:
    BCRYPT_AVAILABLE = False

# ------------------------------------------------------------
# 🧠 Load AI Models (if available)
# ------------------------------------------------------------
import joblib

DEPARTMENT_MODEL = None
CATEGORY_MODEL = None
try:
    DEPARTMENT_MODEL = joblib.load(os.path.join(PROJECT_ROOT, "scripts", "department_model.pkl"))
    CATEGORY_MODEL = joblib.load(os.path.join(PROJECT_ROOT, "scripts", "category_model.pkl"))
    print("✅ ML Models loaded successfully.")
except Exception as e:
    print("⚠️ AI models not found — using keyword fallback:", e)

    
# ------------------------------------------------------------
# 3️⃣ UTILITY HELPERS
# ------------------------------------------------------------
def get_clean_connection():
    """Always return a fresh connection, cleared of failed transactions."""
    conn = engine.connect()
    try:
        conn.execute(text("ROLLBACK"))
    except Exception:
        pass
    return conn

def fetch_df(sql, params=None):
    """Fetch DataFrame safely."""
    try:
        with engine.connect() as conn:
            return pd.read_sql(text(sql), conn, params=params)
    except Exception as e:
        print("fetch_df error:", e)
        return pd.DataFrame()

import re

def detect_high_priority_areas(threshold=2):
    """
    Detect clusters of similar complaints in the same or nearby area.
    Works even if 'Location:' tag is missing by using regex extraction.
    """
    df = fetch_df("""
        SELECT complaintid, complaintdetails, categoryid, created_at, complaintstatus
        FROM complaints
        WHERE complaintstatus NOT IN ('Resolved', 'Closed')
    """)

    if df.empty:
        return pd.DataFrame()

    # Extract area intelligently using regex
    areas = []
    for text in df["complaintdetails"].fillna(""):
        # Try common patterns
        match = re.search(r"(?i)(?:Location|Area|Sector|at|near)\s*[:\-]?\s*([\w\s,.-]{3,50})", text)
        if match:
            area = match.group(1).strip()
        else:
            area = "Unknown"
        areas.append(area)

    df["area"] = areas

    # Group by area + category
    summary = (
        df.groupby(["area", "categoryid"])
        .agg(
            complaint_count=("complaintid", "count"),
            first_reported=("created_at", "min"),
            last_reported=("created_at", "max"),
        )
        .reset_index()
    )

    # Filter by threshold
    summary = summary[summary["complaint_count"] >= threshold].sort_values(
        by="complaint_count", ascending=False
    )

    return summary

def execute_write(sql, params=None):
    """Execute write safely with manual commit."""
    conn = get_clean_connection()
    try:
        conn.execute(text(sql), params or {})
        conn.commit()
    except Exception as e:
        try:
            conn.rollback()
        except Exception:
            pass
        print("execute_write error:", e)
        raise
    finally:
        conn.close()

# ------------------------------------------------------------
# 4️⃣ SCHEMA + PRIMARY KEYS
# ------------------------------------------------------------
def ensure_schema():
    """Ensure all tables exist."""
    stmts = [
        """CREATE TABLE IF NOT EXISTS citizens (
            citizenid VARCHAR PRIMARY KEY,
            phone VARCHAR(20),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );""",
        """CREATE TABLE IF NOT EXISTS departments (
            departmentid VARCHAR PRIMARY KEY,
            departmentname VARCHAR,
            contactemail VARCHAR,
            headofficer VARCHAR
        );""",
        """CREATE TABLE IF NOT EXISTS categories (
            categoryid VARCHAR PRIMARY KEY,
            categoryname VARCHAR,
            departmentid VARCHAR REFERENCES departments(departmentid) ON DELETE CASCADE
        );""",
        """CREATE TABLE IF NOT EXISTS complaints (
            complaintid VARCHAR PRIMARY KEY,
            citizenid VARCHAR REFERENCES citizens(citizenid) ON DELETE CASCADE,
            departmentid VARCHAR REFERENCES departments(departmentid) ON DELETE CASCADE,
            categoryid VARCHAR REFERENCES categories(categoryid) ON DELETE SET NULL,
            complaintdetails TEXT,
            complaintstatus VARCHAR DEFAULT 'Submitted',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );""",
        """CREATE TABLE IF NOT EXISTS admins (
            username VARCHAR PRIMARY KEY,
            password_hash VARCHAR,
            role VARCHAR,
            must_change_password BOOLEAN DEFAULT FALSE
        );""",
        """CREATE TABLE IF NOT EXISTS summaries (
            summaryid SERIAL PRIMARY KEY,
            complaintid VARCHAR REFERENCES complaints(complaintid) ON DELETE CASCADE,
            summary TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );""",
        """CREATE TABLE IF NOT EXISTS audit_logs (
            logid SERIAL PRIMARY KEY,
            action VARCHAR,
            actor VARCHAR,
            details TEXT,
            timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );"""
    ]
    conn = get_clean_connection()
    for s in stmts:
        try:
            conn.execute(text(s))
            conn.commit()
        except Exception as e:
            print("Schema create error:", e)
            conn.rollback()
    conn.close()

def ensure_primary_keys():
    """Ensure the citizens table has PK (for ON CONFLICT to work)."""
    conn = get_clean_connection()
    try:
        conn.execute(text("""
            DO $$
            BEGIN
                IF NOT EXISTS (
                    SELECT 1 FROM pg_constraint WHERE conname = 'citizens_pk'
                ) THEN
                    ALTER TABLE citizens ADD CONSTRAINT citizens_pk PRIMARY KEY (citizenid);
                END IF;
            END$$;
        """))
        conn.commit()
    except Exception as e:
        print("PK ensure error:", e)
        conn.rollback()
    finally:
        conn.close()

def fix_audit_seq():
    try:
        execute_write("""
            SELECT setval(
                pg_get_serial_sequence('audit_logs', 'logid'),
                COALESCE((SELECT MAX(logid) FROM audit_logs), 0) + 1,
                false
            )
        """)
        print("✅ audit_logs sequence realigned.")
    except Exception as e:
        print("Seq fix error:", e)

fix_audit_seq()
ensure_schema()
ensure_primary_keys()

# ------------------------------------------------------------
# 🧠 AUTO-FIX FOR MISSING DEPARTMENTS / CATEGORIES
# ------------------------------------------------------------
def auto_fix_references():
    """Automatically fill missing department/category records and normalize them."""
    conn = get_clean_connection()
    try:
        print("🔄 Auto-fixing department and category references...")

        # 1️⃣ Handle missing departments
        missing_deps = conn.execute(text("""
            SELECT DISTINCT departmentid FROM complaints
            WHERE departmentid NOT IN (SELECT departmentid FROM departments)
        """)).fetchall()

        for row in missing_deps:
            depid = row[0]
            if depid and depid.strip():
                conn.execute(text("""
                    INSERT INTO departments (departmentid, departmentname, contactemail, headofficer)
                    VALUES (:d, :n, 'auto@civicpulse.gov', 'Auto Generated')
                    ON CONFLICT (departmentid) DO NOTHING
                """), {"d": depid, "n": depid.replace('_', ' ').title()})

        # 2️⃣ Handle missing categories
        missing_cats = conn.execute(text("""
            SELECT DISTINCT categoryid FROM complaints
            WHERE categoryid NOT IN (SELECT categoryid FROM categories)
        """)).fetchall()

        for row in missing_cats:
            catid = row[0]
            if catid and catid.strip():
                conn.execute(text("""
                    INSERT INTO categories (categoryid, categoryname, departmentid)
                    VALUES (:c, :n, NULL)
                    ON CONFLICT (categoryid) DO NOTHING
                """), {"c": catid, "n": catid.replace('_', ' ').title()})

        # 3️⃣ Clean duplicates — keep only official "D00X" ones
        conn.execute(text("""
            DELETE FROM departments
            WHERE departmentid NOT LIKE 'D%'
        """))

        # 4️⃣ Auto-assign department for orphaned categories
        conn.execute(text("""
            UPDATE categories SET departmentid = 'D001'
            WHERE departmentid IS NULL AND (
                categoryid LIKE 'CAT_E_%' OR
                categoryid ILIKE '%power%' OR categoryid ILIKE '%light%'
            );
        """))

        conn.execute(text("""
            UPDATE categories SET departmentid = 'D002'
            WHERE departmentid IS NULL AND (
                categoryid LIKE 'CAT_R_%' OR
                categoryid ILIKE '%road%' OR categoryid ILIKE '%traffic%' OR categoryid ILIKE '%parking%'
            );
        """))

        conn.execute(text("""
            UPDATE categories SET departmentid = 'D003'
            WHERE departmentid IS NULL AND (
                categoryid LIKE 'CAT_W_%' OR
                categoryid ILIKE '%water%' OR categoryid ILIKE '%pipe%'
            );
        """))

        conn.execute(text("""
            UPDATE categories SET departmentid = 'D004'
            WHERE departmentid IS NULL AND (
                categoryid LIKE 'CAT_S_%' OR
                categoryid ILIKE '%waste%' OR categoryid ILIKE '%garbage%' OR categoryid ILIKE '%tree%'
            );
        """))

        conn.execute(text("""
            UPDATE categories SET departmentid = 'D005'
            WHERE departmentid IS NULL AND (
                categoryid LIKE 'CAT_L_%' OR
                categoryid ILIKE '%street%' OR categoryid ILIKE '%lamp%'
            );
        """))

        conn.execute(text("""
            UPDATE categories SET departmentid = 'D006'
            WHERE departmentid IS NULL AND (
                categoryid LIKE 'CAT_H_%' OR
                categoryid ILIKE '%health%' OR categoryid ILIKE '%medical%'
            );
        """))

        # 5️⃣ Remove any remaining blank categories
        conn.execute(text("""
            DELETE FROM categories
            WHERE categoryid IS NULL OR TRIM(categoryid) = ''
        """))

        conn.commit()
        print("✅ Auto-fix + normalization complete — database is now consistent.")

    except Exception as e:
        print("❌ Auto-fix error:", e)
        conn.rollback()
    finally:
        conn.close()


# ------------------------------------------------------------
# 5️⃣ SEED DEFAULT DATA
# ------------------------------------------------------------
def seed_defaults():
    deps = [
        ("D001", "Electricity Department", "electricity@civicpulse.gov", "Ravi Sharma"),
        ("D002", "Water Supply Department", "water@civicpulse.gov", "Anita Mehta"),
        ("D003", "Roads & Transport", "roads@civicpulse.gov", "Amit Kumar")
    ]
    cats = [
        ("CAT_E_001", "Power Cut", "D001"),
        ("CAT_E_002", "Transformer Issue", "D001"),
        ("CAT_W_001", "Leakage", "D002"),
        ("CAT_W_002", "No Water Supply", "D002"),
        ("CAT_R_001", "Potholes", "D003"),
        ("CAT_R_002", "Road Damage", "D003")
    ]
    conn = get_clean_connection()
    try:
        for d in deps:
            conn.execute(text("""
                INSERT INTO departments (departmentid, departmentname, contactemail, headofficer)
                VALUES (:i,:n,:e,:h) ON CONFLICT (departmentid) DO NOTHING
            """), {"i": d[0], "n": d[1], "e": d[2], "h": d[3]})
        for c in cats:
            conn.execute(text("""
                INSERT INTO categories (categoryid, categoryname, departmentid)
                VALUES (:cid,:cn,:did) ON CONFLICT (categoryid) DO NOTHING
            """), {"cid": c[0], "cn": c[1], "did": c[2]})
        cnt = conn.execute(text("SELECT COUNT(*) FROM admins")).scalar()
        if not cnt:
            pw = "admin123"
            pw_hash = bcrypt.hashpw(pw.encode(), bcrypt.gensalt()).decode() if BCRYPT_AVAILABLE else pw
            conn.execute(text("""
                INSERT INTO admins (username, password_hash, role, must_change_password)
                VALUES ('admin', :p, 'superadmin', TRUE)
            """), {"p": pw_hash})
        conn.commit()
    except Exception as e:
        print("Seeding error:", e)
        conn.rollback()
    finally:
        conn.close()

from normalize_departments import normalize_database
normalize_database()
seed_defaults()
auto_fix_references()

# ------------------------------------------------------------
# 6️⃣ COMPLAINT INSERTION (SAFE)
# ------------------------------------------------------------
def insert_complaint_safe(citizenid, phone, departmentid, categoryid, complaint_text):
    """
    Fully safe insert: handles rollback + no nested transaction.
    """
    complaintid = f"CP{datetime.utcnow().strftime('%Y%m%d%H%M%S%f')[:-3]}{random.randint(100,999)}"
    conn = get_clean_connection()
    try:
        # Citizen upsert
        conn.execute(text("""
            INSERT INTO citizens (citizenid, phone, created_at)
            VALUES (:cid, :ph, CURRENT_TIMESTAMP)
            ON CONFLICT (phone) DO UPDATE
                SET citizenid = EXCLUDED.citizenid
        """), {"cid": citizenid, "ph": phone})

        # Complaint insert
        conn.execute(text("""
            INSERT INTO complaints (complaintid, citizenid, departmentid, categoryid,
                                    complaintdetails, complaintstatus, created_at)
            VALUES (:cid, :cit, :did, :cat, :det, 'Submitted', CURRENT_TIMESTAMP)
        """), {
            "cid": complaintid, "cit": citizenid, "did": departmentid,
            "cat": categoryid, "det": complaint_text.strip()
        })

        # Audit log
        conn.execute(text("""
            INSERT INTO audit_logs (action, actor, details)
            VALUES ('submit_complaint', :a, :d)
        """), {"a": citizenid or phone, "d": f"complaintid={complaintid}"})

        conn.commit()
        print(f"✅ Complaint inserted: {complaintid}")
        return complaintid

    except Exception as e:
        print("❌ insert_complaint_safe:", e)
        traceback.print_exc()
        try:
            conn.rollback()
        except Exception:
            pass
        raise
    finally:
        conn.close()


# ------------------------------------------------------------
# 7️⃣ LIGHT AI / FALLBACK SUMMARIZER
# ------------------------------------------------------------
def summarize_text(text, max_sent=3):
    import re
    if not text:
        return ""
    sents = re.split(r'(?<=[.!?])\s+', text)
    if len(sents) <= max_sent:
        return text
    freq = {}
    for w in re.findall(r'\w+', text.lower()):
        if len(w) > 3:
            freq[w] = freq.get(w, 0) + 1
    scored = [(sum(freq.get(w, 0) for w in re.findall(r'\w+', s.lower())), i, s)
              for i, s in enumerate(sents)]
    top = [x[2] for x in sorted(sorted(scored, reverse=True)[:max_sent], key=lambda x: x[1])]
    return " ".join(top)

# ------------------------------------------------------------
# 🧠 AUTO CLASSIFICATION (Department + Category Prediction)
# ------------------------------------------------------------
def classify_complaint_text(text):
    """Predict department and category using ML model, fallback to keywords."""
    if not text.strip():
        return None, None
    try:
        if DEPARTMENT_MODEL and CATEGORY_MODEL:
            dep_pred = DEPARTMENT_MODEL.predict([text])[0]
            cat_pred = CATEGORY_MODEL.predict([text])[0]
            return dep_pred, cat_pred
    except Exception as e:
        print("AI classify error:", e)

    # fallback to keyword rules
    t = text.lower()
    rules = [
        (["power", "electric", "transformer", "voltage", "wire", "light"], ("D001", "CAT_E_001")),
        (["water", "leak", "pipe", "supply"], ("D002", "CAT_W_001")),
        (["road", "pothole", "traffic", "signal", "transport"], ("D003", "CAT_R_001")),
        (["garbage", "waste", "clean", "drain", "toilet"], ("D004", "CAT_S_001")),
        (["streetlight", "lamp", "bulb", "light not working"], ("D005", "CAT_L_001")),
        (["health", "hospital", "medical", "disease", "safety"], ("D006", "CAT_H_001")),
    ]
    for keywords, (dep, cat) in rules:
        if any(k in t for k in keywords):
            return dep, cat
    return None, None



# ------------------------------------------------------------
# 8️⃣ OTP HELPERS
# ------------------------------------------------------------
def make_otp():
    return f"{random.randint(100000,999999)}"

def store_otp(phone, otp, ttl=300):
    st.session_state[f"otp_{phone}"] = {"otp": otp, "exp": time.time() + ttl}

def check_otp(phone, otp_in):
    rec = st.session_state.get(f"otp_{phone}")
    if not rec:
        return False, "No OTP requested"
    if time.time() > rec["exp"]:
        return False, "OTP expired"
    return (rec["otp"] == otp_in), ("OK" if rec["otp"] == otp_in else "Invalid OTP")


# ------------------------------------------------------------
# 9️⃣ STREAMLIT PAGE CONFIG
# ------------------------------------------------------------
st.set_page_config(page_title="CivicPulse", page_icon="🏙️", layout="wide")
st.title("🏙️ CivicPulse — Citizen Engagement Portal")

if "logged_in" not in st.session_state:
    st.session_state.logged_in = False
    st.session_state.role = None
    st.session_state.user_id = None
    st.session_state.user_phone = None

# ------------------------------------------------------------
# 🔐 LOGIN SECTION
# ------------------------------------------------------------
# ------------------------------------------------------------
# 🔐 LOGIN SECTION
# ------------------------------------------------------------
if not st.session_state.logged_in:
    col1, col2 = st.columns(2)

    # ------------------ ADMIN LOGIN ------------------
    with col1:
        st.subheader("🔐 Admin Login")
        user = st.text_input("Username")
        pw = st.text_input("Password", type="password")

        if st.button("Login as Admin"):
            df = fetch_df("SELECT * FROM admins WHERE username=:u", {"u": user})

            if df.empty:
                st.error("No such admin.")
            else:
                row = df.iloc[0]
                ph = row["password_hash"]

                # ✅ Handle both bcrypt and plain-text passwords safely
                ok = False
                try:
                    if BCRYPT_AVAILABLE and isinstance(ph, str) and ph.startswith("$2b$"):
                        ok = bcrypt.checkpw(pw.encode(), ph.encode())
                    else:
                        ok = (pw == ph)
                except Exception:
                    ok = (pw == ph)

                if ok:
                    st.session_state.logged_in = True
                    st.session_state.role = "admin"
                    st.session_state.admin_username = user
                    st.success("Logged in as admin.")
                    try:
                        # Supports Streamlit >=1.51 and older versions
                        if hasattr(st, "rerun"):
                            st.rerun()
                        elif hasattr(st, "experimental_rerun"):
                            st.experimental_rerun()
                        else:
                            st.session_state["_needs_refresh"] = True
                            st.stop()
                    except Exception:
                        st.session_state["_needs_refresh"] = True
                        st.stop()
                else:
                    st.error("Wrong password.")

    # ------------------ CITIZEN LOGIN ------------------
    with col2:
        st.subheader("📱 Citizen Login (OTP)")
        phone = st.text_input("Phone (+91...)")
        cid = st.text_input("Citizen ID (optional)")
        if st.button("Send OTP"):
            if not phone.strip():
                st.error("Enter phone.")
            else:
                otp = make_otp()
                store_otp(phone, otp)
                print(f"[DEV] OTP for {phone} = {otp}")
                st.session_state["_pending_phone"] = phone
                st.session_state["_pending_id"] = cid or phone
                st.success("OTP generated (check console).")

        otp_in = st.text_input("Enter OTP", type="password")
        if st.button("Verify OTP"):
            ph = st.session_state.get("_pending_phone", phone)
            ok, msg = check_otp(ph, otp_in.strip())
            if ok:
                st.session_state.logged_in = True
                st.session_state.role = "user"
                st.session_state.user_phone = ph
                st.session_state.user_id = st.session_state.get("_pending_id", ph)
                st.success("OTP verified!")
                if hasattr(st, "rerun"):
                    st.rerun()
                elif hasattr(st, "experimental_rerun"):
                    st.experimental_rerun()
            else:
                st.error(msg)

# ------------------------------------------------------------
# 🧍‍♂️ CITIZEN DASHBOARD
# ------------------------------------------------------------
elif st.session_state.role == "user":
    st.sidebar.write(f"📞 Logged in as: {st.session_state.user_phone}")
    if st.sidebar.button("Logout"):
        st.session_state.clear()
        st.rerun()


    st.header("📝 File a Complaint")

    dept_df = fetch_df("SELECT departmentid, departmentname FROM departments ORDER BY departmentname;")
    if dept_df.empty:
        st.error("No departments found.")
        st.stop()

    dep_labels = [f"{r['departmentname']} ({r['departmentid']})" for _, r in dept_df.iterrows()]
    dep_map = dict(zip(dep_labels, dept_df["departmentid"]))
    dep_choice = st.selectbox("Department", dep_labels)

    cat_df = fetch_df("SELECT categoryid, categoryname FROM categories WHERE departmentid=:d",
                      {"d": dep_map[dep_choice]})
    cat_labels = [f"{r['categoryname']} ({r['categoryid']})" for _, r in cat_df.iterrows()]
    cat_map = dict(zip(cat_labels, cat_df["categoryid"]))
    cat_choice = st.selectbox("Category", cat_labels)

    with st.form("complaint_form", clear_on_submit=True):
        desc = st.text_area("Complaint Details *", placeholder="Describe the issue ...")
        loc = st.text_input("Location *", placeholder="Street / Area")

        photos = st.text_input("Photo URLs (optional)")

        # 🧠 AI auto-detect department & category
        auto_dep, auto_cat = classify_complaint_text(desc or "")
        if auto_dep and auto_cat:
            st.info(f"🧠 Auto-detected Department: {auto_dep}, Category: {auto_cat}")
        else:
            st.warning("⚠️ Could not auto-detect. Please select manually.")

        sub = st.form_submit_button("📨 Submit Complaint")



        if sub:
            if not desc.strip() or not loc.strip():
                st.error("Please fill required fields.")
            else:
                full = f"{desc.strip()}\n\nLocation: {loc.strip()}"
                if photos.strip():
                    full += f"\nPhotos: {photos.strip()}"
                try:
                    cid = insert_complaint_safe(
                        st.session_state.user_id,
                        st.session_state.user_phone,
                        auto_dep or dep_map[dep_choice],
                        auto_cat or cat_map[cat_choice],
                        full
                    )

                    st.success(f"Complaint submitted! ID: {cid}")
                    summary = summarize_text(full)
                    html_block = f"""
                    <div style='background:#fff;border-radius:8px;padding:16px;
                                box-shadow:0 6px 20px rgba(0,0,0,0.12);
                                position:fixed;top:18%;left:24%;width:52%;z-index:99999;'>
                        <h4>AI Summary</h4>
                        <div style='white-space:pre-wrap;'>{html.escape(summary)}</div>
                    </div>
                    <script>
                        setTimeout(() => {{
                            const box=document.querySelector('div[style*="z-index:99999"]');
                            if(box) box.remove();
                        }}, 8000);
                    </script>
                    """
                    components.html(html_block, height=240)
                except Exception as e:
                    st.error(f"Failed: {e}")

    st.divider()
    st.subheader("📜 Your Complaints")
    hist = fetch_df("""
        SELECT complaintid, departmentid, categoryid, complaintstatus, created_at
        FROM complaints
        WHERE citizenid=:cid OR citizenid=:ph
        ORDER BY created_at DESC
    """, {"cid": st.session_state.user_id, "ph": st.session_state.user_phone})
    if hist.empty:
        st.info("No complaints yet.")
    else:
        st.dataframe(hist, width='stretch')
# ------------------------------------------------------------
# Part 3 — ADMIN DASHBOARD, MANAGEMENT, EXPORTS, STATUS, SUMMARIES
# ------------------------------------------------------------

# small helper to rerun in a way that supports multiple streamlit versions
def safe_rerun():
    try:
        if hasattr(st, "experimental_rerun"):
            st.rerun()
        else:
            st.session_state["_needs_refresh"] = True
            st.stop()
    except Exception:
        st.session_state["_needs_refresh"] = True
        try:
            st.stop()
        except Exception:
            pass

def ai_summarize(text):
    try:
        return summarize_text(text)
    except Exception:
        return text or ""

# Admin-only UI
def admin_dashboard_ui():
    st.header("🧭 Admin Dashboard")
    st.sidebar.header("Filters & Actions")

    # load dynamic lists
    dep_df = fetch_df("SELECT departmentid, departmentname FROM departments ORDER BY departmentname;")
    cat_df = fetch_df("SELECT categoryid, categoryname, departmentid FROM categories ORDER BY categoryname;")

    if dep_df.empty:
        st.warning("No departments found. Use 'Add Department' below.")
    # Sidebar filters
    dep_list = ["ALL"] + (dep_df["departmentid"].tolist() if not dep_df.empty else [])
    sel_dep = st.sidebar.selectbox("Department", dep_list, key="admin_filter_dep")

    # category choices depend on department
    if sel_dep != "ALL":
        relevant_cats = cat_df[cat_df["departmentid"] == sel_dep]
        cat_list = ["ALL"] + relevant_cats["categoryid"].tolist()
    else:
        cat_list = ["ALL"] + (cat_df["categoryid"].tolist() if not cat_df.empty else [])
    sel_cat = st.sidebar.selectbox("Category", cat_list, key="admin_filter_cat")

    sel_status = st.sidebar.selectbox("Status", ["ALL", "Submitted", "In Progress", "Resolved", "Closed"], key="admin_filter_status")

    date_from = st.sidebar.date_input("From (optional)", value=None, key="admin_filter_from")
    date_to = st.sidebar.date_input("To (optional)", value=None, key="admin_filter_to")

    # Build SQL with params
    def get_filtered_complaints():
        sql = """
            SELECT c.complaintid, c.citizenid, c.departmentid, d.departmentname,
                c.categoryid, k.categoryname, c.complaintdetails,
                c.priority, c.predicted_sla_hrs,
                c.complaintstatus, c.created_at
            FROM complaints c
            LEFT JOIN departments d ON c.departmentid = d.departmentid
            LEFT JOIN categories k ON c.categoryid = k.categoryid
            WHERE 1=1
        """
        params = {}
        if sel_dep != "ALL":
            sql += " AND c.departmentid = :dep"
            params["dep"] = sel_dep
        if sel_cat != "ALL":
            sql += " AND c.categoryid = :cat"
            params["cat"] = sel_cat
        if sel_status != "ALL":
            sql += " AND c.complaintstatus = :st"
            params["st"] = sel_status
        if date_from:
            sql += " AND c.created_at::date >= :df"
            params["df"] = date_from
        if date_to:
            sql += " AND c.created_at::date <= :dt"
            params["dt"] = date_to
        sql += " ORDER BY c.created_at DESC"
        return fetch_df(sql, params)

    df = get_filtered_complaints()

    from scripts.sla_priority import predict_sla_hours, compute_priority

    df = get_filtered_complaints()

    if not df.empty:
        # Predict SLA and priority for display
        df["priority"] = df["priority"].fillna("Low")
        df["predicted_sla_hrs"] = df["predicted_sla_hrs"].fillna(24)

        # 🚦 Priority Overview metrics
        total = len(df)
        high = len(df[df["priority"] == "High"])
        medium = len(df[df["priority"] == "Medium"])
        low = len(df[df["priority"] == "Low"])

        st.markdown("### 🚦 Priority Overview")
        col1, col2, col3, col4 = st.columns(4)
        col1.metric("Total Complaints", total)
        col2.metric("High Priority", high)
        col3.metric("Medium Priority", medium)
        col4.metric("Low Priority", low)

        # 🚨 High-priority alert (optional)
        critical = df[df["priority"] == "High"]
        if not critical.empty:
            st.warning(f"⚠️ {len(critical)} High-priority complaints need attention!")

        st.dataframe(df[[
            "complaintid", "departmentid", "categoryid",
            "priority", "predicted_sla_hrs", "complaintstatus", "created_at"
        ]], width='stretch')

        critical = df[df["priority"] == "High"]
        if not critical.empty:
            st.warning(f"⚠️ {len(critical)} High-priority complaints need attention!")

        st.subheader("📂 Complaints")
        if df.empty:
            st.info("No complaints found for selected filters.")
        else:
            st.dataframe(df, width='stretch')
            csv_bytes = df.to_csv(index=False).encode("utf-8")
            st.download_button("⬇️ Download filtered CSV", csv_bytes, file_name="complaints_filtered.csv", mime="text/csv")

            # analytics
            st.markdown("---")
            st.subheader("📊 Analytics")
            c1, c2 = st.columns(2)
            with c1:
                if "departmentname" in df:
                    try:
                        dept_count = df.groupby("departmentname").size().reset_index(name="count")
                        chart = alt.Chart(dept_count).mark_bar().encode(
                            x=alt.X("departmentname:N", sort="-y", title="Department"),
                            y=alt.Y("count:Q", title="Count"),
                            tooltip=["departmentname", "count"]
                        ).properties(height=350)
                        st.altair_chart(chart, width='stretch')
                    except Exception:
                        st.info("Unable to render department chart.")
            with c2:
                if "complaintstatus" in df:
                    try:
                        status_count = df.groupby("complaintstatus").size().reset_index(name="count")
                        pie = alt.Chart(status_count).mark_arc().encode(
                            theta="count:Q",
                            color="complaintstatus:N",
                            tooltip=["complaintstatus", "count"]
                        ).properties(height=350)
                        st.altair_chart(pie, width='stretch')
                    except Exception:
                        st.info("Unable to render status chart.")

    # Manage departments & categories
    st.markdown("---")
    st.subheader("🏷️ Manage Departments & Categories")
    d1, d2 = st.columns(2)
    with d1:
        st.markdown("**Add Department**")
        new_dep_id = st.text_input("Department ID", key="admin_new_dep_id")
        new_dep_name = st.text_input("Department Name", key="admin_new_dep_name")
        new_dep_email = st.text_input("Contact Email", key="admin_new_dep_email")
        new_dep_head = st.text_input("Head Officer", key="admin_new_dep_head")
        if st.button("Create Department", key="admin_btn_create_dep"):
            if not new_dep_id or not new_dep_name:
                st.error("Enter both ID and Name.")
            else:
                try:
                    execute_write("INSERT INTO departments (departmentid, departmentname, contactemail, headofficer) VALUES (:i,:n,:e,:h)",
                                  {"i": new_dep_id.strip(), "n": new_dep_name.strip(), "e": new_dep_email.strip(), "h": new_dep_head.strip()})
                    execute_write("INSERT INTO audit_logs (action, actor, details) VALUES (:a,:actor,:d)",
                                  {"a":"create_department","actor":st.session_state.get("admin_username","admin"),"d":new_dep_id.strip()})
                    st.success("Department created.")
                    safe_rerun()
                except Exception as e:
                    st.error("Create failed: " + str(e))

    with d2:
        st.markdown("**Add Category**")
        dep_opts = dep_df["departmentid"].tolist() if not dep_df.empty else []
        dep_choice = st.selectbox("Department", dep_opts, key="admin_cat_dep")
        new_cat_id = st.text_input("Category ID", key="admin_new_cat_id")
        new_cat_name = st.text_input("Category Name", key="admin_new_cat_name")
        if st.button("Create Category", key="admin_btn_create_cat"):
            if not new_cat_id or not new_cat_name or not dep_choice:
                st.error("Fill all fields.")
            else:
                try:
                    execute_write("INSERT INTO categories (categoryid, categoryname, departmentid) VALUES (:cid,:cname,:did)",
                                  {"cid": new_cat_id.strip(), "cname": new_cat_name.strip(), "did": dep_choice})
                    execute_write("INSERT INTO audit_logs (action, actor, details) VALUES (:a,:actor,:d)",
                                  {"a":"create_category","actor":st.session_state.get("admin_username","admin"),"d":new_cat_id.strip()})
                    st.success("Category created.")
                    safe_rerun()
                except Exception as e:
                    st.error("Create failed: " + str(e))

    # List & delete depts/categories
    st.markdown("**Existing Departments**")
    try:
        deps = fetch_df("SELECT departmentid, departmentname, contactemail, headofficer FROM departments ORDER BY departmentid;")
        st.dataframe(deps, width='stretch')
        del_dep = st.text_input("Delete Department ID (danger)", key="admin_del_dep")
        if st.button("Delete Department", key="admin_btn_delete_dep"):
            if not del_dep:
                st.error("Enter an ID.")
            else:
                try:
                    execute_write("DELETE FROM departments WHERE departmentid = :d", {"d": del_dep})
                    execute_write("INSERT INTO audit_logs (action, actor, details) VALUES (:a,:actor,:d)",
                                  {"a":"delete_department","actor":st.session_state.get("admin_username","admin"),"d":del_dep})
                    st.success("Department deleted.")
                    safe_rerun()
                except Exception as e:
                    st.error("Delete failed: " + str(e))
    except Exception as e:
        st.error("Failed to load departments: " + str(e))

    st.markdown("**Existing Categories**")
    try:
        cats = fetch_df("SELECT categoryid, categoryname, departmentid FROM categories ORDER BY departmentid, categoryid;")
        st.dataframe(cats, width='stretch')
        del_cat = st.text_input("Delete Category ID (danger)", key="admin_del_cat")
        if st.button("Delete Category", key="admin_btn_delete_cat"):
            if not del_cat:
                st.error("Enter an ID.")
            else:
                try:
                    execute_write("DELETE FROM categories WHERE categoryid = :c", {"c": del_cat})
                    execute_write("INSERT INTO audit_logs (action, actor, details) VALUES (:a,:actor,:d)",
                                  {"a":"delete_category","actor":st.session_state.get("admin_username","admin"),"d":del_cat})
                    st.success("Category deleted.")
                    safe_rerun()
                except Exception as e:
                    st.error("Delete failed: " + str(e))
    except Exception as e:
        st.error("Failed to load categories: " + str(e))

    # Inspect a single complaint
    st.markdown("---")
    st.subheader("🔍 Inspect Complaint")
    inspect_id = st.text_input("Complaint ID", key="admin_inspect_id")
    if st.button("Load Complaint", key="admin_btn_load_complaint"):
        if not inspect_id.strip():
            st.error("Enter complaint ID.")
        else:
            try:
                rec = fetch_df("""
                    SELECT c.*, d.departmentname, k.categoryname
                    FROM complaints c
                    LEFT JOIN departments d ON c.departmentid = d.departmentid
                    LEFT JOIN categories k ON c.categoryid = k.categoryid
                    WHERE c.complaintid = :cid
                """, {"cid": inspect_id.strip()})
                if rec.empty:
                    st.error("Not found.")
                else:
                    st.session_state["current_complaint"] = rec.iloc[0].to_dict()
                    safe_rerun()
            except Exception as e:
                st.error("Load failed: " + str(e))

    cmp = st.session_state.get("current_complaint")
    if cmp:
        st.markdown(f"### Complaint ID: {cmp.get('complaintid')}")
        st.write(f"**Citizen ID:** {cmp.get('citizenid')}")
        st.write(f"**Department:** {cmp.get('departmentname') or cmp.get('departmentid')}")
        st.write(f"**Category:** {cmp.get('categoryname') or cmp.get('categoryid')}")
        st.write("**Full details:**")
        st.warning(cmp.get("complaintdetails") or "No details available.")

        # AI Summarize
        if st.button("🧠 AI Summarize this complaint", key=f"admin_ai_sum_{cmp.get('complaintid')}"):
            summ = ai_summarize(cmp.get("complaintdetails"))
            st.session_state["ai_summary"] = summ
            st.text_area("AI Summary (editable)", value=summ, height=140, key="admin_ai_summary_text")

        # Save summary
        if st.session_state.get("ai_summary"):
            if st.button("💾 Save AI Summary", key=f"admin_save_summary_{cmp.get('complaintid')}"):
                try:
                    safe_summary_store(cmp.get("complaintid"), st.session_state.get("ai_summary"))
                    st.success("Summary saved.")
                except Exception as e:
                    st.error("Save failed: " + str(e))

        # Status update
        current_status = cmp.get("complaintstatus") or "Submitted"
        statuses = ["Submitted", "In Progress", "Resolved", "Closed"]
        if current_status not in statuses:
            statuses = [current_status] + statuses
        new_status = st.selectbox("Change status to", statuses, index=statuses.index(current_status), key="admin_status_select")
        if st.button("Update status", key="admin_update_status_btn"):
            if new_status != current_status:
                try:
                    update_status(cmp.get("complaintid"), new_status, actor=st.session_state.get("admin_username","admin"))
                    st.success("Status updated.")
                    safe_rerun()
                except Exception as e:
                    st.error("Update failed: " + str(e))
            else:
                st.info("No change.")

    # Export any table
    st.markdown("---")
    st.subheader("📤 Export Data Tables")
    tables = ["citizens", "departments", "categories", "complaints", "admins", "summaries", "audit_logs"]
    sel_table = st.selectbox("Select table", tables, key="admin_export_table")
    if st.button("Download Table", key="admin_export_btn"):
        try:
            df_t = fetch_df(f"SELECT * FROM {sel_table}")
            st.download_button(f"Download {sel_table}.csv", df_t.to_csv(index=False).encode("utf-8"), f"{sel_table}.csv", "text/csv")
        except Exception as e:
            st.error("Export failed: " + str(e))

    # --------------------------------------------------------------------
    # 🚨 High-Priority Area Alerts (Multiple Similar Complaints)
    # --------------------------------------------------------------------
    st.markdown("---")
    st.subheader("🚨 High-Priority Areas (Auto-Detected)")

    priority_df = detect_high_priority_areas()
    if priority_df.empty:
        st.info("No high-priority clusters detected — all areas stable.")
    else:
        st.dataframe(priority_df, width='stretch')
        st.warning("⚠️ These areas have multiple unresolved complaints — prioritize investigation.")


    # Admin create / delete accounts
    st.markdown("---")
    st.subheader("🧑‍💼 Manage Admins")
    new_admin = st.text_input("New admin username (email)", key="admin_create_user")
    new_admin_pw = st.text_input("New admin password", type="password", key="admin_create_pw")
    must_change = st.checkbox("Require password change on first login", key="admin_create_must")
    if st.button("Create Admin", key="admin_create_btn"):
        if not new_admin or not new_admin_pw:
            st.error("Fill both fields.")
        else:
            try:
                create_admin(new_admin.strip(), new_admin_pw, role="admin", must_change_password=must_change)
                st.success("Admin created.")
                safe_rerun()
            except Exception as e:
                st.error("Create failed: " + str(e))

    admins = fetch_df("SELECT username, role, must_change_password FROM admins ORDER BY username;")
    st.dataframe(admins, width='stretch')
    del_user = st.text_input("Delete admin (username)", key="admin_del_user")
    if st.button("Delete Admin", key="admin_del_btn"):
        if not del_user:
            st.error("Enter username.")
        elif del_user == st.session_state.get("admin_username"):
            st.error("Cannot delete currently logged-in user.")
        else:
            try:
                delete_admin(del_user)
                st.success("Admin deleted.")
                safe_rerun()
            except Exception as e:
                st.error("Delete failed: " + str(e))

# ------------------------------------------------------------
# End of Part 3 — Full admin + citizen UI
# ------------------------------------------------------------
# ------------------------------------------------------------
# FINAL HELPERS (safe AI + admin utilities)
# ------------------------------------------------------------
def ai_summarize(text):
    """Simple fallback summarizer (same as summarize_text)."""
    try:
        return summarize_text(text)
    except Exception:
        return text or ""

def safe_summary_store(complaintid, summary_text):
    try:
        execute_write("""
            INSERT INTO summaries (complaintid, summary)
            VALUES (:cid, :s)
        """, {"cid": complaintid, "s": summary_text})
    except Exception as e:
        print("safe_summary_store:", e)

def update_status(complaintid, new_status, actor="system"):
    try:
        execute_write("""
            UPDATE complaints
            SET complaintstatus = :s
            WHERE complaintid = :cid
        """, {"s": new_status, "cid": complaintid})
        execute_write("""
            INSERT INTO audit_logs (action, actor, details)
            VALUES ('update_status', :a, :d)
        """, {"a": actor, "d": f"{complaintid} → {new_status}"})
    except Exception as e:
        print("update_status:", e)

def create_admin(username, password, role="admin", must_change_password=False):
    try:
        pw_hash = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode() if BCRYPT_AVAILABLE else password
        execute_write("""
            INSERT INTO admins (username, password_hash, role, must_change_password)
            VALUES (:u,:p,:r,:m)
            ON CONFLICT (username) DO NOTHING
        """, {"u": username, "p": pw_hash, "r": role, "m": must_change_password})
    except Exception as e:
        print("create_admin:", e)

def delete_admin(username):
    try:
        execute_write("DELETE FROM admins WHERE username = :u", {"u": username})
        execute_write("INSERT INTO audit_logs (action, actor, details) VALUES ('delete_admin','system',:u)", {"u": username})
    except Exception as e:
        print("delete_admin:", e)


# show admin UI if admin
# ============================================================
# 🩺 AUTO-HEAL DATABASE CONSISTENCY (ADMIN DASHBOARD CHECK)
# ============================================================

def check_data_consistency():
    """Quickly check for missing or orphaned references."""
    issues = []
    try:
        with engine.connect() as conn:
            bad_deps = conn.execute(text("""
                SELECT COUNT(*) FROM complaints
                WHERE departmentid NOT IN (SELECT departmentid FROM departments)
            """)).scalar()

            bad_cats = conn.execute(text("""
                SELECT COUNT(*) FROM complaints
                WHERE categoryid NOT IN (SELECT categoryid FROM categories)
            """)).scalar()

            null_deps = conn.execute(text("""
                SELECT COUNT(*) FROM categories WHERE departmentid IS NULL OR departmentid = ''
            """)).scalar()

            if bad_deps > 0:
                issues.append(f"🧩 {bad_deps} complaint(s) reference non-existent departments.")
            if bad_cats > 0:
                issues.append(f"🧩 {bad_cats} complaint(s) reference non-existent categories.")
            if null_deps > 0:
                issues.append(f"🧩 {null_deps} category records have no department assigned.")
    except Exception as e:
        st.error(f"Data check failed: {e}")
    return issues


def show_integrity_checker():
    """Display a Streamlit warning if data integrity issues exist."""
    issues = check_data_consistency()
    if issues:
        with st.expander("⚠️ Data Integrity Alert — Inconsistencies Found!", expanded=True):
            st.warning("Some department/category references are missing or orphaned.")
            for i in issues:
                st.write("-", i)
            if st.button("🛠️ Auto-Fix Now"):
                with st.spinner("Running automatic database repair... please wait ⏳"):
                    time.sleep(1)

                try:
                    from normalize_departments import normalize_database
                    normalize_database()
                    auto_fix_references()
                    st.success("✅ Database successfully auto-healed!")
                    time.sleep(2)
                    if hasattr(st, "rerun"):
                        st.rerun()
                    elif hasattr(st, "experimental_rerun"):
                        st.experimental_rerun()
                except Exception as e:
                    st.error(f"Auto-heal failed: {e}")
    else:
        st.info("✅ Database integrity check passed — all records consistent.")


# Run integrity check on admin login
if st.session_state.get("role") == "admin":
    st.sidebar.markdown("----")
    st.sidebar.markdown("🩺 **Data Integrity Tools**")
    if st.sidebar.button("Run Integrity Check Now"):
        show_integrity_checker()

if st.session_state.get("logged_in") and st.session_state.get("role") == "admin":
    try:
        admin_dashboard_ui()
    except Exception as e:
        st.error("Admin dashboard failed: " + str(e))
        print("Admin dashboard traceback:", traceback.format_exc())

if __name__ == "__main__":
    print("🩺 Running startup integrity check...")
    try:
        auto_fix_references()
    except Exception as e:
        print("Startup auto-fix skipped:", e)
