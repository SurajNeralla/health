# MediCare Smart — AI-Based Smart Healthcare Management System

> **Academic MTech Dissertation Prototype (Mid-Semester Review)**  
> This system is an academic prototype currently undergoing development, integration testing and performance evaluation. It is not intended for real-world clinical use.

## 1. Project Introduction & Problem Statement
Hospitals often rely on fragmented manual registers or disconnected tools for patient records, doctor schedules, bed allocation, and medicine stock tracking. **MediCare Smart** is a centralized, beginner-friendly web portal that streamlines day-to-day hospital operations for Administrators, Receptionists, and Doctors, supported by an experimental AI-assisted appointment workload predictor.

## 2. Objectives
- Centralize patient registration, doctor directory, appointment scheduling, bed management, admissions/discharges, and medicine inventory in a single portal.
- Enforce role-based access control (Administrator, Receptionist, Doctor) using Flask sessions and password hashing.
- Provide an experimental Linear Regression model to forecast next-day appointment workload for administrative planning.

## 3. Technology Stack
- **Frontend:** HTML5, CSS3, Vanilla JavaScript, Chart.js
- **Backend:** Python 3, Flask
- **Database:** SQLite (`database/healthcare.db`)
- **Machine Learning:** scikit-learn (Linear Regression), Pandas, NumPy
- **Authentication:** Flask sessions & `werkzeug.security` password hashing

## 4. Database Design
The SQLite database (`database/healthcare.db`) contains 9 normalized tables:
1. `users`
2. `patients` (20 synthetic records)
3. `doctors` (10 synthetic records across 5 departments)
4. `appointments` (30 synthetic records)
5. `beds` (20 synthetic beds across 4 wards)
6. `admissions`
7. `medicines` (15 synthetic medicines)
8. `appointment_history` (90 days of synthetic historical data)
9. `predictions`

## 5. Machine Learning Methodology
- **Algorithm:** `LinearRegression` (`scikit-learn`)
- **Features:** `day_of_week`, `available_doctors`, `previous_day_appointments`
- **Evaluation:** Chronological 80/20 train-test split reporting **MAE** and **RMSE**
- **Status:** *Experimental – Testing Phase* (for administrative planning only; no clinical diagnosis)

## 6. Installation & Execution
```bash
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python init_db.py
python app.py
```
Open `http://127.0.0.1:5000` in your browser.

## 7. Demonstration Login Credentials
| Role | Username | Password |
|---|---|---|
| Administrator | `admin` | `admin123` |
| Receptionist | `reception` | `recep123` |
| Doctor | `doctor` | `doc123` |

## 8. Implemented Functionality & Current Limitations
- **Completed:** Authentication & RBAC, Hospital Dashboard, Patient Management, Doctor Management, Appointment Booking (with duplicate slot prevention), Bed Management.
- **Partially Developed:** Admissions & Discharges (advanced discharge documentation pending), Medicine Inventory (automated purchasing/restocking pending).
- **Under Testing:** AI Workload Prediction, Role-based security & integration testing.
