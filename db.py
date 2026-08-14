import sqlite3
from datetime import date

DB_PATH = "lift_history.db"

def init_db():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS lifts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT,
            exercise TEXT,
            weight REAL,
            reps INTEGER,
            est_1rm REAL
        )
    """)
    conn.commit()
    conn.close()

def log_lift(exercise, weight, reps, est_1rm):
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        "INSERT INTO lifts (date, exercise, weight, reps, est_1rm) VALUES (?, ?, ?, ?, ?)",
        (str(date.today()), exercise, weight, reps, est_1rm)
    )
    conn.commit()
    conn.close()

def get_history(exercise=None):
    conn = sqlite3.connect(DB_PATH)
    if exercise:
        rows = conn.execute(
            "SELECT date, exercise, weight, reps, est_1rm FROM lifts WHERE exercise = ? ORDER BY date",
            (exercise,)
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT date, exercise, weight, reps, est_1rm FROM lifts ORDER BY date"
        ).fetchall()
    conn.close()
    return rows

def delete_entry(entry_id):
    conn = sqlite3.connect(DB_PATH)
    conn.execute("DELETE FROM lifts WHERE id = ?", (entry_id,))
    conn.commit()
    conn.close()