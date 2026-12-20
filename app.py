
import os
import sqlite3
import uuid
from datetime import datetime
from flask import Flask, render_template, request, jsonify

app = Flask(__name__)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATABASE = os.path.join(BASE_DIR, "fleximeals.db")


# -----------------------------------------
# DATABASE CONNECTION
# -----------------------------------------

def get_db():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn


# -----------------------------------------
# CREATE DATABASE TABLES
# -----------------------------------------

def init_db():
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS subscription (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            plan_name TEXT NOT NULL,
            total_credits INTEGER NOT NULL,
            remaining_credits INTEGER NOT NULL,
            preference TEXT NOT NULL,
            status TEXT NOT NULL
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS bookings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            booking_id TEXT UNIQUE NOT NULL,
            meal_name TEXT NOT NULL,
            meal_type TEXT NOT NULL,
            pickup_time TEXT NOT NULL,
            status TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
    """)

    conn.commit()

    # Migrate old plural table if it exists.
    cursor.execute("""
        SELECT name FROM sqlite_master
        WHERE type='table' AND name='subscriptions'
    """)

    old_table = cursor.fetchone()

    if old_table:
        cursor.execute("""
            SELECT COUNT(*) AS total FROM subscription
        """)
        new_count = cursor.fetchone()["total"]

        if new_count == 0:
            try:
                cursor.execute("""
                    INSERT INTO subscription
                    (plan_name, total_credits, remaining_credits,
                     preference, status)
                    SELECT plan_name, total_credits, remaining_credits,
                           preference, status
                    FROM subscriptions
                    LIMIT 1
                """)
            except sqlite3.Error:
                pass

    conn.commit()
    conn.close()


# -----------------------------------------
# HELPER FUNCTIONS
# -----------------------------------------

def get_subscription():
    conn = get_db()
    row = conn.execute("""
        SELECT * FROM subscription
        ORDER BY id DESC LIMIT 1
    """).fetchone()
    conn.close()

    return row


def get_active_booking():
    conn = get_db()
    row = conn.execute("""
        SELECT * FROM bookings
        WHERE status='Confirmed'
        ORDER BY id DESC LIMIT 1
    """).fetchone()
    conn.close()

    return row


def booking_to_dict(row):
    if row is None:
        return None

    return {
        "id": row["id"],
        "booking_id": row["booking_id"],
        "meal_name": row["meal_name"],
        "meal_type": row["meal_type"],
        "pickup_time": row["pickup_time"],
        "status": row["status"],
        "created_at": row["created_at"]
    }


def subscription_to_dict(row):
    if row is None:
        return None

    return {
        "id": row["id"],
        "plan_name": row["plan_name"],
        "total_credits": row["total_credits"],
        "remaining_credits": row["remaining_credits"],
        "preference": row["preference"],
        "status": row["status"]
    }


def error_response(message, status_code=400):
    return jsonify({
        "success": False,
        "message": message
    }), status_code


# -----------------------------------------
# HOME PAGE
# -----------------------------------------

@app.route("/")
def home():
    return render_template("index.html")


# -----------------------------------------
# GET APPLICATION DATA
# -----------------------------------------

@app.route("/api/dashboard", methods=["GET"])
def dashboard():
    subscription = get_subscription()
    booking = get_active_booking()

    return jsonify({
        "success": True,
        "subscription": subscription_to_dict(subscription),
        "booking": booking_to_dict(booking)
    })


# -----------------------------------------
# ACTIVATE STARTER PLAN
# -----------------------------------------

@app.route("/api/activate-plan", methods=["POST"])
def activate_plan():
    data = request.get_json(silent=True) or {}

    preference = data.get("preference", "Both")

    if preference not in ["Veg", "Non-Veg", "Both"]:
        return error_response("Please select a valid food preference.")

    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT id FROM subscription
        WHERE status='Active'
        LIMIT 1
    """)

    existing = cursor.fetchone()

    if existing:
        conn.close()
        return error_response("You already have an active meal plan.")

    cursor.execute("""
        INSERT INTO subscription
        (plan_name, total_credits, remaining_credits,
         preference, status)
        VALUES (?, ?, ?, ?, ?)
    """, ("Flexi Starter", 5, 5, preference, "Active"))

    conn.commit()

    subscription = cursor.execute("""
        SELECT * FROM subscription
        ORDER BY id DESC LIMIT 1
    """).fetchone()

    conn.close()

    return jsonify({
        "success": True,
        "message": "Your Flexi Starter plan is activated!",
        "subscription": subscription_to_dict(subscription)
    })


# -----------------------------------------
# GET SUBSCRIPTION DETAILS
# -----------------------------------------

@app.route("/api/subscription", methods=["GET"])
def subscription_details():
    subscription = get_subscription()

    return jsonify({
        "success": True,
        "subscription": subscription_to_dict(subscription)
    })


# -----------------------------------------
# CREATE MEAL BOOKING
# -----------------------------------------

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
    cursor = conn.cursor()

    try:
        cursor.execute("BEGIN IMMEDIATE")

        subscription = cursor.execute("""
            SELECT * FROM subscription
            WHERE status='Active'
            ORDER BY id DESC LIMIT 1
        """).fetchone()

        if subscription is None:
            conn.rollback()
            conn.close()
            return error_response("Please activate a meal plan first.")

        if subscription["remaining_credits"] <= 0:
            conn.rollback()
            conn.close()
            return error_response("You have no meal credits remaining.")

        if subscription["preference"] == "Veg" and meal_type != "Veg":
            conn.rollback()
            conn.close()
            return error_response("Your plan allows Veg meals only.")

        if subscription["preference"] == "Non-Veg" and meal_type != "Non-Veg":
            conn.rollback()
            conn.close()
            return error_response("Your plan allows Non-Veg meals only.")

        active = cursor.execute("""
            SELECT id FROM bookings
            WHERE status='Confirmed'
            LIMIT 1
        """).fetchone()

        if active:
            conn.rollback()
            conn.close()
            return error_response("You already have an active booking.")

        booking_id = "FM-" + uuid.uuid4().hex[:8].upper()
        created_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        cursor.execute("""
            INSERT INTO bookings
            (booking_id, meal_name, meal_type, pickup_time,
             status, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            booking_id,
            meal_name,
            meal_type,
            pickup_time,
            "Confirmed",
            created_at
        ))

        # This is a prototype simulation.
        # Booking does not deduct meal credits.

        conn.commit()

        booking = cursor.execute("""
            SELECT * FROM bookings
            WHERE booking_id=?
        """, (booking_id,)).fetchone()

        conn.close()

        return jsonify({
            "success": True,
            "message": "Your pickup has been confirmed!",
            "booking": booking_to_dict(booking)
        })

    except sqlite3.Error as error:
        conn.rollback()
        conn.close()
        return error_response("Booking failed: " + str(error), 500)


# -----------------------------------------
# GET ALL BOOKINGS
# -----------------------------------------

@app.route("/api/bookings", methods=["GET"])
def all_bookings():
    conn = get_db()

    rows = conn.execute("""
        SELECT * FROM bookings
        ORDER BY id DESC
    """).fetchall()

    conn.close()

    return jsonify({
        "success": True,
        "bookings": [booking_to_dict(row) for row in rows]
    })


# -----------------------------------------
# CANCEL / SKIP BOOKING
# -----------------------------------------

@app.route("/api/skip", methods=["POST"])
def skip_booking():
    data = request.get_json(silent=True) or {}
    booking_id = data.get("booking_id", "").strip()

    if not booking_id:
        return error_response("Booking ID is required.")

    conn = get_db()

    cursor = conn.cursor()
    cursor.execute("""
        UPDATE bookings
        SET status='Skipped'
        WHERE booking_id=? AND status='Confirmed'
    """, (booking_id,))

    if cursor.rowcount == 0:
        conn.close()
        return error_response("Active booking not found.")

    conn.commit()
    conn.close()

    return jsonify({
        "success": True,
        "message": "Booking skipped successfully. Your credits are unchanged."
    })


# -----------------------------------------
# SWAP BOOKING
# -----------------------------------------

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
    cursor = conn.cursor()

    subscription = cursor.execute("""
        SELECT * FROM subscription
        WHERE status='Active'
        ORDER BY id DESC LIMIT 1
    """).fetchone()

    if subscription is None:
        conn.close()
        return error_response("No active meal plan found.")

    if subscription["preference"] == "Veg" and new_type != "Veg":
        conn.close()
        return error_response("Your plan allows Veg meals only.")

    if subscription["preference"] == "Non-Veg" and new_type != "Non-Veg":
        conn.close()
        return error_response("Your plan allows Non-Veg meals only.")

    cursor.execute("""
        UPDATE bookings
        SET meal_name=?, meal_type=?
        WHERE booking_id=? AND status='Confirmed'
    """, (new_meal, new_type, booking_id))

    if cursor.rowcount == 0:
        conn.close()
        return error_response("Active booking not found.")

    conn.commit()

    updated = cursor.execute("""
        SELECT * FROM bookings WHERE booking_id=?
    """, (booking_id,)).fetchone()

    conn.close()

    return jsonify({
        "success": True,
        "message": "Meal swapped successfully!",
        "booking": booking_to_dict(updated)
    })


# -----------------------------------------
# RESET DEMO DATA
# -----------------------------------------

@app.route("/api/reset", methods=["POST"])
def reset_demo():
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("DELETE FROM bookings")
    cursor.execute("DELETE FROM subscription")

    conn.commit()
    conn.close()

    return jsonify({
        "success": True,
        "message": "Demo data has been reset."
    })


# -----------------------------------------
# START APPLICATION
# -----------------------------------------

if __name__ == "__main__":
    init_db()
    app.run(debug=True, host="127.0.0.1", port=5000)
