import pandas as pd
import random
from datetime import datetime, timedelta

# Step 1: Create Departments (already good in your repo)
departments_data = {
    'departmentid': ['D001', 'D002', 'D003', 'D004', 'D005', 'D006', 'D007', 'D008', 'D009'],
    'departmentname': [
        'Public Works Department',
        'Water Supply',
        'Sanitation Department',
        'Electricity Department',
        'Traffic Management',
        'Horticulture Department',
        'Road Infrastructure',
        'Waste Management',
        'Street Lighting'
    ]
}
df_departments = pd.DataFrame(departments_data)

# Step 2: Create Categories WITH departmentid foreign key
categories_data = {
    'categoryid': ['CAT001', 'CAT002', 'CAT003', 'CAT004', 'CAT005', 'CAT006', 'CAT007', 'CAT008'],
    'categoryname': [
        'Road / Infrastructure',
        'Water Related',
        'Waste & Sanitation',
        'Streetlight Issue',
        'Drainage',
        'Tree / Plantation',
        'Traffic Signal',
        'Power Cut'
    ],
    'departmentid': ['D007', 'D002', 'D008', 'D009', 'D001', 'D006', 'D005', 'D004']  # MAPPED!
}
df_categories = pd.DataFrame(categories_data)

# Step 3: Create Citizens with proper schema
# Generate 1000 citizens with realistic data
def generate_phone():
    return f"+91{random.randint(7000000000, 9999999999)}"

citizens_data = []
names = ['Deepak Sharma', 'Nisha Verma', 'Pooja Singh', 'Rohit Mehra', 'Kavita Sharma',
         'Raj Kumar', 'Amit Patel', 'Priya Gupta', 'Vikram Singh', 'Anita Rao']

for i in range(1, 1001):
    citizens_data.append({
        'citizenid': f'C{str(i).zfill(4)}',
        'phone': generate_phone(),
        'created_at': (datetime(2023, 1, 1) + timedelta(days=random.randint(0, 300))).strftime('%Y-%m-%d %H:%M:%S')
    })

df_citizens = pd.DataFrame(citizens_data)

# Step 4: Create Complaints with ALL foreign keys
complaints_sample = [
    ("CMP00001", "C0001", "D007", "CAT001", "2023-10-01", "about broken drainage cover in", "Submitted"),
    ("CMP00002", "C0002", "D002", "CAT002", "2023-04-10", "irregular water supply in", "In Progress"),
    ("CMP00003", "C0003", "D008", "CAT003", "2023-07-10", "garbage burning in open space.", "Resolved"),
    ("CMP00004", "C0004", "D009", "CAT004", "2023-09-10", "streetlight failure near Sector 14, Gurugram border.", "Submitted"),
    ("CMP00005", "C0005", "D001", "CAT005", "2023-12-10", "about blocked manhole in", "Closed"),
]

complaints_data = []
for i, (cid, citizenid, deptid, catid, date_str, details, status) in enumerate(complaints_sample):
    complaints_data.append({
        'complaintid': cid,
        'citizenid': citizenid,
        'departmentid': deptid,
        'categoryid': catid,
        'complaintdetails': f"{date_str} {details}",
        'complaintstatus': status,
        'created_at': f"{date_str} 10:30:00"
    })

# Generate 1500 more complaints
for i in range(6, 1507):
    cid = f"CMP{str(i).zfill(5)}"
    citizenid = f"C{str(random.randint(1, 1000)).zfill(4)}"
    deptid = random.choice(df_departments['departmentid'].tolist())
    # Get categories for this department
    dept_cats = df_categories[df_categories['departmentid'] == deptid]['categoryid'].tolist()
    catid = random.choice(dept_cats) if dept_cats else 'CAT001'
    date = datetime(2023, 1, 1) + timedelta(days=random.randint(0, 300))
    status = random.choice(['Submitted', 'In Progress', 'Resolved', 'Closed'])
    complaints_data.append({
        'complaintid': cid,
        'citizenid': citizenid,
        'departmentid': deptid,
        'categoryid': catid,
        'complaintdetails': f"Complaint about {catid} issue in area XYZ",
        'complaintstatus': status,
        'created_at': date.strftime('%Y-%m-%d %H:%M:%S')
    })

df_complaints = pd.DataFrame(complaints_data)

# Step 5: Create Admins table
admins_data = {
    'username': ['admin', 'superadmin', 'operator'],
    'password_hash': ['$2b$12$hashed_password_1', '$2b$12$hashed_password_2', '$2b$12$hashed_password_3'],
    'role': ['admin', 'superadmin', 'operator']
}
df_admins = pd.DataFrame(admins_data)

# Step 6: Create Summaries table
summaries_data = {
    'summaryid': [1, 2, 3],
    'complaintid': ['CMP00001', 'CMP00002', 'CMP00003'],
    'summary': [
        'Drainage cover broken, needs immediate repair',
        'Water supply irregular for past 3 days',
        'Open garbage burning causing health hazard'
    ],
    'created_at': ['2023-10-02 09:00:00', '2023-04-11 14:30:00', '2023-07-11 11:15:00']
}
df_summaries = pd.DataFrame(summaries_data)

# Step 7: Create Audit Logs table
audit_logs_data = {
    'logid': [1, 2, 3],
    'action': ['LOGIN', 'COMPLAINT_CREATED', 'STATUS_UPDATE'],
    'actor': ['admin', 'C0001', 'admin'],
    'timestamp': ['2023-10-01 08:00:00', '2023-10-01 10:30:00', '2023-10-02 09:00:00']
}
df_audit_logs = pd.DataFrame(audit_logs_data)

# Save all CSVs
df_departments.to_csv('departments.csv', index=False)
df_categories.to_csv('categories.csv', index=False)
df_citizens.to_csv('citizens.csv', index=False)
df_complaints.to_csv('complaints.csv', index=False)
df_admins.to_csv('admins.csv', index=False)
df_summaries.to_csv('summaries.csv', index=False)
df_audit_logs.to_csv('audit_logs.csv', index=False)

print("✅ Generated all 7 CSV files with proper schema!")
print(f"   - departments.csv ({len(df_departments)} rows)")
print(f"   - categories.csv ({len(df_categories)} rows) with departmentid FK")
print(f"   - citizens.csv ({len(df_citizens)} rows)")
print(f"   - complaints.csv ({len(df_complaints)} rows) with all FKs")
print(f"   - admins.csv ({len(df_admins)} rows)")
print(f"   - summaries.csv ({len(df_summaries)} rows)")
print(f"   - audit_logs.csv ({len(df_audit_logs)} rows)")
