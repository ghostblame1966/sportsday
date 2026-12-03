"""
Sports Day App - Annual Database Reset Tool
Path: src/reset_database.py
"""

import os
import sys

# Dynamic Path Fix: Ensure the project root is in the Python lookup path [source: 3]
current_dir = os.path.dirname(os.path.abspath(__file__))
# If running inside 'src', go one level up to 'SportsDayApp' [source: 3]
project_root = os.path.abspath(os.path.join(current_dir, ".."))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

import sqlite3
from src.database.connection import get_connection


def reset_for_new_year():
    print("⚡ Starting Annual Sports Day Database Reset...")
    
    # Connect to your central SQLite database
    conn = get_connection()
    cursor = conn.cursor()
    
    try:
        # Disable foreign keys temporarily to clear tables without constraint failures
        cursor.execute("PRAGMA foreign_keys = OFF;")
        
        # 1. Clear athlete and lane allocation tables
        print("🧹 Clearing legacy athlete rosters and lane distributions...")
        cursor.execute("DELETE FROM participants;")
        cursor.execute("DELETE FROM lane_heats;")
        

        # Clear program schedule tables
        cursor.execute("DELETE FROM heats_program;")
        cursor.execute("DELETE FROM finals_program;")


         # Clear program lane finals tables
        cursor.execute("DELETE FROM lane_finals;")


         # Clear program event tables
        cursor.execute("DELETE FROM events;")


        # 2. Reset the auto-increment counters back to 0 (so the next insert starts at 1) [source: 2, 8]
        print("🔄 Resetting sequence counters back to 1...")
        cursor.execute("DELETE FROM sqlite_sequence WHERE name='participants';")
        cursor.execute("DELETE FROM sqlite_sequence WHERE name='lane_heats';")
        cursor.execute("DELETE FROM sqlite_sequence WHERE name='heats_program';")
        cursor.execute("DELETE FROM sqlite_sequence WHERE name='finals_program';")
        cursor.execute("DELETE FROM sqlite_sequence WHERE name='lane_finals';")
        cursor.execute("DELETE FROM sqlite_sequence WHERE name='events';")

        # Re-enable foreign keys
        cursor.execute("PRAGMA foreign_keys = ON;")
        
        conn.commit()
        print("\n✨ Database reset successful! Ready for next year's reload.")
        print("👉 Any new athlete added or imported will now begin at Record No: 1.")
        
    except Exception as e:
        conn.rollback()
        print(f"❌ Failed to reset database. Error: {e}")
    finally:
        conn.close()


if __name__ == "__main__":
    confirm = input("⚠️ WARNING: This will permanently delete all current athletes and schedules. Type 'YES' to confirm: ")
    if confirm.strip() == "YES":
        reset_for_new_year()
    else:
        print("Reset cancelled.")
