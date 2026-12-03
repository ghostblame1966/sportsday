import sqlite3
import csv
import os
from datetime import datetime
from src.database.connection import get_connection

def query_dynamic_report(house_filter, gender, grade, group_by):
    """Runs high-performance filtered searches across competitor database."""
    conn = get_connection()
    cursor = conn.cursor()
    
    if group_by == "None (Individual List)":
        headers = ("Record No", "Student ID", "English Name", "Chinese Name", "Gender", "Class", "Class No", "Birthday", "House Code", "Grade", "Points")
        query = "SELECT record_no, student_id, english_name, chinese_name, gender, class_name, class_no, birthday, house_code, grade, points_earned FROM participants WHERE 1=1"
        params = []
        if house_filter != "All":
            query += " AND house_code = ?"
            params.append(house_filter)
        if gender != "All":
            query += " AND gender = ?"
            params.append(gender)
        if grade != "All":
            query += " AND grade = ?"
            params.append(grade)
        query += " ORDER BY points_earned DESC"
    else:
        col_mapping = {"House Code": "house_code", "Grade": "grade", "Gender": "gender"}
        col = col_mapping[group_by]
        headers = (f"{group_by} Category", "Total Participants", "Total Score Points", "Average Points")
        query = f"SELECT {col}, COUNT(record_no), SUM(points_earned), ROUND(AVG(points_earned),1) FROM participants WHERE 1=1"
        params = []
        if house_filter != "All":
            query += " AND house_code = ?"
            params.append(house_filter)
        if gender != "All":
            query += " AND gender = ?"
            params.append(gender)
        if grade != "All":
            query += " AND grade = ?"
            params.append(grade)
        query += f" GROUP BY {col} ORDER BY SUM(points_earned) DESC"

    cursor.execute(query, params)
    rows = cursor.fetchall()
    conn.close()
    return headers, rows

def export_report_to_csv(headers, rows):
    """Saves dynamic reports directly to user desktop."""
    try:
        desktop = os.path.join(os.path.expanduser("~"), "Desktop")
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filepath = os.path.join(desktop, f"Sportsday_Report_{timestamp}.csv")
        with open(filepath, mode="w", newline="", encoding="utf-8-sig") as file:
            writer = csv.writer(file)
            writer.writerow(headers)
            csv_rows = [tuple(("" if val is None else val) for val in r) for r in rows]
            writer.writerows(csv_rows)
        return True, filepath
    except Exception as e:
        return False, str(e)
