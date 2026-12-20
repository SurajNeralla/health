"""
Database connection and schema helper for MediCare Smart
(AI-Based Smart Healthcare Management System).
"""
import os
import sqlite3
import tempfile

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
IS_VERCEL = bool(os.environ.get("VERCEL") or os.environ.get("VERCEL_ENV"))
if IS_VERCEL or not os.access(BASE_DIR, os.W_OK):
    DB_DIR = tempfile.gettempdir()
else:
    DB_DIR = os.path.join(BASE_DIR, "database")
DB_PATH = os.path.join(DB_DIR, "healthcare.db")


def get_db_connection():
    """Return a SQLite connection with row_factory enabled and foreign keys on."""
    os.makedirs(DB_DIR, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def create_tables():
    """Create all 9 required tables if they do not already exist."""
    conn = get_db_connection()
    cur = conn.cursor()

    cur.executescript(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL CHECK(role IN ('Administrator', 'Doctor', 'Receptionist')),
            full_name TEXT NOT NULL,
            email TEXT NOT NULL,
            doctor_id TEXT NULL
        );

        CREATE TABLE IF NOT EXISTS patients (
            patient_id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            age INTEGER NOT NULL,
            gender TEXT NOT NULL,
            contact_number TEXT NOT NULL,
            blood_group TEXT NOT NULL,
            address TEXT NOT NULL,
            registration_date TEXT NOT NULL,
            reason_for_visit TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS doctors (
            doctor_id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            specialization TEXT NOT NULL,
            department TEXT NOT NULL,
            contact_info TEXT NOT NULL,
            available_days TEXT NOT NULL,
            available_time_slots TEXT NOT NULL,
            availability_status TEXT NOT NULL CHECK(availability_status IN ('Available', 'On Leave', 'Busy'))
        );

        CREATE TABLE IF NOT EXISTS appointments (
            appointment_id TEXT PRIMARY KEY,
            patient_id TEXT NOT NULL,
            doctor_id TEXT NOT NULL,
            appointment_date TEXT NOT NULL,
            appointment_time TEXT NOT NULL,
            reason TEXT NOT NULL,
            status TEXT NOT NULL CHECK(status IN ('Scheduled', 'Completed', 'Cancelled')),
            FOREIGN KEY (patient_id) REFERENCES patients(patient_id) ON DELETE CASCADE,
            FOREIGN KEY (doctor_id) REFERENCES doctors(doctor_id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS beds (
            bed_id TEXT PRIMARY KEY,
            ward_name TEXT NOT NULL,
            bed_type TEXT NOT NULL,
            availability_status TEXT NOT NULL CHECK(availability_status IN ('Available', 'Occupied')),
            assigned_patient_id TEXT NULL,
            FOREIGN KEY (assigned_patient_id) REFERENCES patients(patient_id) ON DELETE SET NULL
        );

        CREATE TABLE IF NOT EXISTS admissions (
            admission_id TEXT PRIMARY KEY,
            patient_id TEXT NOT NULL,
            bed_id TEXT NOT NULL,
            doctor_id TEXT NOT NULL,
            admission_date TEXT NOT NULL,
            discharge_date TEXT NULL,
            admission_status TEXT NOT NULL CHECK(admission_status IN ('Admitted', 'Discharged')),
            FOREIGN KEY (patient_id) REFERENCES patients(patient_id) ON DELETE CASCADE,
            FOREIGN KEY (bed_id) REFERENCES beds(bed_id),
            FOREIGN KEY (doctor_id) REFERENCES doctors(doctor_id)
        );

        CREATE TABLE IF NOT EXISTS medicines (
            medicine_id TEXT PRIMARY KEY,
            medicine_name TEXT NOT NULL,
            available_quantity INTEGER NOT NULL,
            expiry_date TEXT NOT NULL,
            supplier_name TEXT NOT NULL,
            minimum_stock_level INTEGER NOT NULL
        );

        CREATE TABLE IF NOT EXISTS appointment_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT UNIQUE NOT NULL,
            day_of_week INTEGER NOT NULL,
            available_doctors INTEGER NOT NULL,
            previous_day_appointments INTEGER NOT NULL,
            appointment_count INTEGER NOT NULL
        );

        CREATE TABLE IF NOT EXISTS predictions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            prediction_date TEXT NOT NULL,
            predicted_appointments REAL NOT NULL,
            actual_appointments INTEGER NULL,
            workload_level TEXT NOT NULL,
            mae REAL NULL,
            rmse REAL NULL,
            created_at TEXT NOT NULL
        );
        """
    )

    conn.commit()
    conn.close()
