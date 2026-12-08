"""
AI-Assisted Appointment Workload Prediction Module (Experimental - Testing Phase).
Uses scikit-learn Linear Regression on 90+ days of synthetic historical data
with a chronological train-test split and MAE / RMSE evaluation.
Intended for administrative planning only.
"""
from datetime import datetime, timedelta
import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error

from database import get_db_connection


# Demonstration workload thresholds (appointments per day)
LOW_THRESHOLD = 22
HIGH_THRESHOLD = 32


def classify_workload(predicted_count):
    """Classify predicted appointment count into Low, Moderate, or High workload."""
    if predicted_count < LOW_THRESHOLD:
        return "Low"
    elif predicted_count <= HIGH_THRESHOLD:
        return "Moderate"
    return "High"


def train_and_predict(available_doctors_tomorrow=None):
    """
    Train a Linear Regression model on historical appointment data using a
    chronological 80/20 train-test split, compute MAE and RMSE on the test set,
    and predict next-day appointment workload.
    """
    conn = get_db_connection()
    df = pd.read_sql_query(
        "SELECT date, day_of_week, available_doctors, previous_day_appointments, appointment_count "
        "FROM appointment_history ORDER BY date ASC",
        conn,
    )

    if len(df) < 15:
        conn.close()
        raise ValueError("Insufficient historical data (minimum 15 days required).")

    features = ["day_of_week", "available_doctors", "previous_day_appointments"]
    target = "appointment_count"

    # Chronological 80/20 split (no shuffling, preserving time order)
    split_idx = int(len(df) * 0.8)
    train_df = df.iloc[:split_idx]
    test_df = df.iloc[split_idx:]

    model = LinearRegression()
    model.fit(train_df[features], train_df[target])

    # Evaluate on chronological test set
    test_preds = model.predict(test_df[features])
    mae = round(float(mean_absolute_error(test_df[target], test_preds)), 2)
    rmse = round(float(np.sqrt(mean_squared_error(test_df[target], test_preds))), 2)

    # Refit on full historical dataset for next-day forecast
    full_model = LinearRegression()
    full_model.fit(df[features], df[target])

    last_row = df.iloc[-1]
    last_date = datetime.strptime(last_row["date"], "%Y-%m-%d").date()
    next_date = last_date + timedelta(days=1)
    next_dow = next_date.weekday()

    if available_doctors_tomorrow is None:
        # Count currently available doctors from DB
        avail_row = conn.execute(
            "SELECT COUNT(*) AS cnt FROM doctors WHERE availability_status = 'Available'"
        ).fetchone()
        available_doctors_tomorrow = int(avail_row["cnt"]) if avail_row else 7

    prev_day_appts = int(last_row["appointment_count"])
    X_next = pd.DataFrame(
        [[next_dow, available_doctors_tomorrow, prev_day_appts]],
        columns=features,
    )
    predicted_next = round(float(max(0.0, full_model.predict(X_next)[0])), 1)
    workload_level = classify_workload(predicted_next)

    # Save prediction record
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    next_date_str = next_date.strftime("%Y-%m-%d")
    conn.execute(
        """INSERT INTO predictions
        (prediction_date, predicted_appointments, actual_appointments, workload_level, mae, rmse, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (next_date_str, predicted_next, None, workload_level, mae, rmse, now_str),
    )
    conn.commit()
    conn.close()

    # Prepare recent 30 days + test set actual vs predicted for charts
    recent_df = df.tail(30)
    test_chart = [
        {
            "date": row["date"],
            "actual": int(row["appointment_count"]),
            "predicted": round(float(pred), 1),
        }
        for (_, row), pred in zip(test_df.iterrows(), test_preds)
    ]

    return {
        "prediction_date": next_date_str,
        "predicted_appointments": predicted_next,
        "workload_level": workload_level,
        "available_doctors": available_doctors_tomorrow,
        "previous_day_appointments": prev_day_appts,
        "mae": mae,
        "rmse": rmse,
        "train_size": len(train_df),
        "test_size": len(test_df),
        "recent_dates": recent_df["date"].tolist(),
        "recent_counts": recent_df["appointment_count"].astype(int).tolist(),
        "test_chart": test_chart,
    }
