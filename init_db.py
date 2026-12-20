"""
Database initialization script for MediCare Smart.
Creates SQLite tables, seeds synthetic demonstration records,
and generates 90 days of synthetic appointment history (CSV + SQLite).
"""
import csv
import os
import random
import tempfile
from datetime import datetime, timedelta
from werkzeug.security import generate_password_hash

from database import BASE_DIR, IS_VERCEL, create_tables, get_db_connection

if IS_VERCEL or not os.access(BASE_DIR, os.W_OK):
    DATA_DIR = tempfile.gettempdir()
else:
    DATA_DIR = os.path.join(BASE_DIR, "data")
CSV_PATH = os.path.join(DATA_DIR, "appointment_history.csv")


def seed_database():
    """Populate all tables with synthetic demonstration data."""
    create_tables()
    conn = get_db_connection()
    cur = conn.cursor()

    # Clear existing data in dependency order for clean re-initialization
    cur.executescript(
        """
        DELETE FROM predictions;
        DELETE FROM appointment_history;
        DELETE FROM admissions;
        DELETE FROM beds;
        DELETE FROM appointments;
        DELETE FROM medicines;
        DELETE FROM doctors;
        DELETE FROM patients;
        DELETE FROM users;
        """
    )

    today = datetime.now().date()
    today_str = today.strftime("%Y-%m-%d")

    # 1. Users (3 demonstration accounts)
    users = [
        ("admin", generate_password_hash("admin123"), "Administrator", "Dr. Kavita Rao", "admin@medicaresmart.local", None),
        ("reception", generate_password_hash("recep123"), "Receptionist", "Anita Sharma", "reception@medicaresmart.local", None),
        ("doctor", generate_password_hash("doc123"), "Doctor", "Dr. Aarav Mehta", "aarav.mehta@medicaresmart.local", "DOC-001"),
    ]
    cur.executemany(
        "INSERT INTO users (username, password_hash, role, full_name, email, doctor_id) VALUES (?, ?, ?, ?, ?, ?)",
        users,
    )

    # 2. Doctors (10 sample doctors across 5 departments)
    doctors = [
        ("DOC-001", "Dr. Aarav Mehta", "Cardiologist", "Cardiology", "+91-9810011001", "Mon, Tue, Wed, Thu, Fri", "09:00 AM - 02:00 PM", "Available"),
        ("DOC-002", "Dr. Priya Nair", "General Physician", "General Medicine", "+91-9810011002", "Mon, Tue, Wed, Thu, Fri, Sat", "09:00 AM - 04:00 PM", "Available"),
        ("DOC-003", "Dr. Rohan Kulkarni", "Orthopedic Surgeon", "Orthopedics", "+91-9810011003", "Mon, Wed, Fri", "10:00 AM - 03:00 PM", "Available"),
        ("DOC-004", "Dr. Sneha Iyer", "Dermatologist", "Dermatology", "+91-9810011004", "Tue, Thu, Sat", "11:00 AM - 04:00 PM", "Available"),
        ("DOC-005", "Dr. Vikram Joshi", "Pediatrician", "Pediatrics", "+91-9810011005", "Mon, Tue, Wed, Thu, Fri", "09:30 AM - 02:30 PM", "Available"),
        ("DOC-006", "Dr. Meera Deshmukh", "Cardiologist", "Cardiology", "+91-9810011006", "Tue, Thu, Sat", "10:00 AM - 03:00 PM", "Busy"),
        ("DOC-007", "Dr. Arjun Verma", "General Physician", "General Medicine", "+91-9810011007", "Mon, Wed, Fri, Sat", "02:00 PM - 07:00 PM", "Available"),
        ("DOC-008", "Dr. Nandini Gupta", "Pediatrician", "Pediatrics", "+91-9810011008", "Mon, Tue, Thu, Fri", "10:00 AM - 04:00 PM", "Available"),
        ("DOC-009", "Dr. Siddharth Patel", "Orthopedic Specialist", "Orthopedics", "+91-9810011009", "Tue, Wed, Thu", "09:00 AM - 01:00 PM", "On Leave"),
        ("DOC-010", "Dr. Ananya Sen", "Dermatologist", "Dermatology", "+91-9810011010", "Mon, Wed, Fri", "11:00 AM - 05:00 PM", "Available"),
    ]
    cur.executemany(
        """INSERT INTO doctors
        (doctor_id, name, specialization, department, contact_info, available_days, available_time_slots, availability_status)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        doctors,
    )

    # 3. Patients (20 sample synthetic patients)
    patient_names = [
        ("Ramesh Kumar", 45, "Male", "B+", "Fever and body ache"),
        ("Sunita Devi", 34, "Female", "O+", "Routine health checkup"),
        ("Amitabh Verma", 58, "Male", "A+", "Chest discomfort"),
        ("Pooja Singh", 27, "Female", "AB+", "Skin rash"),
        ("Karan Malhotra", 12, "Male", "O-", "Pediatric vaccination"),
        ("Lakshmi Narayan", 66, "Female", "A-", "Knee pain"),
        ("Deepak Chopra", 41, "Male", "B-", "Migraine"),
        ("Neha Kapoor", 29, "Female", "O+", "Allergy consultation"),
        ("Suresh Raina", 52, "Male", "A+", "Blood pressure follow-up"),
        ("Geeta Bisht", 38, "Female", "B+", "Thyroid review"),
        ("Manoj Tiwari", 49, "Male", "O+", "Back pain"),
        ("Ritu Sharma", 31, "Female", "AB-", "Dermatology follow-up"),
        ("Harish Rawat", 63, "Male", "A+", "Cardiac screening"),
        ("Kavya Menon", 8, "Female", "B+", "Seasonal cold"),
        ("Prakash Jha", 55, "Male", "O-", "Diabetes checkup"),
        ("Shalini Nair", 43, "Female", "A+", "Joint stiffness"),
        ("Vivek Oberoi", 36, "Male", "B+", "Sprained ankle"),
        ("Divya Bharti", 24, "Female", "O+", "General consultation"),
        ("Rajesh Khanna", 70, "Male", "AB+", "Post-op follow-up"),
        ("Anjali Desai", 33, "Female", "A-", "Asthma review"),
    ]
    patients = []
    for idx, (name, age, gender, bg, reason) in enumerate(patient_names, start=1):
        pid = f"PAT-{idx:03d}"
        reg_date = (today - timedelta(days=20 - idx)).strftime("%Y-%m-%d")
        phone = f"+91-98200{10000 + idx}"
        address = f"Sector {idx + 2}, Green Park, New Delhi"
        patients.append((pid, name, age, gender, phone, bg, address, reg_date, reason))

    cur.executemany(
        """INSERT INTO patients
        (patient_id, name, age, gender, contact_number, blood_group, address, registration_date, reason_for_visit)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        patients,
    )

    # 4. Appointments (30 sample appointments)
    time_slots = ["09:30 AM", "10:00 AM", "10:30 AM", "11:00 AM", "11:30 AM", "12:00 PM", "02:00 PM", "02:30 PM", "03:00 PM"]
    appointments = []
    for i in range(1, 31):
        aid = f"APT-{i:03d}"
        pid = f"PAT-{((i - 1) % 20) + 1:03d}"
        doc_num = ((i - 1) % 8) + 1
        did = f"DOC-{doc_num:03d}"

        if i <= 8:
            # Today's appointments
            appt_date = today_str
            status = "Scheduled" if i <= 6 else "Completed"
        elif i <= 18:
            # Past appointments
            appt_date = (today - timedelta(days=(i - 7))).strftime("%Y-%m-%d")
            status = "Completed" if i % 5 != 0 else "Cancelled"
        else:
            # Upcoming appointments
            appt_date = (today + timedelta(days=(i - 18))).strftime("%Y-%m-%d")
            status = "Scheduled"

        slot = time_slots[(i - 1) % len(time_slots)]
        reason = patient_names[(i - 1) % 20][4]
        appointments.append((aid, pid, did, appt_date, slot, reason, status))

    cur.executemany(
        """INSERT INTO appointments
        (appointment_id, patient_id, doctor_id, appointment_date, appointment_time, reason, status)
        VALUES (?, ?, ?, ?, ?, ?, ?)""",
        appointments,
    )

    # 5. Hospital Beds (20 sample beds across 4 wards)
    wards = [
        ("General Ward", "Standard", 8),
        ("Emergency Ward", "Emergency", 4),
        ("ICU", "Intensive Care", 4),
        ("Private Ward", "Private Suite", 4),
    ]
    beds = []
    bed_counter = 1
    occupied_beds = []
    for ward_name, bed_type, count in wards:
        for _ in range(count):
            bid = f"BED-{bed_counter:03d}"
            # Mark 6 beds as occupied initially
            if bed_counter in (1, 2, 9, 13, 14, 17):
                assigned_pid = f"PAT-{bed_counter:03d}"
                status = "Occupied"
                occupied_beds.append((bid, assigned_pid))
            else:
                assigned_pid = None
                status = "Available"
            beds.append((bid, ward_name, bed_type, status, assigned_pid))
            bed_counter += 1

    cur.executemany(
        "INSERT INTO beds (bed_id, ward_name, bed_type, availability_status, assigned_patient_id) VALUES (?, ?, ?, ?, ?)",
        beds,
    )

    # 6. Admissions (active for occupied beds + 3 discharged records)
    admissions = []
    for idx, (bid, pid) in enumerate(occupied_beds, start=1):
        adm_id = f"ADM-{idx:03d}"
        did = f"DOC-{((idx - 1) % 5) + 1:03d}"
        adm_date = (today - timedelta(days=idx)).strftime("%Y-%m-%d")
        admissions.append((adm_id, pid, bid, did, adm_date, None, "Admitted"))

    # Add 3 discharged records
    discharged_samples = [
        ("ADM-007", "PAT-018", "BED-003", "DOC-002", (today - timedelta(days=10)).strftime("%Y-%m-%d"), (today - timedelta(days=6)).strftime("%Y-%m-%d"), "Discharged"),
        ("ADM-008", "PAT-019", "BED-004", "DOC-001", (today - timedelta(days=8)).strftime("%Y-%m-%d"), (today - timedelta(days=3)).strftime("%Y-%m-%d"), "Discharged"),
        ("ADM-009", "PAT-020", "BED-018", "DOC-005", (today - timedelta(days=5)).strftime("%Y-%m-%d"), (today - timedelta(days=1)).strftime("%Y-%m-%d"), "Discharged"),
    ]
    admissions.extend(discharged_samples)

    cur.executemany(
        """INSERT INTO admissions
        (admission_id, patient_id, bed_id, doctor_id, admission_date, discharge_date, admission_status)
        VALUES (?, ?, ?, ?, ?, ?, ?)""",
        admissions,
    )

    # 7. Medicines (15 sample medicines, some low stock)
    medicines = [
        ("MED-001", "Paracetamol 500mg", 450, (today + timedelta(days=365)).strftime("%Y-%m-%d"), "MedLife Pharma", 100),
        ("MED-002", "Amoxicillin 250mg", 35, (today + timedelta(days=180)).strftime("%Y-%m-%d"), "Apex Generics", 50),
        ("MED-003", "Metformin 500mg", 220, (today + timedelta(days=240)).strftime("%Y-%m-%d"), "SunCare Labs", 80),
        ("MED-004", "Atorvastatin 10mg", 18, (today + timedelta(days=150)).strftime("%Y-%m-%d"), "CardioPlus Ltd", 40),
        ("MED-005", "Azithromycin 500mg", 140, (today + timedelta(days=200)).strftime("%Y-%m-%d"), "MedLife Pharma", 50),
        ("MED-006", "Omeprazole 20mg", 300, (today + timedelta(days=300)).strftime("%Y-%m-%d"), "Apex Generics", 75),
        ("MED-007", "Insulin Glargine", 12, (today + timedelta(days=45)).strftime("%Y-%m-%d"), "BioHealth Corp", 25),
        ("MED-008", "Salbutamol Inhaler", 28, (today + timedelta(days=120)).strftime("%Y-%m-%d"), "RespiraCare", 30),
        ("MED-009", "Ibuprofen 400mg", 380, (today + timedelta(days=290)).strftime("%Y-%m-%d"), "MedLife Pharma", 100),
        ("MED-010", "Cetirizine 10mg", 190, (today + timedelta(days=310)).strftime("%Y-%m-%d"), "SunCare Labs", 60),
        ("MED-011", "Ciprofloxacin 500mg", 22, (today + timedelta(days=90)).strftime("%Y-%m-%d"), "Apex Generics", 40),
        ("MED-012", "Losartan 50mg", 160, (today + timedelta(days=210)).strftime("%Y-%m-%d"), "CardioPlus Ltd", 50),
        ("MED-013", "Pantoprazole 40mg", 275, (today + timedelta(days=260)).strftime("%Y-%m-%d"), "SunCare Labs", 80),
        ("MED-014", "Epinephrine Injection", 8, (today + timedelta(days=25)).strftime("%Y-%m-%d"), "BioHealth Corp", 20),
        ("MED-015", "Vitamin D3 60000 IU", 125, (today + timedelta(days=400)).strftime("%Y-%m-%d"), "MedLife Pharma", 40),
    ]
    cur.executemany(
        """INSERT INTO medicines
        (medicine_id, medicine_name, available_quantity, expiry_date, supplier_name, minimum_stock_level)
        VALUES (?, ?, ?, ?, ?, ?)""",
        medicines,
    )

    # 8. 90 Days of Synthetic Historical Appointment Data
    random.seed(42)
    os.makedirs(DATA_DIR, exist_ok=True)
    history_rows = []
    prev_count = 22
    for d in range(90, 0, -1):
        hist_date = today - timedelta(days=d)
        dow = hist_date.weekday()  # 0=Mon .. 6=Sun
        # Weekends have fewer doctors and fewer appointments
        avail_docs = random.randint(4, 6) if dow >= 5 else random.randint(7, 10)
        base = 14 if dow >= 5 else 24
        count = max(8, int(base + 0.35 * prev_count + 1.2 * (avail_docs - 6) + random.randint(-4, 4)))
        history_rows.append(
            (hist_date.strftime("%Y-%m-%d"), dow, avail_docs, prev_count, count)
        )
        prev_count = count

    cur.executemany(
        """INSERT INTO appointment_history
        (date, day_of_week, available_doctors, previous_day_appointments, appointment_count)
        VALUES (?, ?, ?, ?, ?)""",
        history_rows,
    )

    with open(CSV_PATH, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["date", "day_of_week", "available_doctors", "previous_day_appointments", "appointment_count"])
        writer.writerows(history_rows)

    conn.commit()
    conn.close()
    print("Database initialized successfully with synthetic demonstration data.")


if __name__ == "__main__":
    seed_database()
