import pandas as pd
from sqlalchemy import create_engine, text

DATABASE_URI = "postgresql+psycopg2://postgres:postgres123@localhost:5432/civicpulse_db"
engine = create_engine(DATABASE_URI)

def safe_int(value, default=0):
    """Safely convert to int, handling 'Not Provided', NaN, etc."""
    if pd.isna(value):
        return default
    value_str = str(value).strip()
    if value_str.lower() in ['not provided', 'null', 'none', '', 'nan']:
        return default
    try:
        return int(float(value_str.split('.')[0]))
    except:
        return default

def safe_str(value, default='Unknown'):
    """Safely convert to string, handling NaN"""
    if pd.isna(value):
        return default
    value_str = str(value).strip()
    if value_str.lower() in ['not provided', 'null', 'none', 'nan']:
        return default
    return value_str

with engine.begin() as conn:
    print("Step 1: Citizens...")
    citizens_df = pd.read_csv('Citizen.csv')
    conn.execute(text("DELETE FROM citizens"))
    
    for _, row in citizens_df.iterrows():
        conn.execute(text("INSERT INTO citizens (citizenid, citizenname, age) VALUES (:cid, :name, :age)"), {
            "cid": row['CitizenID'],
            "name": safe_str(row['CitizenName']),
            "age": safe_int(row['Age'])
        })
    print(f"✅ {len(citizens_df)} citizens imported")

    print("Step 2: Departments...")
    dept_df = pd.read_csv('Department.csv')
    conn.execute(text("DELETE FROM departments"))
    for _, row in dept_df.iterrows():
        conn.execute(text("INSERT INTO departments (departmentid, departmentname) VALUES (:did, :dname)"), {
            "did": row['DepartmentID'], 
            "dname": safe_str(row['Department'])
        })
    print(f"✅ {len(dept_df)} departments imported")

    print("Step 3: Categories...")
    cat_df = pd.read_csv('Category.csv')
    conn.execute(text("DELETE FROM categories"))
    for _, row in cat_df.iterrows():
        conn.execute(text("INSERT INTO categories (categoryid, categoryname) VALUES (:cid, :cname)"), {
            "cid": row['CategoryID'], 
            "cname": safe_str(row['Category'])
        })
    print(f"✅ {len(cat_df)} categories imported")

    print("Step 4: Complaints (THE IMPORTANT ONE!)...")
    complaints_df = pd.read_csv('Complaint.csv')
    conn.execute(text("DELETE FROM complaints"))
    
    success = 0
    for idx, row in complaints_df.iterrows():
        # THIS IS THE KEY MAPPING: CSV 'Complaint' -> DB 'complaintdetails'
        complaint_text = safe_str(row['Complaint'], 'No description provided')
        status = safe_str(row['Status'], 'Submitted')
        
        # NO WARD COLUMN - removed it!
        conn.execute(text("""
            INSERT INTO complaints 
            (complaintid, citizenid, departmentid, categoryid, 
             complaintdetails, complaintstatus, created_at)
            VALUES (:cid, :citid, :did, :catid, :details, :status, CURRENT_TIMESTAMP)
        """), {
            "cid": row['ComplaintID'], 
            "citid": row['CitizenID'], 
            "did": row['DepartmentID'], 
            "catid": row['CategoryID'],
            "details": complaint_text,
            "status": status
        })
        
        success += 1
        if success <= 5:
            print(f"  ✓ {row['ComplaintID']}: {complaint_text[:60]}...")
    
    print(f"✅ {success} complaints imported with descriptions!")
    
    # Verify
    print("\n🔍 Verification - Sample from database:")
    result = conn.execute(text("""
        SELECT complaintid, LEFT(complaintdetails, 70) as preview, LENGTH(complaintdetails) as len
        FROM complaints 
        WHERE complaintdetails IS NOT NULL
        ORDER BY complaintid
        LIMIT 5
    """))
    
    for row in result:
        print(f"  {row[0]}: {row[1]}... ({row[2]} chars)")
    
    # Statistics
    stats = conn.execute(text("""
        SELECT 
            COUNT(*) as total,
            COUNT(CASE WHEN complaintdetails IS NOT NULL 
                       AND complaintdetails != 'No description provided' 
                       AND LENGTH(complaintdetails) > 10 THEN 1 END) as with_real_desc
        FROM complaints
    """)).fetchone()
    
    print(f"\n📊 Final Statistics:")
    print(f"   Total complaints: {stats[0]}")
    print(f"   With real descriptions: {stats[1]}")

print("\n" + "="*70)
print("🎉 SUCCESS! ALL DATA IMPORTED!")
print("="*70)
print("\n✅ Your complaint descriptions are now in the database!")
print("\n📍 Next Step:")
print("   1. Close any running Streamlit app (Ctrl+C)")
print("   2. Restart: streamlit run app.py")
print("   3. Login as admin and check the complaints table")
print("   4. Descriptions should now be fully visible!")
print("\n" + "="*70)
