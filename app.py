"""
MediCare Smart - AI-Based Smart Healthcare Management System
Main Flask Application (Mid-Semester Academic Prototype).
"""
import os
from datetime import datetime, timedelta
from functools import wraps
from flask import (
    Flask,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash

from database import DB_PATH, get_db_connection
from model import train_and_predict

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "medicare-smart-academic-prototype-secret-key")

_db_initialized = False


@app.before_request
def ensure_db_ready():
    """Ensure SQLite tables and seed data exist (important for serverless/ephemeral hosts)."""
    global _db_initialized
    if _db_initialized and os.path.exists(DB_PATH):
        return
    needs_seed = not os.path.exists(DB_PATH)
    if not needs_seed:
        conn = get_db_connection()
        try:
            has_users = conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name='users'"
            ).fetchone()
            needs_seed = has_users is None
        finally:
            conn.close()
    if needs_seed:
        from init_db import seed_database
        seed_database()
    _db_initialized = True


# ---------------------------------------------------------------------------
# Authentication & Role-Based Access Control Helpers
# ---------------------------------------------------------------------------

def login_required(f):
    """Redirect unauthenticated users to the login page."""
    @wraps(f)
    def decorated(*args, **kwargs):
        if "user_id" not in session:
            flash("Please sign in to access this page.", "error")
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated


def role_required(*allowed_roles):
    """Restrict route access to specific user roles."""
    def decorator(f):
        @wraps(f)
        def decorated(*args, **kwargs):
            if "user_id" not in session:
                flash("Please sign in to access this page.", "error")
                return redirect(url_for("login"))
            if session.get("role") not in allowed_roles:
                flash("Access denied: You do not have permission for this module.", "error")
                return redirect(url_for("dashboard"))
            return f(*args, **kwargs)
        return decorated
    return decorator


def generate_next_id(conn, table, id_col, prefix):
    """Generate sequential IDs such as PAT-021, APT-031, ADM-010."""
    rows = conn.execute(f"SELECT {id_col} FROM {table}").fetchall()
    max_num = 0
    for r in rows:
        val = r[id_col]
        if val and val.startswith(prefix + "-"):
            try:
                num = int(val.split("-")[1])
                if num > max_num:
                    max_num = num
            except ValueError:
                pass
    return f"{prefix}-{max_num + 1:03d}"


@app.context_processor
def inject_globals():
    """Inject current date and user session info into all templates."""
    return {
        "current_date_display": datetime.now().strftime("%A, %d %b %Y"),
        "today_iso": datetime.now().strftime("%Y-%m-%d"),
    }


# ---------------------------------------------------------------------------
# Authentication Routes
# ---------------------------------------------------------------------------

@app.route("/")
def index():
    if "user_id" in session:
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        identifier = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        if not identifier or not password:
            flash("Please enter username/email and password.", "error")
            return render_template("login.html")

        conn = get_db_connection()
        user = conn.execute(
            "SELECT * FROM users WHERE username = ? OR email = ?",
            (identifier, identifier),
        ).fetchone()
        conn.close()

        if user and check_password_hash(user["password_hash"], password):
            session["user_id"] = user["id"]
            session["username"] = user["username"]
            session["role"] = user["role"]
            session["full_name"] = user["full_name"]
            session["doctor_id"] = user["doctor_id"]
            flash(f"Welcome back, {user['full_name']}!", "success")
            return redirect(url_for("dashboard"))

        flash("Invalid username/email or password.", "error")

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out successfully.", "success")
    return redirect(url_for("login"))


# ---------------------------------------------------------------------------
# Dashboard Route
# ---------------------------------------------------------------------------

@app.route("/dashboard")
@login_required
def dashboard():
    conn = get_db_connection()
    today_str = datetime.now().strftime("%Y-%m-%d")
    role = session.get("role")
    doctor_id = session.get("doctor_id")

    total_patients = conn.execute("SELECT COUNT(*) FROM patients").fetchone()[0]
    todays_appointments_count = conn.execute(
        "SELECT COUNT(*) FROM appointments WHERE appointment_date = ?", (today_str,)
    ).fetchone()[0]
    available_doctors_count = conn.execute(
        "SELECT COUNT(*) FROM doctors WHERE availability_status = 'Available'"
    ).fetchone()[0]
    occupied_beds = conn.execute(
        "SELECT COUNT(*) FROM beds WHERE availability_status = 'Occupied'"
    ).fetchone()[0]
    available_beds = conn.execute(
        "SELECT COUNT(*) FROM beds WHERE availability_status = 'Available'"
    ).fetchone()[0]
    admitted_patients = conn.execute(
        "SELECT COUNT(*) FROM admissions WHERE admission_status = 'Admitted'"
    ).fetchone()[0]
    discharged_patients = conn.execute(
        "SELECT COUNT(*) FROM admissions WHERE admission_status = 'Discharged'"
    ).fetchone()[0]
    low_stock_medicines_count = conn.execute(
        "SELECT COUNT(*) FROM medicines WHERE available_quantity < minimum_stock_level"
    ).fetchone()[0]

    # Today's appointment schedule
    if role == "Doctor" and doctor_id:
        todays_schedule = conn.execute(
            """SELECT a.*, p.name AS patient_name, d.name AS doctor_name, d.department
               FROM appointments a
               JOIN patients p ON a.patient_id = p.patient_id
               JOIN doctors d ON a.doctor_id = d.doctor_id
               WHERE a.appointment_date = ? AND a.doctor_id = ?
               ORDER BY a.appointment_time ASC""",
            (today_str, doctor_id),
        ).fetchall()
    else:
        todays_schedule = conn.execute(
            """SELECT a.*, p.name AS patient_name, d.name AS doctor_name, d.department
               FROM appointments a
               JOIN patients p ON a.patient_id = p.patient_id
               JOIN doctors d ON a.doctor_id = d.doctor_id
               WHERE a.appointment_date = ?
               ORDER BY a.appointment_time ASC LIMIT 8""",
            (today_str,),
        ).fetchall()

    # Doctor availability panel
    doctors_list = conn.execute(
        "SELECT * FROM doctors ORDER BY availability_status ASC, name ASC LIMIT 6"
    ).fetchall()

    # Recent patient registrations
    recent_patients = conn.execute(
        "SELECT * FROM patients ORDER BY registration_date DESC, patient_id DESC LIMIT 5"
    ).fetchall()

    # Low-stock medicine alerts
    low_stock_list = conn.execute(
        "SELECT * FROM medicines WHERE available_quantity < minimum_stock_level ORDER BY available_quantity ASC"
    ).fetchall()

    # Weekly appointment trend (last 7 days from appointment_history)
    weekly_rows = conn.execute(
        "SELECT date, appointment_count FROM appointment_history ORDER BY date DESC LIMIT 7"
    ).fetchall()
    weekly_rows = list(reversed(weekly_rows))
    weekly_labels = [r["date"][5:] for r in weekly_rows]
    weekly_counts = [r["appointment_count"] for r in weekly_rows]

    conn.close()

    stats = {
        "total_patients": total_patients,
        "todays_appointments": todays_appointments_count,
        "available_doctors": available_doctors_count,
        "occupied_beds": occupied_beds,
        "available_beds": available_beds,
        "admitted_patients": admitted_patients,
        "discharged_patients": discharged_patients,
        "low_stock_medicines": low_stock_medicines_count,
    }

    return render_template(
        "dashboard.html",
        stats=stats,
        todays_schedule=todays_schedule,
        doctors_list=doctors_list,
        recent_patients=recent_patients,
        low_stock_list=low_stock_list,
        weekly_labels=weekly_labels,
        weekly_counts=weekly_counts,
    )


# ---------------------------------------------------------------------------
# Patient Management Module
# ---------------------------------------------------------------------------

@app.route("/patients", methods=["GET", "POST"])
@login_required
def patients():
    conn = get_db_connection()
    role = session.get("role")

    if request.method == "POST":
        if role not in ("Receptionist", "Administrator"):
            conn.close()
            flash("Only Receptionists or Administrators can register or edit patients.", "error")
            return redirect(url_for("patients"))

        action = request.form.get("action", "add")
        name = request.form.get("name", "").strip()
        age = request.form.get("age", "").strip()
        gender = request.form.get("gender", "").strip()
        contact = request.form.get("contact_number", "").strip()
        blood_group = request.form.get("blood_group", "").strip()
        address = request.form.get("address", "").strip()
        reason = request.form.get("reason_for_visit", "").strip()

        if not all([name, age, gender, contact, blood_group, address, reason]):
            conn.close()
            flash("All patient fields are mandatory.", "error")
            return redirect(url_for("patients"))

        if action == "add":
            pid = generate_next_id(conn, "patients", "patient_id", "PAT")
            reg_date = datetime.now().strftime("%Y-%m-%d")
            conn.execute(
                """INSERT INTO patients
                (patient_id, name, age, gender, contact_number, blood_group, address, registration_date, reason_for_visit)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (pid, name, int(age), gender, contact, blood_group, address, reg_date, reason),
            )
            conn.commit()
            flash(f"Patient {name} ({pid}) registered successfully.", "success")
        elif action == "edit":
            pid = request.form.get("patient_id", "").strip()
            conn.execute(
                """UPDATE patients SET name=?, age=?, gender=?, contact_number=?,
                   blood_group=?, address=?, reason_for_visit=? WHERE patient_id=?""",
                (name, int(age), gender, contact, blood_group, address, reason, pid),
            )
            conn.commit()
            flash(f"Patient {pid} updated successfully.", "success")

        conn.close()
        return redirect(url_for("patients"))

    search = request.args.get("search", "").strip()
    gender_filter = request.args.get("gender", "").strip()

    if role == "Doctor" and session.get("doctor_id"):
        query = """SELECT DISTINCT p.* FROM patients p
                   JOIN appointments a ON p.patient_id = a.patient_id
                   WHERE a.doctor_id = ?"""
        params = [session.get("doctor_id")]
    else:
        query = "SELECT * FROM patients WHERE 1=1"
        params = []

    if search:
        query += " AND (p.name LIKE ? OR p.patient_id LIKE ?)" if role == "Doctor" else " AND (name LIKE ? OR patient_id LIKE ?)"
        params.extend([f"%{search}%", f"%{search}%"])
    if gender_filter:
        query += " AND gender = ?"
        params.append(gender_filter)

    query += " ORDER BY registration_date DESC, patient_id DESC"
    patient_rows = conn.execute(query, params).fetchall()
    conn.close()

    return render_template(
        "patients.html",
        patients=patient_rows,
        search=search,
        gender_filter=gender_filter,
    )


@app.route("/patients/delete/<patient_id>", methods=["POST"])
@role_required("Receptionist", "Administrator")
def delete_patient(patient_id):
    conn = get_db_connection()
    conn.execute("DELETE FROM patients WHERE patient_id = ?", (patient_id,))
    conn.commit()
    conn.close()
    flash(f"Demonstration patient record {patient_id} deleted.", "success")
    return redirect(url_for("patients"))


# ---------------------------------------------------------------------------
# Doctor Management Module
# ---------------------------------------------------------------------------

@app.route("/doctors", methods=["GET", "POST"])
@role_required("Administrator", "Receptionist")
def doctors():
    conn = get_db_connection()

    if request.method == "POST":
        if session.get("role") != "Administrator":
            conn.close()
            flash("Only Administrators can add or edit doctor profiles.", "error")
            return redirect(url_for("doctors"))

        action = request.form.get("action", "add")
        name = request.form.get("name", "").strip()
        specialization = request.form.get("specialization", "").strip()
        department = request.form.get("department", "").strip()
        contact_info = request.form.get("contact_info", "").strip()
        available_days = request.form.get("available_days", "").strip()
        available_time_slots = request.form.get("available_time_slots", "").strip()
        availability_status = request.form.get("availability_status", "Available").strip()

        if not all([name, specialization, department, contact_info, available_days, available_time_slots]):
            conn.close()
            flash("All doctor fields are required.", "error")
            return redirect(url_for("doctors"))

        if action == "add":
            did = generate_next_id(conn, "doctors", "doctor_id", "DOC")
            conn.execute(
                """INSERT INTO doctors
                (doctor_id, name, specialization, department, contact_info, available_days, available_time_slots, availability_status)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (did, name, specialization, department, contact_info, available_days, available_time_slots, availability_status),
            )
            conn.commit()
            flash(f"Doctor {name} ({did}) added successfully.", "success")
        elif action == "edit":
            did = request.form.get("doctor_id", "").strip()
            conn.execute(
                """UPDATE doctors SET name=?, specialization=?, department=?, contact_info=?,
                   available_days=?, available_time_slots=?, availability_status=? WHERE doctor_id=?""",
                (name, specialization, department, contact_info, available_days, available_time_slots, availability_status, did),
            )
            conn.commit()
            flash(f"Doctor {did} updated successfully.", "success")

        conn.close()
        return redirect(url_for("doctors"))

    search = request.args.get("search", "").strip()
    dept_filter = request.args.get("department", "").strip()

    query = """
        SELECT d.*,
               (SELECT COUNT(*) FROM appointments a WHERE a.doctor_id = d.doctor_id AND a.status = 'Scheduled') AS assigned_count
        FROM doctors d
        WHERE 1=1
    """
    params = []
    if search:
        query += " AND (d.name LIKE ? OR d.specialization LIKE ? OR d.doctor_id LIKE ?)"
        params.extend([f"%{search}%", f"%{search}%", f"%{search}%"])
    if dept_filter:
        query += " AND d.department = ?"
        params.append(dept_filter)

    query += " ORDER BY d.doctor_id ASC"
    doctor_rows = conn.execute(query, params).fetchall()
    conn.close()

    return render_template(
        "doctors.html",
        doctors=doctor_rows,
        search=search,
        dept_filter=dept_filter,
    )


# ---------------------------------------------------------------------------
# Appointment Management Module
# ---------------------------------------------------------------------------

@app.route("/appointments", methods=["GET", "POST"])
@login_required
def appointments():
    conn = get_db_connection()
    role = session.get("role")

    if request.method == "POST":
        if role not in ("Receptionist", "Administrator"):
            conn.close()
            flash("Only Receptionists or Administrators can book appointments.", "error")
            return redirect(url_for("appointments"))

        patient_id = request.form.get("patient_id", "").strip()
        doctor_id = request.form.get("doctor_id", "").strip()
        appt_date = request.form.get("appointment_date", "").strip()
        appt_time = request.form.get("appointment_time", "").strip()
        reason = request.form.get("reason", "").strip()

        if not all([patient_id, doctor_id, appt_date, appt_time, reason]):
            conn.close()
            flash("All appointment fields are required.", "error")
            return redirect(url_for("appointments"))

        # Prevent duplicate appointments for the same doctor and time slot
        duplicate = conn.execute(
            """SELECT appointment_id FROM appointments
               WHERE doctor_id = ? AND appointment_date = ? AND appointment_time = ? AND status != 'Cancelled'""",
            (doctor_id, appt_date, appt_time),
        ).fetchone()

        if duplicate:
            conn.close()
            flash(
                f"Duplicate booking prevented: Doctor {doctor_id} already has an appointment at {appt_time} on {appt_date}.",
                "error",
            )
            return redirect(url_for("appointments"))

        aid = generate_next_id(conn, "appointments", "appointment_id", "APT")
        conn.execute(
            """INSERT INTO appointments
            (appointment_id, patient_id, doctor_id, appointment_date, appointment_time, reason, status)
            VALUES (?, ?, ?, ?, ?, ?, 'Scheduled')""",
            (aid, patient_id, doctor_id, appt_date, appt_time, reason),
        )
        conn.commit()
        conn.close()
        flash(f"Appointment {aid} scheduled successfully.", "success")
        return redirect(url_for("appointments"))

    date_filter = request.args.get("date", "").strip()
    doctor_filter = request.args.get("doctor_id", "").strip()
    status_filter = request.args.get("status", "").strip()

    query = """
        SELECT a.*, p.name AS patient_name, d.name AS doctor_name, d.department
        FROM appointments a
        JOIN patients p ON a.patient_id = p.patient_id
        JOIN doctors d ON a.doctor_id = d.doctor_id
        WHERE 1=1
    """
    params = []

    if role == "Doctor" and session.get("doctor_id"):
        query += " AND a.doctor_id = ?"
        params.append(session.get("doctor_id"))
    elif doctor_filter:
        query += " AND a.doctor_id = ?"
        params.append(doctor_filter)

    if date_filter:
        query += " AND a.appointment_date = ?"
        params.append(date_filter)
    if status_filter:
        query += " AND a.status = ?"
        params.append(status_filter)

    query += " ORDER BY a.appointment_date DESC, a.appointment_time ASC"
    appt_rows = conn.execute(query, params).fetchall()

    patients_list = conn.execute("SELECT patient_id, name FROM patients ORDER BY name ASC").fetchall()
    doctors_list = conn.execute(
        "SELECT doctor_id, name, department, availability_status FROM doctors ORDER BY name ASC"
    ).fetchall()
    conn.close()

    return render_template(
        "appointments.html",
        appointments=appt_rows,
        patients_list=patients_list,
        doctors_list=doctors_list,
        date_filter=date_filter,
        doctor_filter=doctor_filter,
        status_filter=status_filter,
    )


@app.route("/appointments/status/<appointment_id>", methods=["POST"])
@login_required
def update_appointment_status(appointment_id):
    new_status = request.form.get("status", "").strip()
    if new_status not in ("Scheduled", "Completed", "Cancelled"):
        flash("Invalid appointment status.", "error")
        return redirect(url_for("appointments"))

    conn = get_db_connection()
    conn.execute(
        "UPDATE appointments SET status = ? WHERE appointment_id = ?",
        (new_status, appointment_id),
    )
    conn.commit()
    conn.close()
    flash(f"Appointment {appointment_id} marked as {new_status}.", "success")
    return redirect(url_for("appointments"))


# ---------------------------------------------------------------------------
# Hospital Bed Management Module
# ---------------------------------------------------------------------------

@app.route("/beds", methods=["GET", "POST"])
@role_required("Administrator", "Receptionist")
def beds():
    conn = get_db_connection()

    if request.method == "POST":
        action = request.form.get("action")
        bed_id = request.form.get("bed_id", "").strip()

        bed = conn.execute("SELECT * FROM beds WHERE bed_id = ?", (bed_id,)).fetchone()
        if not bed:
            conn.close()
            flash("Bed not found.", "error")
            return redirect(url_for("beds"))

        if action == "allocate":
            patient_id = request.form.get("patient_id", "").strip()
            if bed["availability_status"] == "Occupied":
                conn.close()
                flash(f"Bed {bed_id} is already occupied. Cannot assign multiple patients.", "error")
                return redirect(url_for("beds"))
            if not patient_id:
                conn.close()
                flash("Please select a patient to allocate the bed.", "error")
                return redirect(url_for("beds"))

            conn.execute(
                "UPDATE beds SET availability_status = 'Occupied', assigned_patient_id = ? WHERE bed_id = ?",
                (patient_id, bed_id),
            )
            conn.commit()
            flash(f"Bed {bed_id} allocated to patient {patient_id}.", "success")

        elif action == "release":
            conn.execute(
                "UPDATE beds SET availability_status = 'Available', assigned_patient_id = NULL WHERE bed_id = ?",
                (bed_id,),
            )
            conn.commit()
            flash(f"Bed {bed_id} released and is now Available.", "success")

        conn.close()
        return redirect(url_for("beds"))

    bed_rows = conn.execute(
        """SELECT b.*, p.name AS patient_name
           FROM beds b
           LEFT JOIN patients p ON b.assigned_patient_id = p.patient_id
           ORDER BY b.ward_name ASC, b.bed_id ASC"""
    ).fetchall()

    # Group beds by ward and compute occupancy %
    wards = {}
    for b in bed_rows:
        w = b["ward_name"]
        if w not in wards:
            wards[w] = {"beds": [], "total": 0, "occupied": 0}
        wards[w]["beds"].append(b)
        wards[w]["total"] += 1
        if b["availability_status"] == "Occupied":
            wards[w]["occupied"] += 1

    for w in wards.values():
        w["occupancy_pct"] = round((w["occupied"] / w["total"]) * 100) if w["total"] else 0

    patients_list = conn.execute("SELECT patient_id, name FROM patients ORDER BY name ASC").fetchall()
    conn.close()

    return render_template("beds.html", wards=wards, patients_list=patients_list)


# ---------------------------------------------------------------------------
# Patient Admission and Discharge Module (Partially Developed)
# ---------------------------------------------------------------------------

@app.route("/admissions", methods=["GET", "POST"])
@role_required("Administrator", "Receptionist")
def admissions():
    conn = get_db_connection()

    if request.method == "POST":
        action = request.form.get("action")
        if action == "admit":
            patient_id = request.form.get("patient_id", "").strip()
            bed_id = request.form.get("bed_id", "").strip()
            doctor_id = request.form.get("doctor_id", "").strip()

            if not all([patient_id, bed_id, doctor_id]):
                conn.close()
                flash("Patient, Bed, and Doctor are required for admission.", "error")
                return redirect(url_for("admissions"))

            bed = conn.execute("SELECT availability_status FROM beds WHERE bed_id = ?", (bed_id,)).fetchone()
            if not bed or bed["availability_status"] == "Occupied":
                conn.close()
                flash(f"Bed {bed_id} is not available.", "error")
                return redirect(url_for("admissions"))

            adm_id = generate_next_id(conn, "admissions", "admission_id", "ADM")
            adm_date = datetime.now().strftime("%Y-%m-%d")
            conn.execute(
                """INSERT INTO admissions
                (admission_id, patient_id, bed_id, doctor_id, admission_date, discharge_date, admission_status)
                VALUES (?, ?, ?, ?, ?, NULL, 'Admitted')""",
                (adm_id, patient_id, bed_id, doctor_id, adm_date),
            )
            conn.execute(
                "UPDATE beds SET availability_status = 'Occupied', assigned_patient_id = ? WHERE bed_id = ?",
                (patient_id, bed_id),
            )
            conn.commit()
            flash(f"Patient {patient_id} admitted ({adm_id}) to {bed_id}.", "success")

        elif action == "discharge":
            adm_id = request.form.get("admission_id", "").strip()
            adm = conn.execute("SELECT * FROM admissions WHERE admission_id = ?", (adm_id,)).fetchone()
            if adm and adm["admission_status"] == "Admitted":
                dis_date = datetime.now().strftime("%Y-%m-%d")
                conn.execute(
                    "UPDATE admissions SET admission_status = 'Discharged', discharge_date = ? WHERE admission_id = ?",
                    (dis_date, adm_id),
                )
                conn.execute(
                    "UPDATE beds SET availability_status = 'Available', assigned_patient_id = NULL WHERE bed_id = ?",
                    (adm["bed_id"],),
                )
                conn.commit()
                flash(f"Admission {adm_id} discharged and bed {adm['bed_id']} released.", "success")

        conn.close()
        return redirect(url_for("admissions"))

    admission_rows = conn.execute(
        """SELECT a.*, p.name AS patient_name, d.name AS doctor_name, b.ward_name
           FROM admissions a
           JOIN patients p ON a.patient_id = p.patient_id
           JOIN doctors d ON a.doctor_id = d.doctor_id
           JOIN beds b ON a.bed_id = b.bed_id
           ORDER BY a.admission_status ASC, a.admission_date DESC"""
    ).fetchall()

    active_count = sum(1 for r in admission_rows if r["admission_status"] == "Admitted")
    discharged_count = sum(1 for r in admission_rows if r["admission_status"] == "Discharged")

    patients_list = conn.execute("SELECT patient_id, name FROM patients ORDER BY name ASC").fetchall()
    available_beds = conn.execute(
        "SELECT bed_id, ward_name, bed_type FROM beds WHERE availability_status = 'Available' ORDER BY bed_id ASC"
    ).fetchall()
    doctors_list = conn.execute("SELECT doctor_id, name FROM doctors ORDER BY name ASC").fetchall()
    conn.close()

    return render_template(
        "admissions.html",
        admissions=admission_rows,
        active_count=active_count,
        discharged_count=discharged_count,
        patients_list=patients_list,
        available_beds=available_beds,
        doctors_list=doctors_list,
    )


# ---------------------------------------------------------------------------
# Medicine Inventory Management (Partially Developed)
# ---------------------------------------------------------------------------

@app.route("/medicines")
@role_required("Administrator")
def medicines():
    conn = get_db_connection()
    search = request.args.get("search", "").strip()
    today = datetime.now().date()
    expiring_cutoff = (today + timedelta(days=60)).strftime("%Y-%m-%d")

    query = "SELECT * FROM medicines WHERE 1=1"
    params = []
    if search:
        query += " AND (medicine_name LIKE ? OR medicine_id LIKE ? OR supplier_name LIKE ?)"
        params.extend([f"%{search}%", f"%{search}%", f"%{search}%"])
    query += " ORDER BY available_quantity ASC"

    med_rows = conn.execute(query, params).fetchall()
    all_meds = conn.execute("SELECT * FROM medicines").fetchall()
    conn.close()

    total_medicines = len(all_meds)
    total_stock_units = sum(m["available_quantity"] for m in all_meds)
    low_stock_count = sum(1 for m in all_meds if m["available_quantity"] < m["minimum_stock_level"])
    expiring_soon_count = sum(1 for m in all_meds if m["expiry_date"] <= expiring_cutoff)

    return render_template(
        "medicines.html",
        medicines=med_rows,
        search=search,
        total_medicines=total_medicines,
        total_stock_units=total_stock_units,
        low_stock_count=low_stock_count,
        expiring_soon_count=expiring_soon_count,
        expiring_cutoff=expiring_cutoff,
    )


# ---------------------------------------------------------------------------
# AI-Assisted Appointment Workload Prediction (Experimental - Testing Phase)
# ---------------------------------------------------------------------------

@app.route("/prediction", methods=["GET", "POST"])
@role_required("Administrator")
def prediction():
    avail_docs_input = None
    if request.method == "POST":
        raw_docs = request.form.get("available_doctors", "").strip()
        if raw_docs.isdigit() and int(raw_docs) > 0:
            avail_docs_input = int(raw_docs)

    result = train_and_predict(avail_docs_input)
    return render_template("prediction.html", result=result)


# ---------------------------------------------------------------------------
# Project Development and Testing Status Page
# ---------------------------------------------------------------------------

@app.route("/testing")
@login_required
def testing():
    modules = [
        {"name": "Requirement analysis", "status": "Completed", "notes": "Mid-semester scope & SRS finalized"},
        {"name": "System architecture", "status": "Completed", "notes": "Flask + SQLite + scikit-learn MVC"},
        {"name": "Database design", "status": "Completed", "notes": "9 normalized tables with foreign keys"},
        {"name": "Login and authentication", "status": "Completed", "notes": "Session auth, hashing & role check"},
        {"name": "Hospital dashboard", "status": "Completed", "notes": "Live SQLite stats & Chart.js"},
        {"name": "Patient registration", "status": "Completed", "notes": "CRUD + search + filter"},
        {"name": "Doctor management", "status": "Completed", "notes": "Profile cards + department filter"},
        {"name": "Appointment booking", "status": "Completed", "notes": "Duplicate slot prevention"},
        {"name": "Bed management", "status": "Completed", "notes": "Ward layout + allocate/release"},
        {"name": "Admission and discharge", "status": "In Progress", "notes": "Basic flow done; advanced discharge pending"},
        {"name": "Medicine inventory", "status": "In Progress", "notes": "Stock monitoring done; purchasing pending"},
        {"name": "AI workload prediction", "status": "Under Testing", "notes": "Linear Regression + MAE/RMSE"},
        {"name": "Role-based security testing", "status": "Under Testing", "notes": "Server-side decorators verified"},
        {"name": "Integration testing", "status": "Under Testing", "notes": "End-to-end workflows"},
        {"name": "User acceptance testing", "status": "Pending", "notes": "Scheduled for final review"},
        {"name": "Final deployment", "status": "Pending", "notes": "Post-dissertation evaluation"},
    ]

    completed_count = sum(1 for m in modules if m["status"] == "Completed")
    in_progress_count = sum(1 for m in modules if m["status"] in ("In Progress", "Under Testing"))
    progress_pct = round(((completed_count + 0.5 * in_progress_count) / len(modules)) * 100)

    test_cases = [
        {"id": "TC-01", "name": "Valid login (Admin, Doctor, Receptionist)", "status": "Passed"},
        {"id": "TC-02", "name": "Invalid login & role mismatch rejection", "status": "Passed"},
        {"id": "TC-03", "name": "Unauthorized role access restriction", "status": "Passed"},
        {"id": "TC-04", "name": "Patient registration & SQLite persistence", "status": "Passed"},
        {"id": "TC-05", "name": "Missing mandatory fields validation", "status": "Passed"},
        {"id": "TC-06", "name": "Duplicate appointment booking prevention", "status": "Passed"},
        {"id": "TC-07", "name": "Bed allocation & release", "status": "Passed"},
        {"id": "TC-08", "name": "Duplicate bed allocation prevention", "status": "Passed"},
        {"id": "TC-09", "name": "Database connectivity & seed data", "status": "Passed"},
        {"id": "TC-10", "name": "Medicine low-stock indicator validation", "status": "Passed"},
        {"id": "TC-11", "name": "ML Linear Regression prediction & MAE/RMSE", "status": "Under Testing"},
        {"id": "TC-12", "name": "Dashboard data consistency with SQLite", "status": "Passed"},
    ]

    return render_template(
        "testing.html",
        modules=modules,
        progress_pct=progress_pct,
        test_cases=test_cases,
    )


if __name__ == "__main__":
    app.run(debug=True, host="127.0.0.1", port=5002)
