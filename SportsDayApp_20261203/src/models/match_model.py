import sqlite3
from src.database.connection import get_connection

def get_all_houses():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT house_code, house_name FROM houses ORDER BY house_code ASC")
    rows = cursor.fetchall()
    conn.close()
    return rows

def get_house_standings():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT hs.house_code, h.house_name, hs.gold_medals, hs.silver_medals, hs.bronze_medals, hs.total_points
        FROM house_standings hs
        JOIN houses h ON hs.house_code = h.house_code
        ORDER BY hs.total_points DESC, hs.gold_medals DESC
    """)
    rows = cursor.fetchall()
    conn.close()
    return rows

def get_events_list():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT id, event_name, event_code, grade, event_sex FROM events ORDER BY id DESC")
    rows = cursor.fetchall()
    conn.close()
    return rows

def add_points_to_athlete_and_house(record_no, points, medal_type=None):
    """Referees commit scores to an athlete and sync results to House Scoreboard standings."""
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT house_code FROM participants WHERE record_no = ?", (record_no,))
        house_row = cursor.fetchone()
        
        # Increment athlete score
        cursor.execute("UPDATE participants SET points_earned = points_earned + ? WHERE record_no = ?", (points, record_no))
        
        if house_row and house_row[0]:
            house_code = house_row[0]
            # Increment house total points
            cursor.execute("UPDATE house_standings SET total_points = total_points + ? WHERE house_code = ?", (points, house_code))
            
            # Record medal counts
            if medal_type == "Gold":
                cursor.execute("UPDATE house_standings SET gold_medals = gold_medals + 1 WHERE house_code = ?", (house_code,))
            elif medal_type == "Silver":
                cursor.execute("UPDATE house_standings SET silver_medals = silver_medals + 1 WHERE house_code = ?", (house_code,))
            elif medal_type == "Bronze":
                cursor.execute("UPDATE house_standings SET bronze_medals = bronze_medals + 1 WHERE house_code = ?", (house_code,))
        
        conn.commit()
        success = True
    except Exception as e:
        conn.rollback()
        print("Scoring transactional failure:", e)
        success = False
    finally:
        conn.close()
    return success
