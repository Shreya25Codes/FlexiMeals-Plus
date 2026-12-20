
import os
import sqlite3
import uuid
from datetime import datetime
from flask import Flask, render_template, request, jsonify

app = Flask(__name__)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATABASE = os.path.join(BASE_DIR, "fleximeals.db")


# DATABASE CONNECTION

def get_db():
    conn = sqlite3.connect(DATABASE, timeout=30)
    conn.row_factory = sqlite3.Row
    return conn


# DATABASE INITIALIZATION AND MIGRATION

def add_column_if_missing(cursor, table, column, definition):
    columns = [
        row["name"]
        for row in cursor.execute(
            f"PRAGMA table_info({table})"
        ).fetchall()
    ]

    if column not in columns:
        cursor.execute(
            f"ALTER TABLE {table} ADD COLUMN {column} {definition}"
        )


def init_db():
    conn = get_db()
    cursor = conn.cursor()

    try:
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS subscription (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                plan_name TEXT NOT NULL DEFAULT 'Flexi Starter',
                total_credits INTEGER NOT NULL DEFAULT 5,
                remaining_credits INTEGER NOT NULL DEFAULT 5,
                preference TEXT NOT NULL DEFAULT 'Both',
                status TEXT NOT NULL DEFAULT 'Active'
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS bookings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                booking_id TEXT UNIQUE,
                meal_name TEXT NOT NULL DEFAULT '',
                meal_type TEXT NOT NULL DEFAULT 'Veg',
                pickup_time TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'Confirmed',
                created_at TEXT NOT NULL DEFAULT ''
            )
        """)

        # Fix older database structures
        add_column_if_missing(
            cursor, "subscription", "plan_name",
            "TEXT NOT NULL DEFAULT 'Flexi Starter'"
        )
        add_column_if_missing(
            cursor, "subscription", "total_credits",
            "INTEGER NOT NULL DEFAULT 5"
        )
        add_column_if_missing(
            cursor, "subscription", "remaining_credits",
            "INTEGER NOT NULL DEFAULT 5"
        )
        add_column_if_missing(
            cursor, "subscription", "preference",
            "TEXT NOT NULL DEFAULT 'Both'"
        )
        add_column_if_missing(
            cursor, "subscription", "status",
            "TEXT NOT NULL DEFAULT 'Active'"
        )

        add_column_if_missing(
            cursor, "bookings", "booking_id", "TEXT"
        )
        add_column_if_missing(
            cursor, "bookings", "meal_name",
            "TEXT NOT NULL DEFAULT ''"
        )
        add_column_if_missing(
            cursor, "bookings", "meal_type",
            "TEXT NOT NULL DEFAULT 'Veg'"
        )
        add_column_if_missing(
            cursor, "bookings", "pickup_time",
            "TEXT NOT NULL DEFAULT ''"
        )
        add_column_if_missing(
            cursor, "bookings", "status",
            "TEXT NOT NULL DEFAULT 'Confirmed'"
        )
        add_column_if_missing(
            cursor, "bookings", "created_at",
            "TEXT NOT NULL DEFAULT ''"
        )

        conn.commit()

    finally:
        conn.close()


# Initialize database when Gunicorn starts
init_db()


# HELPER FUNCTIONS

def get_subscription():
    conn = get_db()
    try:
        return conn.execute("""
            SELECT * FROM subscription
            ORDER BY id DESC LIMIT 1
        """).fetchone()
    finally:
        conn.close()


def get_active_booking():
    conn = get_db()
    try:
        return conn.execute("""
            SELECT * FROM bookings
            WHERE status = 'Confirmed'
            ORDER BY id DESC LIMIT 1
        """).fetchone()
    finally:
        conn.close()


def subscription_to_dict(row):
    if row is None:
        return None

    return dict(row)


def booking_to_dict(row):
    if row is None:
        return None

    return dict(row)


def error_response(message, status_code=400):
    return jsonify({
        "success": False,
        "message": message
    }), status_code


# HOME PAGE

@app.route("/")
def home():
    return render_template("index.html")


# DASHBOARD

@app.route("/api/dashboard", methods=["GET"])
def dashboard():
    try:
        return jsonify({
            "success": True,
            "subscription": subscription_to_dict(get_subscription()),
            "booking": booking_to_dict(get_active_booking())
        })
    except sqlite3.Error as error:
        app.logger.exception("Dashboard database error")
        return error_response(str(error), 500)


# ACTIVATE PLAN

@app.route("/api/activate-plan", methods=["POST"])
def activate_plan():
    data = request.get_json(silent=True) or {}
    preference = data.get("preference", "Both")

    if preference not in ["Veg", "Non-Veg", "Both"]:
        return error_response("Please select a valid food preference.")

    conn = get_db()

    try:
        cursor = conn.cursor()
        cursor.execute("BEGIN IMMEDIATE")

        existing = cursor.execute("""
            SELECT id FROM subscription
            WHERE status = 'Active'
            LIMIT 1
        """).fetchone()

        if existing:
            conn.rollback()
            return error_response("You already have an active meal plan.")

        cursor.execute("""
            INSERT INTO subscription
            (plan_name, total_credits, remaining_credits, preference, status)
            VALUES (?, ?, ?, ?, ?)
        """, ("Flexi Starter", 5, 5, preference, "Active"))

        subscription = cursor.execute("""
            SELECT * FROM subscription
            ORDER BY id DESC LIMIT 1
        """).fetchone()

        conn.commit()

        return jsonify({
            "success": True,
            "message": "Your Flexi Starter plan is activated!",
            "subscription": subscription_to_dict(subscription)
        })

    except sqlite3.Error as error:
        conn.rollback()
        app.logger.exception("Plan activation error")
        return error_response(str(error), 500)

    finally:
        conn.close()


# SUBSCRIPTION DETAILS

@app.route("/api/subscription", methods=["GET"])
def subscription_details():
    try:
        return jsonify({
            "success": True,
            "subscription": subscription_to_dict(get_subscription())
        })
    except sqlite3.Error as error:
        app.logger.exception("Subscription error")
        return error_response(str(error), 500)


# CREATE BOOKING

@app.route("/api/book", methods=["POST"])
def create_booking():
    data = request.get_json(silent=True) or {}

    meal_name = data.get("meal_name", "").strip()
    meal_type = data.get("meal_type", "").strip()
    pickup_time = data.get("pickup_time", "").strip()

    if not meal_name:
        return error_response("Please select a meal.")

    if meal_type not in ["Veg", "Non-Veg"]:
        return error_response("Invalid meal type.")

    valid_slots = [
        "12:00 PM - 12:30 PM",
        "12:30 PM - 1:00 PM",
        "1:00 PM - 1:30 PM",
        "1:30 PM - 2:00 PM",
        "2:00 PM - 2:30 PM"
    ]

    if pickup_time not in valid_slots:
        return error_response("Please select a valid pickup slot.")

    conn = get_db()

    try:
        cursor = conn.cursor()
        cursor.execute("BEGIN IMMEDIATE")

        subscription = cursor.execute("""
            SELECT * FROM subscription
            WHERE status = 'Active'
            ORDER BY id DESC LIMIT 1
        """).fetchone()

        if subscription is None:
            conn.rollback()
            return error_response("Please activate a meal plan first.")

        if subscription["remaining_credits"] <= 0:
            conn.rollback()
            return error_response("You have no meal credits remaining.")

        if subscription["preference"] == "Veg" and meal_type != "Veg":
            conn.rollback()
            return error_response("Your plan allows Veg meals only.")

        if subscription["preference"] == "Non-Veg" and meal_type != "Non-Veg":
            conn.rollback()
            return error_response("Your plan allows Non-Veg meals only.")

        active = cursor.execute("""
            SELECT id FROM bookings
            WHERE status = 'Confirmed'
            LIMIT 1
        """).fetchone()

        if active:
            conn.rollback()
            return error_response("You already have an active booking.")

        booking_id = "FM-" + uuid.uuid4().hex[:8].upper()
        created_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        cursor.execute("""
            INSERT INTO bookings
            (booking_id, meal_name, meal_type, pickup_time, status, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            booking_id, meal_name, meal_type,
            pickup_time, "Confirmed", created_at
        ))

        booking = cursor.execute("""
            SELECT * FROM bookings WHERE booking_id = ?
        """, (booking_id,)).fetchone()

        conn.commit()

        return jsonify({
            "success": True,
            "message": "Your pickup has been confirmed!",
            "booking": booking_to_dict(booking)
        })

    except sqlite3.Error as error:
        conn.rollback()
        app.logger.exception("Booking error")
        return error_response(str(error), 500)

    finally:
        conn.close()


# ALL BOOKINGS

@app.route("/api/bookings", methods=["GET"])
def all_bookings():
    conn = get_db()

    try:
        rows = conn.execute("""
            SELECT * FROM bookings ORDER BY id DESC
        """).fetchall()

        return jsonify({
            "success": True,
            "bookings": [booking_to_dict(row) for row in rows]
        })

    except sqlite3.Error as error:
        app.logger.exception("Bookings error")
        return error_response(str(error), 500)

    finally:
        conn.close()


# SKIP BOOKING

@app.route("/api/skip", methods=["POST"])
def skip_booking():
    data = request.get_json(silent=True) or {}
    booking_id = data.get("booking_id", "").strip()

    if not booking_id:
        return error_response("Booking ID is required.")

    conn = get_db()

    try:
        cursor = conn.cursor()
        cursor.execute("""
            UPDATE bookings
            SET status = 'Skipped'
            WHERE booking_id = ? AND status = 'Confirmed'
        """, (booking_id,))

        if cursor.rowcount == 0:
            return error_response("Active booking not found.")

        conn.commit()

        return jsonify({
            "success": True,
            "message": "Booking skipped successfully. Your credits are unchanged."
        })

    except sqlite3.Error as error:
        conn.rollback()
        app.logger.exception("Skip booking error")
        return error_response(str(error), 500)

    finally:
        conn.close()


# SWAP BOOKING

@app.route("/api/swap", methods=["POST"])
def swap_booking():
    data = request.get_json(silent=True) or {}

    booking_id = data.get("booking_id", "").strip()
    new_meal = data.get("meal_name", "").strip()
    new_type = data.get("meal_type", "").strip()

    if not booking_id or not new_meal:
        return error_response("Booking and meal details are required.")

    if new_type not in ["Veg", "Non-Veg"]:
        return error_response("Invalid meal type.")

    conn = get_db()

    try:
        cursor = conn.cursor()

        subscription = cursor.execute("""
            SELECT * FROM subscription
            WHERE status = 'Active'
            ORDER BY id DESC LIMIT 1
        """).fetchone()

        if subscription is None:
            return error_response("No active meal plan found.")

        if subscription["preference"] == "Veg" and new_type != "Veg":
            return error_response("Your plan allows Veg meals only.")

        if subscription["preference"] == "Non-Veg" and new_type != "Non-Veg":
            return error_response("Your plan allows Non-Veg meals only.")

        cursor.execute("""
            UPDATE bookings
            SET meal_name = ?, meal_type = ?
            WHERE booking_id = ? AND status = 'Confirmed'
        """, (new_meal, new_type, booking_id))

        if cursor.rowcount == 0:
            return error_response("Active booking not found.")

        updated = cursor.execute("""
            SELECT * FROM bookings WHERE booking_id = ?
        """, (booking_id,)).fetchone()

        conn.commit()

        return jsonify({
            "success": True,
            "message": "Meal swapped successfully!",
            "booking": booking_to_dict(updated)
        })

    except sqlite3.Error as error:
        conn.rollback()
        app.logger.exception("Swap booking error")
        return error_response(str(error), 500)

    finally:
        conn.close()


# RESET DEMO DATA

@app.route("/api/reset", methods=["POST"])
def reset_demo():
    conn = get_db()

    try:
        conn.execute("DELETE FROM bookings")
        conn.execute("DELETE FROM subscription")
        conn.commit()

        return jsonify({
            "success": True,
            "message": "Demo data has been reset."
        })

    except sqlite3.Error as error:
        conn.rollback()
        app.logger.exception("Reset error")
        return error_response(str(error), 500)

    finally:
        conn.close()


# START APPLICATION

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)
