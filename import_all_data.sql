-- PART 1: Clear existing data (OPTIONAL - skip if you want to keep old data)
TRUNCATE TABLE summaries CASCADE;
TRUNCATE TABLE audit_logs CASCADE;
TRUNCATE TABLE complaints CASCADE;
TRUNCATE TABLE categories CASCADE;
TRUNCATE TABLE citizens CASCADE;
TRUNCATE TABLE departments CASCADE;
TRUNCATE TABLE admins CASCADE;

-- PART 2: Import Departments
COPY departments(departmentid, departmentname)
FROM 'D:\CivicPulseProject\dashboard\departments.csv'
DELIMITER ','
CSV HEADER;

-- PART 3: Import Categories (with departmentid FK)
COPY categories(categoryid, categoryname, departmentid)
FROM 'D:\CivicPulseProject\dashboard\categories.csv'
DELIMITER ','
CSV HEADER;

-- PART 4: Import Citizens
COPY citizens(citizenid, phone, created_at)
FROM 'D:\CivicPulseProject\dashboard\citizens.csv'
DELIMITER ','
CSV HEADER;

-- PART 5: Import Complaints (with all FKs)
COPY complaints(complaintid, citizenid, departmentid, categoryid, complaintdetails, complaintstatus, created_at)
FROM 'D:\CivicPulseProject\dashboard\complaints.csv'
DELIMITER ','
CSV HEADER;

-- PART 6: Import Admins
COPY admins(username, password_hash, role)
FROM 'D:\CivicPulseProject\dashboard\admins.csv'
DELIMITER ','
CSV HEADER;

-- PART 7: Import Summaries
COPY summaries(id, complaintid, summary, created_at)
FROM 'D:\CivicPulseProject\dashboard\summaries.csv'
DELIMITER ','
CSV HEADER;

-- PART 8: Import Audit Logs
COPY audit_logs(logid, action, actor, timestamp)
FROM 'D:\CivicPulseProject\dashboard\audit_logs.csv'
DELIMITER ','
CSV HEADER;

-- PART 9: Verify counts
SELECT 'departments' as table_name, COUNT(*) as row_count FROM departments
UNION ALL
SELECT 'categories', COUNT(*) FROM categories
UNION ALL
SELECT 'citizens', COUNT(*) FROM citizens
UNION ALL
SELECT 'complaints', COUNT(*) FROM complaints
UNION ALL
SELECT 'admins', COUNT(*) FROM admins
UNION ALL
SELECT 'summaries', COUNT(*) FROM summaries
UNION ALL
SELECT 'audit_logs', COUNT(*) FROM audit_logs;
