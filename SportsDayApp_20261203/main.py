import csv
from datetime import datetime
import os
import sqlite3
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk


# ==========================================
# --- 1. SYSTEM DATABASE & RELATION SETUP ---
# ==========================================

def init_database():
    """Initializes tables and automatically repairs/migrates old structures."""
    conn = sqlite3.connect("sportsday.db")
    cursor = conn.cursor()
    cursor.execute("PRAGMA foreign_keys = ON;")
    
    # MIGRATION: Drop old tables if the legacy strict schema is detected
    try:
        cursor.execute("PRAGMA table_info(participants)")
        columns_info = cursor.fetchall()
        needs_migration = False
        for col in columns_info:
            # col[1] is column name, col[3] is notnull constraint (1 if NOT NULL)
            if col[1] in ('english_name', 'gender', 'class_name', 'grade') and col[3] == 1:
                needs_migration = True
                break
            
        if needs_migration:
            cursor.execute("DROP TABLE IF EXISTS team_members")
            cursor.execute("DROP TABLE IF EXISTS teams")
            cursor.execute("DROP TABLE IF EXISTS participants")
            cursor.execute("DROP TABLE IF EXISTS house_standings")
            cursor.execute("DROP TABLE IF EXISTS houses")
            cursor.execute("DROP TABLE IF EXISTS events")
            conn.commit()
    except Exception:
        pass
    
    # Table 1: Settings
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS system_settings (
            setting_key TEXT PRIMARY KEY,
            setting_value TEXT
        )
    """)
    
    # Table 2: Houses Table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS houses (
            house_code TEXT PRIMARY KEY,
            house_name TEXT UNIQUE NOT NULL
        )
    """)

    # Table 3: House Medal Standings (Unified scoreboard)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS house_standings (
            house_code TEXT PRIMARY KEY,
            gold_medals INTEGER DEFAULT 0,
            silver_medals INTEGER DEFAULT 0,
            bronze_medals INTEGER DEFAULT 0,
            total_points INTEGER DEFAULT 0,
            FOREIGN KEY (house_code) REFERENCES houses(house_code) ON DELETE CASCADE ON UPDATE CASCADE
        )
    """)
    
    # Table 4: Events
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            event_name TEXT NOT NULL,
            event_code TEXT UNIQUE NOT NULL,
            grade TEXT NOT NULL,
            event_sex TEXT NOT NULL
        )
    """)
    
    # Table 5: Competitors with comprehensive biological details (STREAMLINED NULLABLE FIELDS)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS participants (
            record_no INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id TEXT UNIQUE NOT NULL,
            english_name TEXT,
            chinese_name TEXT,
            gender TEXT,
            class_name TEXT,
            class_no TEXT,
            birthday TEXT,
            height REAL,
            weight REAL,
            house_code TEXT,
            grade TEXT,
            points_earned INTEGER DEFAULT 0,
            FOREIGN KEY (house_code) REFERENCES houses(house_code) ON UPDATE CASCADE
        )
    """)
    
    # Table 6: Cooperative Teams
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS teams (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            team_name TEXT NOT NULL,
            event_id INTEGER NOT NULL,
            FOREIGN KEY (event_id) REFERENCES events(id) ON DELETE CASCADE
        )
    """)
    
    # Table 7: Team Membership Mapping
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS team_members (
            team_id INTEGER NOT NULL,
            participant_id INTEGER NOT NULL,
            PRIMARY KEY (team_id, participant_id),
            FOREIGN KEY (team_id) REFERENCES teams(id) ON DELETE CASCADE,
            FOREIGN KEY (participant_id) REFERENCES participants(record_no) ON DELETE CASCADE
        )
    """)
    
    # Seed Initial Settings & Parameters if Empty
    default_settings = [
        ("school_name", "Grand Horizon School"),
        ("comp_title", "Annual Fall Sports Meet"),
        ("heats_day", "2026-10-12"),
        ("finals_day", "2026-10-15"),
        ("school_year", "2026-2027"),
        ("std_score_heats", "1"),
        ("std_score_finals", "2"),
        ("record_break_heats", "3"),
        ("record_break_finals", "5"),
        ("record_even_heats", "2"),
        ("record_even_finals", "3"),
        ("bonus_participation", "1"),
        ("absence_penalty", "-1"),
        ("relay_multiplier", "2")
    ]
    cursor.executemany("INSERT OR IGNORE INTO system_settings (setting_key, setting_value) VALUES (?, ?)", default_settings)
        
    cursor.execute("SELECT COUNT(*) FROM houses")
    if cursor.fetchone()[0] == 0:
        cursor.executemany("INSERT INTO houses (house_code, house_name) VALUES (?, ?)", [
            ("GG", "Green"), ("RR", "Red"), ("BB", "Blue"), ("YY", "Yellow")
        ])

    cursor.execute("SELECT COUNT(*) FROM house_standings")
    if cursor.fetchone()[0] == 0:
        cursor.executemany("""
            INSERT INTO house_standings (house_code, gold_medals, silver_medals, bronze_medals, total_points)
            VALUES (?, ?, ?, ?, ?)
        """, [
            ("GG", 3, 1, 2, 13),
            ("RR", 1, 3, 1, 10),
            ("BB", 2, 0, 3, 9),
            ("YY", 0, 0, 0, 0)
        ])
        
    cursor.execute("SELECT COUNT(*) FROM events")
    if cursor.fetchone()[0] == 0:
        cursor.executemany("INSERT INTO events (event_name, event_code, grade, event_sex) VALUES (?, ?, ?, ?)", [
            ("100m Sprint", "TR-100", "A-Grade", "Male"),
            ("High Jump", "FL-HJ", "B-Grade", "Female"),
            ("4x100m Relay (Team)", "TR-4X1", "A-Grade", "Mixed")
        ])
        
    cursor.execute("SELECT COUNT(*) FROM participants")
    if cursor.fetchone()[0] == 0:
        cursor.executemany("""
            INSERT INTO participants (student_id, english_name, chinese_name, gender, class_name, class_no, birthday, height, weight, house_code, grade, points_earned)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, [
            ("ST-101", "Alice Smith", "施艾麗", "Female", "Class 1A", "05", "2006-05-12", 1.65, 54.5, "RR", "A-Grade", 10),
            ("ST-102", "Bob Jones", "張保羅", "Male", "Class 2A", "12", "2005-08-20", 1.80, 75.0, "BB", "B-Grade", 5),
            ("ST-103", "Charlie Brown", None, "Male", "Class 1B", "02", "2007-11-03", None, None, "GG", "C-Grade", 8),
            ("ST-104", "Diana Prince", "戴安娜", "Female", "Class 2B", "15", "2004-12-15", 1.70, 60.0, "YY", "Open", 15)
        ])
        
    conn.commit()
    conn.close()


# ==========================================
# --- 2. WORKSPACE FRAMES (PAGES) ---
# ==========================================

class SchoolInfoSetupFrame(tk.Frame):
    """Module: Admin management of school details and scoring rules constants."""
    def __init__(self, parent):
        super().__init__(parent, bg="#ffffff", padx=10, pady=10)
        
        canvas = tk.Canvas(self, bg="#ffffff", highlightthickness=0)
        scrollbar = ttk.Scrollbar(self, orient="vertical", command=canvas.yview)
        self.scroll_frame = tk.Frame(canvas, bg="#ffffff")
        
        self.scroll_frame.bind(
            "<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
        )
        
        canvas.create_window((0, 0), window=self.scroll_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)
        
        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        
        tk.Label(
            self.scroll_frame, text="⚙️ School Information Setup", 
            font=("Arial", 14, "bold"), bg="#ffffff", fg="#2c3e50"
        ).pack(anchor="w", pady=(0, 15))
        
        # PANEL 1: BASIC SCHOOL INFORMATION
        f1 = tk.LabelFrame(
            self.scroll_frame, text=" Basic School & Competition Information ", 
            font=("Arial", 10, "bold"), bg="#ffffff", fg="#2c3e50", padx=15, pady=10
        )
        f1.pack(fill="x", pady=5)
        f1.columnconfigure(1, weight=1)
        
        tk.Label(f1, text="School Name:", bg="#ffffff", font=("Arial", 9, "bold")).grid(row=0, column=0, sticky="w", pady=5)
        self.school_entry = tk.Entry(f1, font=("Arial", 10))
        self.school_entry.grid(row=0, column=1, sticky="ew", padx=(15, 0), pady=5)
        
        tk.Label(f1, text="Competition Title:", bg="#ffffff", font=("Arial", 9, "bold")).grid(row=1, column=0, sticky="w", pady=5)
        self.title_entry = tk.Entry(f1, font=("Arial", 10))
        self.title_entry.grid(row=1, column=1, sticky="ew", padx=(15, 0), pady=5)
        
        tk.Label(f1, text="School Year:", bg="#ffffff", font=("Arial", 9, "bold")).grid(row=2, column=0, sticky="w", pady=5)
        self.year_entry = tk.Entry(f1, font=("Arial", 10))
        self.year_entry.grid(row=2, column=1, sticky="ew", padx=(15, 0), pady=5)
        
        tk.Label(f1, text="Date of Heats Day:", bg="#ffffff", font=("Arial", 9, "bold")).grid(row=3, column=0, sticky="w", pady=5)
        self.heats_entry = tk.Entry(f1, font=("Arial", 10))
        self.heats_entry.grid(row=3, column=1, sticky="ew", padx=(15, 0), pady=5)
        
        tk.Label(f1, text="Date of Finals Day:", bg="#ffffff", font=("Arial", 9, "bold")).grid(row=4, column=0, sticky="w", pady=5)
        self.finals_entry = tk.Entry(f1, font=("Arial", 10))
        self.finals_entry.grid(row=4, column=1, sticky="ew", padx=(15, 0), pady=5)
        
        # PANEL 2: STANDARD & RECORD SCORING MATRIX
        f2 = tk.LabelFrame(
            self.scroll_frame, text=" Scores for Standard Time and Record Time ", 
            font=("Arial", 10, "bold"), bg="#ffffff", fg="#2c3e50", padx=15, pady=10
        )
        f2.pack(fill="x", pady=10)
        f2.columnconfigure(0, weight=2)
        f2.columnconfigure(1, weight=1)
        f2.columnconfigure(2, weight=1)
        
        tk.Label(f2, text="Score Factor / Metric Type", font=("Arial", 9, "bold"), bg="#ffffff", fg="#7f8c8d").grid(row=0, column=0, sticky="w", pady=5)
        tk.Label(f2, text="Heats / Time Trials", font=("Arial", 9, "bold"), bg="#ffffff", fg="#7f8c8d").grid(row=0, column=1, pady=5)
        tk.Label(f2, text="Finals / Straight Finals", font=("Arial", 9, "bold"), bg="#ffffff", fg="#7f8c8d").grid(row=0, column=2, pady=5)
        
        tk.Label(f2, text="Standard Time Score:", font=("Arial", 9, "bold"), bg="#ffffff").grid(row=1, column=0, sticky="w", pady=5)
        self.std_score_heats_entry = tk.Entry(f2, font=("Arial", 10), justify="center")
        self.std_score_heats_entry.grid(row=1, column=1, padx=10, pady=5, sticky="ew")
        self.std_score_finals_entry = tk.Entry(f2, font=("Arial", 10), justify="center")
        self.std_score_finals_entry.grid(row=1, column=2, padx=10, pady=5, sticky="ew")
        
        tk.Label(f2, text="Extra Score for Breaking Records:", font=("Arial", 9, "bold"), bg="#ffffff").grid(row=2, column=0, sticky="w", pady=5)
        self.record_break_heats_entry = tk.Entry(f2, font=("Arial", 10), justify="center")
        self.record_break_heats_entry.grid(row=2, column=1, padx=10, pady=5, sticky="ew")
        self.record_break_finals_entry = tk.Entry(f2, font=("Arial", 10), justify="center")
        self.record_break_finals_entry.grid(row=2, column=2, padx=10, pady=5, sticky="ew")
        
        tk.Label(f2, text="Extra Score for Record EVEN:", font=("Arial", 9, "bold"), bg="#ffffff").grid(row=3, column=0, sticky="w", pady=5)
        self.record_even_heats_entry = tk.Entry(f2, font=("Arial", 10), justify="center")
        self.record_even_heats_entry.grid(row=3, column=1, padx=10, pady=5, sticky="ew")
        self.record_even_finals_entry = tk.Entry(f2, font=("Arial", 10), justify="center")
        self.record_even_finals_entry.grid(row=3, column=2, padx=10, pady=5, sticky="ew")
        
        # PANEL 3: RULES, BONUSES & MULTIPLIERS
        f3 = tk.LabelFrame(
            self.scroll_frame, text=" Rule Constants & Event Multipliers ", 
            font=("Arial", 10, "bold"), bg="#ffffff", fg="#2c3e50", padx=15, pady=10
        )
        f3.pack(fill="x", pady=5)
        f3.columnconfigure(1, weight=1)
        
        tk.Label(f3, text="Bonus Score for Students participating in Heats/ Finals/ Day Events:", font=("Arial", 9, "bold"), bg="#ffffff", justify="left").grid(row=0, column=0, sticky="w", pady=8)
        self.bonus_participation_entry = tk.Entry(f3, font=("Arial", 10))
        self.bonus_participation_entry.grid(row=0, column=1, padx=(15, 0), pady=8, sticky="ew")
        
        tk.Label(f3, text="Participant Absence Penalty score:", font=("Arial", 9, "bold"), bg="#ffffff", justify="left").grid(row=1, column=0, sticky="w", pady=8)
        self.absence_penalty_entry = tk.Entry(f3, font=("Arial", 10))
        self.absence_penalty_entry.grid(row=1, column=1, padx=(15, 0), pady=8, sticky="ew")
        
        tk.Label(f3, text="Multiply Relay Events scores by (times):", font=("Arial", 9, "bold"), bg="#ffffff", justify="left").grid(row=2, column=0, sticky="w", pady=8)
        self.relay_multiplier_entry = tk.Entry(f3, font=("Arial", 10))
        self.relay_multiplier_entry.grid(row=2, column=1, padx=(15, 0), pady=8, sticky="ew")
        
        tk.Button(
            self.scroll_frame, text="💾 Save Configurations", bg="#27ae60", fg="white", 
            font=("Arial", 10, "bold"), command=self.save_settings, padx=15, pady=8, cursor="hand2"
        ).pack(anchor="w", pady=20)
        
        self.on_show()
        
    def on_show(self):
        conn = sqlite3.connect("sportsday.db")
        cursor = conn.cursor()
        cursor.execute("SELECT setting_key, setting_value FROM system_settings")
        settings = dict(cursor.fetchall())
        conn.close()
        
        self.school_entry.delete(0, tk.END)
        self.school_entry.insert(0, settings.get("school_name", ""))
        self.title_entry.delete(0, tk.END)
        self.title_entry.insert(0, settings.get("comp_title", ""))
        self.year_entry.delete(0, tk.END)
        self.year_entry.insert(0, settings.get("school_year", ""))
        self.heats_entry.delete(0, tk.END)
        self.heats_entry.insert(0, settings.get("heats_day", ""))
        self.finals_entry.delete(0, tk.END)
        self.finals_entry.insert(0, settings.get("finals_day", ""))

        self.std_score_heats_entry.delete(0, tk.END)
        self.std_score_heats_entry.insert(0, settings.get("std_score_heats", "1"))
        self.std_score_finals_entry.delete(0, tk.END)
        self.std_score_finals_entry.insert(0, settings.get("std_score_finals", "2"))
        self.record_break_heats_entry.delete(0, tk.END)
        self.record_break_heats_entry.insert(0, settings.get("record_break_heats", "3"))
        self.record_break_finals_entry.delete(0, tk.END)
        self.record_break_finals_entry.insert(0, settings.get("record_break_finals", "5"))
        self.record_even_heats_entry.delete(0, tk.END)
        self.record_even_heats_entry.insert(0, settings.get("record_even_heats", "2"))
        self.record_even_finals_entry.delete(0, tk.END)
        self.record_even_finals_entry.insert(0, settings.get("record_even_finals", "3"))

        self.bonus_participation_entry.delete(0, tk.END)
        self.bonus_participation_entry.insert(0, settings.get("bonus_participation", "1"))
        self.absence_penalty_entry.delete(0, tk.END)
        self.absence_penalty_entry.insert(0, settings.get("absence_penalty", "-1"))
        self.relay_multiplier_entry.delete(0, tk.END)
        self.relay_multiplier_entry.insert(0, settings.get("relay_multiplier", "2"))

    def save_settings(self):
        school = self.school_entry.get().strip()
        title = self.title_entry.get().strip()
        year = self.year_entry.get().strip()
        heats = self.heats_entry.get().strip()
        finals = self.finals_entry.get().strip()
        
        if not school or not title or not year:
            messagebox.showerror("Error", "School Name, Competition Title, and School Year are required.")
            return
            
        conn = sqlite3.connect("sportsday.db")
        cursor = conn.cursor()
        updates = [
            ("school_name", school),
            ("comp_title", title),
            ("school_year", year),
            ("heats_day", heats),
            ("finals_day", finals),
            ("std_score_heats", self.std_score_heats_entry.get().strip()),
            ("std_score_finals", self.std_score_finals_entry.get().strip()),
            ("record_break_heats", self.record_break_heats_entry.get().strip()),
            ("record_break_finals", self.record_break_finals_entry.get().strip()),
            ("record_even_heats", self.record_even_heats_entry.get().strip()),
            ("record_even_finals", self.record_even_finals_entry.get().strip()),
            ("bonus_participation", self.bonus_participation_entry.get().strip()),
            ("absence_penalty", self.absence_penalty_entry.get().strip()),
            ("relay_multiplier", self.relay_multiplier_entry.get().strip())
        ]
        
        try:
            cursor.executemany("""
                INSERT INTO system_settings (setting_key, setting_value) 
                VALUES (?, ?)
                ON CONFLICT(setting_key) DO UPDATE SET setting_value=excluded.setting_value
            """, updates)
            conn.commit()
            conn.close()
            
            self.master.master.update_banner()
            messagebox.showinfo("Success", "School setup parameters saved successfully!")
        except Exception as e:
            conn.close()
            messagebox.showerror("Database Error", f"Failed to save configurations.\nError: {str(e)}")


class HouseFrame(tk.Frame):
    """Module: Admin management of dynamic sports houses and standings."""
    def __init__(self, parent):
        super().__init__(parent, bg="#ffffff", padx=20, pady=20)
        tk.Label(self, text="🏢 Manage Sports Houses", font=("Arial", 14, "bold"), bg="#ffffff", fg="#2c3e50").pack(anchor="w", pady=(0, 20))
        
        workspace = tk.Frame(self, bg="#ffffff")
        workspace.pack(fill="both", expand=True)
        workspace.columnconfigure(0, weight=1)

        dept_panel = tk.LabelFrame(workspace, text=" Add New House Grouping ", font=("Arial", 11, "bold"), bg="#ffffff", fg="#2c3e50", padx=15, pady=15)
        dept_panel.grid(row=0, column=0, sticky="nsew")
        dept_panel.columnconfigure(0, weight=1)

        dept_input = tk.Frame(dept_panel, bg="#ffffff")
        dept_input.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        
        tk.Label(dept_input, text="Code (e.g. GG):", bg="#ffffff", font=("Arial", 9, "bold")).pack(side="left")
        self.code_entry = tk.Entry(dept_input, width=8, font=("Arial", 10))
        self.code_entry.pack(side="left", padx=5)

        tk.Label(dept_input, text="House Name:", bg="#ffffff", font=("Arial", 9, "bold")).pack(side="left", padx=(10, 0))
        self.dept_entry = tk.Entry(dept_input, font=("Arial", 10))
        self.dept_entry.pack(side="left", fill="x", expand=True, padx=5)
        
        tk.Button(dept_input, text="➕ Add House", bg="#2980b9", fg="white", font=("Arial", 9, "bold"), command=self.add_house, cursor="hand2").pack(side="right")

        self.dept_tree = ttk.Treeview(dept_panel, columns=("code", "name"), show="headings", height=10)
        self.dept_tree.heading("code", text="House Code")
        self.dept_tree.heading("name", text="House Name")
        self.dept_tree.column("code", width=120, anchor="center")
        self.dept_tree.column("name", width=350)
        self.dept_tree.grid(row=1, column=0, sticky="nsew", pady=(0, 10))
        
        tk.Button(dept_panel, text="❌ Delete Selected House", bg="#e74c3c", fg="white", font=("Arial", 9, "bold"), command=self.delete_house, cursor="hand2").grid(row=2, column=0, sticky="sw")

        self.on_show()
        
    def on_show(self):
        self.load_houses()

    def load_houses(self):
        for item in self.dept_tree.get_children():
            self.dept_tree.delete(item)
        conn = sqlite3.connect("sportsday.db")
        cursor = conn.cursor()
        cursor.execute("SELECT house_code, house_name FROM houses ORDER BY house_code ASC")
        for row in cursor.fetchall():
            self.dept_tree.insert("", "end", values=row)
        conn.close()

    def add_house(self):
        code = self.code_entry.get().strip().upper()
        name = self.dept_entry.get().strip()
        if not code or not name: 
            messagebox.showerror("Error", "Both House Code and Name are required.")
            return
        try:
            conn = sqlite3.connect("sportsday.db")
            cursor = conn.cursor()
            cursor.execute("INSERT INTO houses (house_code, house_name) VALUES (?, ?)", (code, name))
            cursor.execute("INSERT OR IGNORE INTO house_standings (house_code) VALUES (?)", (code,))
            conn.commit()
            conn.close()
            
            self.code_entry.delete(0, tk.END)
            self.dept_entry.delete(0, tk.END)
            self.load_houses()
            messagebox.showinfo("Success", f"House '{name}' ({code}) registered!")
        except sqlite3.IntegrityError:
            messagebox.showerror("Error", "House Code or Name already exists.")

    def delete_house(self):
        selected = self.dept_tree.selection()
        if not selected: return
        code = self.dept_tree.item(selected[0])["values"][0]
        if messagebox.askyesno("Confirm Delete", f"Remove house '{code}'? Students linked to this house will lose house tags."):
            conn = sqlite3.connect("sportsday.db")
            cursor = conn.cursor()
            cursor.execute("DELETE FROM houses WHERE house_code = ?", (code,))
            conn.commit()
            conn.close()
            self.load_houses()


class RegistrationFrame(tk.Frame):
    """Combined Module: Handles Athlete Roster listing, View/Edit popup, Search, and Bulk Imports."""
    def __init__(self, parent):
        super().__init__(parent, bg="#ffffff", padx=20, pady=20)
        tk.Label(self, text="📋 Athletes & Competitors Registration Hub", font=("Arial", 14, "bold"), bg="#ffffff", fg="#2c3e50").pack(anchor="w", pady=(0, 15))
        
        # --- Top Combined Panel: Central Controls ---
        controls_frame = tk.LabelFrame(self, text=" Roster Management Actions ", bg="#ffffff", font=("Arial", 10, "bold"), fg="#2c3e50", padx=15, pady=15)
        controls_frame.pack(fill="x", pady=(0, 15))
        
        tk.Button(
            controls_frame, text="➕ Add Athlete Natively", bg="#2980b9", fg="white", 
            font=("Arial", 10, "bold"), command=self.open_add_competitor_popup, padx=15, pady=8, cursor="hand2"
        ).pack(side="left", padx=5)

        tk.Button(
            controls_frame, text="✏️ View / Edit Selected", bg="#f39c12", fg="white", 
            font=("Arial", 10, "bold"), command=self.open_edit_competitor_popup, padx=15, pady=8, cursor="hand2"
        ).pack(side="left", padx=5)

        tk.Button(
            controls_frame, text="📂 Upload Bulk CSV File", bg="#2ecc71", fg="white", 
            font=("Arial", 10, "bold"), command=self.bulk_import, padx=15, pady=8, cursor="hand2"
        ).pack(side="left", padx=5)

        tk.Button(
            controls_frame, text="📄 Download CSV Template", bg="#7f8c8d", fg="white", 
            font=("Arial", 10, "bold"), command=self.generate_template, padx=15, pady=8, cursor="hand2"
        ).pack(side="left", padx=5)

        tk.Button(
            controls_frame, text="❌ Delete Selected", bg="#e74c3c", fg="white", 
            font=("Arial", 10, "bold"), command=self.delete_athlete, padx=15, pady=8, cursor="hand2"
        ).pack(side="right", padx=5)

        # --- Search Filter Bar Panel ---
        search_frame = tk.LabelFrame(self, text=" 🔍 Search & Filter Athlete Records ", bg="#ffffff", font=("Arial", 10, "bold"), fg="#2c3e50", padx=15, pady=10)
        search_frame.pack(fill="x", pady=(0, 15))

        tk.Label(search_frame, text="Query Text:", font=("Arial", 9, "bold"), bg="#ffffff").pack(side="left", padx=(5, 5))
        
        self.search_entry = tk.Entry(search_frame, font=("Arial", 10), width=35)
        self.search_entry.pack(side="left", padx=5)
        self.search_entry.bind("<Return>", lambda event: self.load_grid_data())

        tk.Button(
            search_frame, text="🔍 Search", bg="#2980b9", fg="white", 
            font=("Arial", 9, "bold"), command=self.load_grid_data, cursor="hand2"
        ).pack(side="left", padx=5)

        tk.Button(
            search_frame, text="🔄 Reset List", bg="#7f8c8d", fg="white", 
            font=("Arial", 9, "bold"), command=self.reset_search, cursor="hand2"
        ).pack(side="left", padx=5)

        # Split Layout Workspace
        workspace = tk.Frame(self, bg="#ffffff")
        workspace.pack(fill="both", expand=True)
        workspace.grid_columnconfigure(0, weight=2)
        workspace.grid_columnconfigure(1, weight=1)
        
        # Left Treeview Grid
        self.tree = ttk.Treeview(workspace, columns=("record_no", "student_id", "eng_name", "class", "house", "grade"), show="headings", height=8)
        self.tree.heading("record_no", text="Record No")
        self.tree.heading("student_id", text="Student ID")
        self.tree.heading("eng_name", text="English Name")
        self.tree.heading("class", text="Class")
        self.tree.heading("house", text="House Code")
        self.tree.heading("grade", text="Grade")
        
        self.tree.column("record_no", width=80, anchor="center")
        self.tree.column("student_id", width=100, anchor="center")
        self.tree.column("eng_name", width=180, anchor="w")
        self.tree.column("class", width=90, anchor="center")
        self.tree.column("house", width=90, anchor="center")
        self.tree.column("grade", width=90, anchor="center")
        self.tree.grid(row=0, column=0, sticky="nsew")
        self.tree.bind("<<TreeviewSelect>>", self.reveal_bio_details)
        
        # Right Dynamic Bio Reveal Card
        self.bio_card = tk.LabelFrame(workspace, text=" 🧬 Biological Info Profile ", bg="#f8f9fa", font=("Arial", 10, "bold"), fg="#2980b9", padx=15, pady=15)
        self.bio_card.grid(row=0, column=1, sticky="nsew", padx=(15, 0))
        
        self.bio_labels = {}
        fields = [
            ("Record No:", "record_no"), ("Student ID:", "student_id"), 
            ("English Name:", "eng_name"), ("Chinese Name:", "chi_name"),
            ("Gender:", "gender"), ("Class / No:", "class_details"),
            ("Birthday:", "birthday"), ("Height:", "height"), 
            ("Weight:", "weight"), ("House:", "house"), ("Grade:", "grade")
        ]
        font_bold = ("Arial", 9, "bold")
        for idx, (label, key) in enumerate(fields):
            tk.Label(self.bio_card, text=label, font=font_bold, bg="#f8f9fa", fg="#7f8c8d").grid(row=idx, column=0, sticky="w", pady=3)
            val_label = tk.Label(self.bio_card, text="--", font=font_bold, bg="#f8f9fa", fg="#2c3e50")
            val_label.grid(row=idx, column=1, sticky="w", padx=10, pady=3)
            self.bio_labels[key] = val_label

        self.on_show()
        
    def on_show(self):
        self.load_grid_data()

    def reset_search(self):
        """Clears search input text and reloads the full student database roster."""
        self.search_entry.delete(0, tk.END)
        self.load_grid_data()

    def load_grid_data(self):
        """Fetches student entries from local SQLite DB, filtering by query text if active."""
        for item in self.tree.get_children():
            self.tree.delete(item)
            
        search_query = self.search_entry.get().strip()
        conn = sqlite3.connect("sportsday.db")
        cursor = conn.cursor()
        
        if search_query:
            val = f"%{search_query}%"
            cursor.execute("""
                SELECT record_no, student_id, english_name, class_name, house_code, grade 
                FROM participants 
                WHERE student_id LIKE ? OR english_name LIKE ? OR chinese_name LIKE ? OR class_name LIKE ?
                ORDER BY record_no DESC
            """, (val, val, val, val))
        else:
            cursor.execute("SELECT record_no, student_id, english_name, class_name, house_code, grade FROM participants ORDER BY record_no DESC")
            
        for row in cursor.fetchall():
            display_row = tuple(("--" if val is None else val) for val in row)
            self.tree.insert("", "end", values=display_row)
        conn.close()

    def reveal_bio_details(self, event):
        selected = self.tree.selection()
        if not selected: return
        record_no = self.tree.item(selected[0])["values"][0]
        
        conn = sqlite3.connect("sportsday.db")
        cursor = conn.cursor()
        cursor.execute("""
            SELECT record_no, student_id, english_name, chinese_name, gender, class_name, class_no, birthday, height, weight, house_code, grade 
            FROM participants WHERE record_no = ?
        """, (record_no,))
        row = cursor.fetchone()
        conn.close()
        
        if row:
            self.bio_labels["record_no"].configure(text=row[0])
            self.bio_labels["student_id"].configure(text=row[1])
            self.bio_labels["eng_name"].configure(text=row[2] if row[2] else "--")
            self.bio_labels["chi_name"].configure(text=row[3] if row[3] else "--")
            self.bio_labels["gender"].configure(text=row[4] if row[4] else "--")
            
            if row[5]:
                class_txt = f"{row[5]} ({row[6]})" if row[6] else row[5]
            else:
                class_txt = "--"
            self.bio_labels["class_details"].configure(text=class_txt)
            self.bio_labels["birthday"].configure(text=row[7] if row[7] else "--")
            
            height_txt = f"{row[8]} m" if row[8] is not None else "--"
            self.bio_labels["height"].configure(text=height_txt)
            
            weight_txt = f"{row[9]} kg" if row[9] is not None else "--"
            self.bio_labels["weight"].configure(text=weight_txt)
            self.bio_labels["house"].configure(text=row[10] if row[10] else "--")
            self.bio_labels["grade"].configure(text=row[11] if row[11] else "--")

    def delete_athlete(self):
        selected = self.tree.selection()
        if not selected:
            messagebox.showwarning("Selection Missing", "Please select a competitor from the list first.")
            return
        vals = self.tree.item(selected[0])["values"]
        record_no, name = vals[0], vals[2]
        
        if messagebox.askyesno("Confirm Delete", f"Are you sure you want to remove competitor '{name}'?"):
            conn = sqlite3.connect("sportsday.db")
            cursor = conn.cursor()
            cursor.execute("DELETE FROM participants WHERE record_no = ?", (record_no,))
            conn.commit()
            conn.close()
            self.load_grid_data()
            messagebox.showinfo("Success", "Record deleted.")

    def open_add_competitor_popup(self):
        """Launches a modal popup form to add new athlete records natively."""
        self.open_competitor_dialog(is_edit=False)

    def open_edit_competitor_popup(self):
        """Launches a modal popup pre-filled with selected details to edit athlete records."""
        selected = self.tree.selection()
        if not selected:
            messagebox.showwarning("Selection Missing", "Please select a competitor from the list to view or edit.")
            return
        record_no = self.tree.item(selected[0])["values"][0]
        self.open_competitor_dialog(is_edit=True, record_no=record_no)

    def open_competitor_dialog(self, is_edit=False, record_no=None):
        """Standardized modal dialog engine used for both creating and modifying competitor profiles."""
        pop = tk.Toplevel(self)
        pop.title("Edit Competitor Details" if is_edit else "Add New Athlete Record")
        pop.geometry("540x520")
        pop.configure(bg="#ffffff")
        pop.resizable(False, False)
        pop.transient(self)
        pop.grab_set()

        # Banner Title
        tk.Label(
            pop, text="✏️ Competitor Profile Console" if is_edit else "➕ Create Competitor Profile",
            font=("Arial", 12, "bold"), bg="#2c3e50", fg="white", pady=10
        ).pack(fill="x")

        form = tk.Frame(pop, bg="#ffffff", padx=15, pady=10)
        form.pack(fill="both", expand=True)

        for i in range(2):
            form.grid_columnconfigure(i, weight=1)

        # Column Input Setup (ALL FIELDS OPTIONAL EXCEPT STUDENT ID)
        tk.Label(form, text="Student ID *", bg="#ffffff", font=("Arial", 9, "bold")).grid(row=0, column=0, sticky="w", pady=(5,0))
        entry_std_id = tk.Entry(form, font=("Arial", 10))
        entry_std_id.grid(row=1, column=0, sticky="ew", padx=(0, 5), pady=(0, 5))

        tk.Label(form, text="English Name", bg="#ffffff", font=("Arial", 9, "italic")).grid(row=0, column=1, sticky="w", pady=(5,0))
        entry_eng_name = tk.Entry(form, font=("Arial", 10))
        entry_eng_name.grid(row=1, column=1, sticky="ew", padx=(5, 0), pady=(0, 5))

        tk.Label(form, text="Chinese Name", bg="#ffffff", font=("Arial", 9, "italic")).grid(row=2, column=0, sticky="w", pady=(5,0))
        entry_chi_name = tk.Entry(form, font=("Arial", 10))
        entry_chi_name.grid(row=3, column=0, sticky="ew", padx=(0, 5), pady=(0, 5))

        tk.Label(form, text="Gender", bg="#ffffff", font=("Arial", 9, "italic")).grid(row=2, column=1, sticky="w", pady=(5,0))
        sel_gender = ttk.Combobox(form, values=("", "Male", "Female"), state="readonly", font=("Arial", 9))
        sel_gender.set("")
        sel_gender.grid(row=3, column=1, sticky="ew", padx=(5, 0), pady=(0, 5))

        tk.Label(form, text="Class", bg="#ffffff", font=("Arial", 9, "italic")).grid(row=4, column=0, sticky="w", pady=(5,0))
        entry_class = tk.Entry(form, font=("Arial", 10))
        entry_class.grid(row=5, column=0, sticky="ew", padx=(0, 5), pady=(0, 5))

        tk.Label(form, text="Class No.", bg="#ffffff", font=("Arial", 9, "italic")).grid(row=4, column=1, sticky="w", pady=(5,0))
        entry_class_no = tk.Entry(form, font=("Arial", 10))
        entry_class_no.grid(row=5, column=1, sticky="ew", padx=(5, 0), pady=(0, 5))

        tk.Label(form, text="Birthday (YYYY-MM-DD)", bg="#ffffff", font=("Arial", 9, "italic")).grid(row=6, column=0, sticky="w", pady=(5,0))
        entry_bday = tk.Entry(form, font=("Arial", 10))
        entry_bday.grid(row=7, column=0, sticky="ew", padx=(0, 5), pady=(0, 5))

        # Houses Combobox Pulling directly from DB (Plus blank optional selection)
        tk.Label(form, text="House Assigned", bg="#ffffff", font=("Arial", 9, "italic")).grid(row=6, column=1, sticky="w", pady=(5,0))
        dept_sel_frame = tk.Frame(form, bg="#ffffff")
        dept_sel_frame.grid(row=7, column=1, sticky="ew", padx=(5, 0), pady=(0, 5))
        
        sel_house = ttk.Combobox(dept_sel_frame, state="readonly", font=("Arial", 9))
        sel_house.pack(side="left", fill="x", expand=True)

        def quick_add_house_dialog():
            code = simpledialog.askstring("Quick Add House Code", "Enter unique Code (e.g. GG):", parent=pop)
            if code:
                code = code.strip().upper()
                name = simpledialog.askstring("Quick Add House Name", f"Enter Name for House Code '{code}':", parent=pop)
                if name:
                    name = name.strip()
                    try:
                        conn_q = sqlite3.connect("sportsday.db")
                        cursor_q = conn_q.cursor()
                        cursor_q.execute("INSERT INTO houses (house_code, house_name) VALUES (?, ?)", (code, name))
                        cursor_q.execute("INSERT OR IGNORE INTO house_standings (house_code) VALUES (?)", (code,))
                        conn_q.commit()
                        conn_q.close()
                        messagebox.showinfo("Success", f"House '{name}' added successfully!", parent=pop)
                        
                        refresh_houses()
                        sel_house.set(code)
                    except sqlite3.IntegrityError:
                        messagebox.showerror("Error", "House Code or Name already exists.", parent=pop)

        tk.Button(
            dept_sel_frame, text="➕", bg="#2980b9", fg="white", 
            font=("Arial", 8, "bold"), command=quick_add_house_dialog, cursor="hand2"
        ).pack(side="right", padx=(5, 0))

        tk.Label(form, text="Grade", bg="#ffffff", font=("Arial", 9, "italic")).grid(row=8, column=0, sticky="w", pady=(5,0))
        sel_grade = ttk.Combobox(form, values=("", "A-Grade", "B-Grade", "C-Grade", "Open"), state="readonly", font=("Arial", 9))
        sel_grade.set("")
        sel_grade.grid(row=9, column=0, sticky="ew", padx=(0, 5), pady=(0, 5))

        tk.Label(form, text="Height (m) - Optional", bg="#ffffff", font=("Arial", 9, "italic")).grid(row=8, column=1, sticky="w", pady=(5,0))
        entry_height = tk.Entry(form, font=("Arial", 10))
        entry_height.grid(row=9, column=1, sticky="ew", padx=(5, 0), pady=(0, 5))

        tk.Label(form, text="Weight (kg) - Optional", bg="#ffffff", font=("Arial", 9, "italic")).grid(row=10, column=0, sticky="w", pady=(5,0))
        entry_weight = tk.Entry(form, font=("Arial", 10))
        entry_weight.grid(row=11, column=0, sticky="ew", padx=(0, 5), pady=(0, 5))

        def refresh_houses():
            conn_h = sqlite3.connect("sportsday.db")
            cursor_h = conn_h.cursor()
            cursor_h.execute("SELECT house_code FROM houses ORDER BY house_code ASC")
            codes = [row[0] for row in cursor_h.fetchall()]
            conn_h.close()
            sel_house["values"] = [""] + codes
            if not sel_house.get():
                sel_house.set("")

        refresh_houses()

        # If editing, pull student values and pre-populate inputs
        if is_edit and record_no:
            conn_e = sqlite3.connect("sportsday.db")
            cursor_e = conn_e.cursor()
            cursor_e.execute("""
                SELECT student_id, english_name, chinese_name, gender, class_name, class_no, birthday, house_code, grade, height, weight 
                FROM participants WHERE record_no = ?
            """, (record_no,))
            student_data = cursor_e.fetchone()
            conn_e.close()
            
            if student_data:
                entry_std_id.insert(0, student_data[0])
                if student_data[1]: entry_eng_name.insert(0, student_data[1])
                if student_data[2]: entry_chi_name.insert(0, student_data[2])
                sel_gender.set(student_data[3] if student_data[3] else "")
                if student_data[4]: entry_class.insert(0, student_data[4])
                if student_data[5]: entry_class_no.insert(0, student_data[5])
                if student_data[6]: entry_bday.insert(0, student_data[6])
                sel_house.set(student_data[7] if student_data[7] else "")
                sel_grade.set(student_data[8] if student_data[8] else "")
                if student_data[9] is not None: entry_height.insert(0, str(student_data[9]))
                if student_data[10] is not None: entry_weight.insert(0, str(student_data[10]))

        # Click save logic
        def save_record():
            std_id = entry_std_id.get().strip()
            eng_name = entry_eng_name.get().strip() or None
            chi_name = entry_chi_name.get().strip() or None
            gender = sel_gender.get() or None
            class_name = entry_class.get().strip() or None
            class_no = entry_class_no.get().strip() or None
            bday = entry_bday.get().strip() or None
            house_code = sel_house.get() or None
            grade = sel_grade.get() or None
            
            height_str = entry_height.get().strip()
            weight_str = entry_weight.get().strip()
            
            height = None
            weight = None
            
            if height_str:
                try: height = float(height_str)
                except ValueError:
                    messagebox.showerror("Error", "Height must be a valid number.", parent=pop)
                    return
                    
            if weight_str:
                try: weight = float(weight_str)
                except ValueError:
                    messagebox.showerror("Error", "Weight must be a valid number.", parent=pop)
                    return

            if not std_id:
                messagebox.showerror("Error", "Required fields (*) cannot be left empty.", parent=pop)
                return

            conn_s = sqlite3.connect("sportsday.db")
            cursor_s = conn_s.cursor()
            
            try:
                if is_edit:
                    cursor_s.execute("""
                        UPDATE participants 
                        SET student_id=?, english_name=?, chinese_name=?, gender=?, class_name=?, class_no=?, birthday=?, house_code=?, grade=?, height=?, weight=?
                        WHERE record_no = ?
                    """, (std_id, eng_name, chi_name, gender, class_name, class_no, bday, house_code, grade, height, weight, record_no))
                else:
                    cursor_s.execute("""
                        INSERT INTO participants (student_id, english_name, chinese_name, gender, class_name, class_no, birthday, house_code, grade, height, weight)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, (std_id, eng_name, chi_name, gender, class_name, class_no, bday, house_code, grade, height, weight))
                
                conn_s.commit()
                conn_s.close()
                
                messagebox.showinfo("Success", "Competitor profile saved successfully!", parent=pop)
                pop.destroy()
                self.load_grid_data()
            except sqlite3.IntegrityError:
                conn_s.close()
                messagebox.showerror("Error", "This Student ID is already registered to another competitor.", parent=pop)

        # Control Panel Buttons
        bottom_frame = tk.Frame(pop, bg="#ffffff", pady=10)
        bottom_frame.pack(fill="x", side="bottom")

        tk.Button(
            bottom_frame, text="💾 Save Changes" if is_edit else "💾 Save Athlete Record", bg="#27ae60", fg="white", 
            font=("Arial", 10, "bold"), command=save_record, padx=20, pady=5, cursor="hand2"
        ).pack(side="right", padx=15)

        tk.Button(
            bottom_frame, text="❌ Cancel", bg="#7f8c8d", fg="white", 
            font=("Arial", 10, "bold"), command=pop.destroy, padx=20, pady=5, cursor="hand2"
        ).pack(side="right", padx=5)

    def generate_template(self):
        """Pops open a Windows Save-As window so the template can be written anywhere on the hard drive safely."""
        default_filename = "sportsday_athletes_template.csv"
        filepath = filedialog.asksaveasfilename(
            title="Save CSV Template",
            initialfile=default_filename,
            defaultextension=".csv",
            filetypes=[("CSV Files", "*.csv"), ("All Files", "*.*")]
        )
        if not filepath:
            return

        try:
            headers = ["Student ID", "English Name", "Chinese Name", "Gender", "Class", "Class No", "Birthday", "Height(m)", "Weight(kg)", "House Code", "Grade"]
            samples = [
                ["ST-101", "Alice Smith", "施艾麗", "Female", "Class 1A", "05", "2006-05-12", "1.65", "54.5", "RR", "A-Grade"],
                ["ST-102", "Bob Jones", "", "", "", "", "", "", "", "BB", ""]
            ]
            # Write with utf-8-sig so Excel handles Chinese names properly
            with open(filepath, mode="w", newline="", encoding="utf-8-sig") as file:
                writer = csv.writer(file)
                writer.writerow(headers)
                writer.writerows(samples)
            messagebox.showinfo("Success", f"Template CSV saved successfully to:\n{filepath}")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to generate template.\nError: {str(e)}")

    def bulk_import(self):
        """Robust CSV bulk importer: Validates Student ID and bypasses other optional empty columns."""
        filepath = filedialog.askopenfilename(title="Open Athletes CSV File", filetypes=[("CSV Files", "*.csv"), ("All Files", "*.*")])
        if not filepath: return

        try:
            conn = sqlite3.connect("sportsday.db")
            cursor = conn.cursor()
            
            cursor.execute("SELECT house_code FROM houses")
            valid_houses = {row[0] for row in cursor.fetchall()}
            
            with open(filepath, mode="r", encoding="utf-8-sig") as file:
                reader = csv.reader(file)
                headers = next(reader, None)
                success, errors = 0, []
                
                for idx, row in enumerate(reader, start=2):
                    if not row or len(row) < 1:
                        errors.append(f"Row {idx}: Empty row.")
                        continue
                        
                    # Automatically pad columns with blank strings to prevent IndexError crashes
                    while len(row) < 11:
                        row.append("")
                        
                    std_id = row[0].strip()
                    eng_name = row[1].strip() or None
                    chi_name = row[2].strip() or None
                    gender = row[3].strip() or None
                    class_name = row[4].strip() or None
                    class_no = row[5].strip() or None
                    bday = row[6].strip() or None
                    height_str = row[7].strip()
                    weight_str = row[8].strip()
                    house_code = row[9].strip().upper() or None
                    grade = row[10].strip() or None
                    
                    if not std_id:
                        errors.append(f"Row {idx}: Student ID is required and cannot be blank.")
                        continue
                        
                    if house_code and house_code not in valid_houses:
                        errors.append(f"Row {idx}: House Code '{house_code}' is not registered.")
                        continue
                        
                    height, weight = None, None
                    
                    if height_str:
                        try: height = float(height_str)
                        except ValueError:
                            errors.append(f"Row {idx}: Height '{height_str}' is not a valid decimal.")
                            continue
                            
                    if weight_str:
                        try: weight = float(weight_str)
                        except ValueError:
                            errors.append(f"Row {idx}: Weight '{weight_str}' is not a valid decimal.")
                            continue
                        
                    try:
                        cursor.execute("""
                            INSERT INTO participants (student_id, english_name, chinese_name, gender, class_name, class_no, birthday, height, weight, house_code, grade)
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """, (std_id, eng_name, chi_name, gender, class_name, class_no, bday, height, weight, house_code, grade))
                        success += 1
                    except sqlite3.IntegrityError:
                        errors.append(f"Row {idx}: Student ID '{std_id}' already registered.")
                        
            conn.commit()
            conn.close()
            
            self.load_grid_data()
            
            report = f"Bulk Upload Complete!\n\nSuccessfully Imported: {success} athletes."
            if errors:
                report += f"\nSkipped Rows: {len(errors)}\n\nFirst Errors:\n" + "\n".join(errors[:3])
                messagebox.showwarning("Finished with Alerts", report)
            else:
                messagebox.showinfo("Success", report)
        except Exception as e:
            messagebox.showerror("Error", f"Failed to parse CSV.\nError: {str(e)}")


class EventFrame(tk.Frame):
    def __init__(self, parent):
        super().__init__(parent, bg="#ffffff", padx=20, pady=20)
        tk.Label(self, text="🏅 Configure Competitive Events", font=("Arial", 14, "bold"), bg="#ffffff", fg="#2c3e50").pack(anchor="w", pady=(0, 15))
        
        form_frame = tk.LabelFrame(self, text=" Create New Sports Event ", bg="#ffffff", font=("Arial", 10, "bold"), padx=10, pady=10)
        form_frame.pack(fill="x", pady=(0, 15))
        
        for i in range(4): form_frame.grid_columnconfigure(i, weight=1)
            
        tk.Label(form_frame, text="Event Name:", bg="#ffffff", font=("Arial", 9, "bold")).grid(row=0, column=0, sticky="w", padx=5)
        self.event_name = tk.Entry(form_frame)
        self.event_name.grid(row=1, column=0, padx=5, pady=5, sticky="ew")
        
        tk.Label(form_frame, text="Event Code:", bg="#ffffff", font=("Arial", 9, "bold")).grid(row=0, column=1, sticky="w", padx=5)
        self.event_code = tk.Entry(form_frame)
        self.event_code.grid(row=1, column=1, padx=5, pady=5, sticky="ew")
        
        tk.Label(form_frame, text="Grade Division:", bg="#ffffff", font=("Arial", 9, "bold")).grid(row=0, column=2, sticky="w", padx=5)
        self.grade_select = ttk.Combobox(form_frame, values=("A-Grade", "B-Grade", "C-Grade", "Open"), state="readonly")
        self.grade_select.set("A-Grade")
        self.grade_select.grid(row=1, column=2, padx=5, pady=5, sticky="ew")
        
        tk.Label(form_frame, text="Event Sex Limit:", bg="#ffffff", font=("Arial", 9, "bold")).grid(row=0, column=3, sticky="w", padx=5)
        self.sex_select = ttk.Combobox(form_frame, values=("Male", "Female", "Mixed"), state="readonly")
        self.sex_select.set("Male")
        self.sex_select.grid(row=1, column=3, padx=5, pady=5, sticky="ew")
        
        tk.Button(form_frame, text="➕ Add Event", bg="#2980b9", fg="white", font=("Arial", 9, "bold"), command=self.save_event, padx=15, pady=3, cursor="hand2").grid(row=2, column=3, pady=10, padx=5, sticky="ew")
        
        columns = ("id", "name", "code", "grade", "sex")
        self.tree = ttk.Treeview(self, columns=columns, show="headings", height=10)
        self.tree.heading("id", text="ID")
        self.tree.heading("name", text="Event Name")
        self.tree.heading("code", text="Event Code")
        self.tree.heading("grade", text="Grade")
        self.tree.heading("sex", text="Category Gender")
        for col in columns: self.tree.column(col, anchor="center")
        self.tree.pack(fill="both", expand=True)
        self.on_show()
        
    def on_show(self):
        for item in self.tree.get_children(): self.tree.delete(item)
        conn = sqlite3.connect("sportsday.db")
        cursor = conn.cursor()
        cursor.execute("SELECT id, event_name, event_code, grade, event_sex FROM events ORDER BY id DESC")
        for row in cursor.fetchall(): self.tree.insert("", "end", values=row)
        conn.close()

    def save_event(self):
        name, code, grade, sex = self.event_name.get().strip(), self.event_code.get().strip(), self.grade_select.get(), self.sex_select.get()
        if not name or not code:
            messagebox.showerror("Error", "Event Name and Code are mandatory fields.")
            return
        try:
            conn = sqlite3.connect("sportsday.db")
            cursor = conn.cursor()
            cursor.execute("INSERT INTO events (event_name, event_code, grade, event_sex) VALUES (?, ?, ?, ?)", (name, code, grade, sex))
            conn.commit()
            conn.close()
            self.event_name.delete(0, tk.END)
            self.event_code.delete(0, tk.END)
            self.on_show()
            messagebox.showinfo("Success", f"Event '{name}' created!")
        except sqlite3.IntegrityError:
            messagebox.showerror("Error", "Event Code already exists!")


class TeamManagementFrame(tk.Frame):
    def __init__(self, parent):
        super().__init__(parent, bg="#ffffff", padx=20, pady=20)
        tk.Label(self, text="👥 Team & Cooperative Group Manager", font=("Arial", 14, "bold"), bg="#ffffff", fg="#2c3e50").pack(anchor="w", pady=(0, 15))
        
        workspace = tk.Frame(self, bg="#ffffff")
        workspace.pack(fill="both", expand=True)
        workspace.grid_columnconfigure(0, weight=1)
        workspace.grid_columnconfigure(1, weight=1)
        
        left_panel = tk.LabelFrame(workspace, text=" Step 1: Create Group Profile ", bg="#ffffff", font=("Arial", 10, "bold"), padx=10, pady=10)
        left_panel.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        
        tk.Label(left_panel, text="Group/Team Name:", bg="#ffffff", font=("Arial", 9, "bold")).pack(anchor="w", pady=(5, 0))
        self.team_name_entry = tk.Entry(left_panel)
        self.team_name_entry.pack(fill="x", pady=5)
        
        tk.Label(left_panel, text="Associate to Event:", bg="#ffffff", font=("Arial", 9, "bold")).pack(anchor="w", pady=(5, 0))
        self.event_select = ttk.Combobox(left_panel, state="readonly")
        self.event_select.pack(fill="x", pady=5)
        
        tk.Button(left_panel, text="➕ Create Group Profile", bg="#2980b9", fg="white", font=("Arial", 9, "bold"), command=self.create_group, pady=5, cursor="hand2").pack(fill="x", pady=10)
        
        self.teams_tree = ttk.Treeview(left_panel, columns=("id", "name", "event"), show="headings", height=8)
        self.teams_tree.heading("id", text="ID")
        self.teams_tree.heading("name", text="Group Name")
        self.teams_tree.heading("event", text="Target Event")
        self.teams_tree.column("id", width=50, anchor="center")
        self.teams_tree.pack(fill="both", expand=True, pady=10)
        self.teams_tree.bind("<<TreeviewSelect>>", self.load_group_members)
        
        right_panel = tk.LabelFrame(workspace, text=" Step 2: Assign Competitors ", bg="#ffffff", font=("Arial", 10, "bold"), padx=10, pady=10)
        right_panel.grid(row=0, column=1, sticky="nsew", padx=(10, 0))
        
        tk.Label(right_panel, text="Select Athlete:", bg="#ffffff", font=("Arial", 9, "bold")).pack(anchor="w", pady=(5, 0))
        self.athlete_select = ttk.Combobox(right_panel, state="readonly")
        self.athlete_select.pack(fill="x", pady=5)
        
        tk.Button(right_panel, text="📥 Assign to Group Roster", bg="#27ae60", fg="white", font=("Arial", 9, "bold"), command=self.assign_to_group, pady=5, cursor="hand2").pack(fill="x", pady=10)
        
        self.members_tree = ttk.Treeview(right_panel, columns=("record_no", "name", "house"), show="headings", height=8)
        self.members_tree.heading("record_no", text="Record No")
        self.members_tree.heading("name", text="Member Name")
        self.members_tree.heading("house", text="House")
        self.members_tree.column("record_no", width=80, anchor="center")
        self.members_tree.pack(fill="both", expand=True)

        self.on_show()
        
    def on_show(self):
        conn = sqlite3.connect("sportsday.db")
        cursor = conn.cursor()
        
        cursor.execute("SELECT id, event_name, event_code FROM events")
        events = [f"{row[0]} | {row[1]} - {row[2]}" for row in cursor.fetchall()]
        self.event_select["values"] = events
        if events: self.event_select.set(events[0])
            
        cursor.execute("SELECT record_no, english_name, class_name FROM participants")
        athletes = [f"{row[0]} | {row[1]} ({row[2]})" for row in cursor.fetchall()]
        self.athlete_select["values"] = athletes
        if athletes: self.athlete_select.set(athletes[0])
            
        conn.close()
        self.load_teams_grid()

    def load_teams_grid(self):
        for item in self.teams_tree.get_children(): self.teams_tree.delete(item)
        conn = sqlite3.connect("sportsday.db")
        cursor = conn.cursor()
        cursor.execute("""
            SELECT t.id, t.team_name, e.event_name 
            FROM teams t 
            JOIN events e ON t.event_id = e.id 
            ORDER BY t.id DESC
        """)
        for row in cursor.fetchall(): self.teams_tree.insert("", "end", values=row)
        conn.close()

    def create_group(self):
        team_name, event_raw = self.team_name_entry.get().strip(), self.event_select.get()
        if not team_name or not event_raw:
            messagebox.showerror("Error", "Missing Fields.")
            return
            
        event_id = int(event_raw.split(" | ")[0])
        conn = sqlite3.connect("sportsday.db")
        cursor = conn.cursor()
        cursor.execute("INSERT INTO teams (team_name, event_id) VALUES (?, ?)", (team_name, event_id))
        conn.commit()
        conn.close()
        
        self.team_name_entry.delete(0, tk.END)
        self.load_teams_grid()

    def load_group_members(self, event):
        selected = self.teams_tree.selection()
        if not selected: return
        team_id = self.teams_tree.item(selected[0])["values"][0]
        
        for item in self.members_tree.get_children(): self.members_tree.delete(item)
        conn = sqlite3.connect("sportsday.db")
        cursor = conn.cursor()
        cursor.execute("""
            SELECT p.record_no, p.english_name, p.house_code 
            FROM participants p 
            JOIN team_members tm ON p.record_no = tm.participant_id 
            WHERE tm.team_id = ?
        """, (team_id,))
        for row in cursor.fetchall(): self.members_tree.insert("", "end", values=row)
        conn.close()

    def assign_to_group(self):
        selected_team = self.teams_tree.selection()
        if not selected_team: return
        team_id = self.teams_tree.item(selected_team[0])["values"][0]
        athlete_raw = self.athlete_select.get()
        if not athlete_raw: return
        athlete_id = int(athlete_raw.split(" | ")[0])
        
        try:
            conn = sqlite3.connect("sportsday.db")
            cursor = conn.cursor()
            cursor.execute("INSERT INTO team_members (team_id, participant_id) VALUES (?, ?)", (team_id, athlete_id))
            conn.commit()
            conn.close()
            self.load_group_members(None)
        except sqlite3.IntegrityError:
            messagebox.showerror("Error", "Already assigned to this group!")


class ReportsFrame(tk.Frame):
    """Module: Admin dynamic report dashboard to filter competitor demographics & biological constants."""
    def __init__(self, parent):
        super().__init__(parent, bg="#ffffff", padx=20, pady=20)
        tk.Label(self, text="📊 Dynamic Report Generator & Exporter", font=("Arial", 14, "bold"), bg="#ffffff", fg="#2c3e50").pack(anchor="w", pady=(0, 15))

        filter_panel = tk.LabelFrame(self, text=" Dynamic Factor Configurations ", bg="#ffffff", font=("Arial", 10, "bold"), padx=15, pady=10)
        filter_panel.pack(fill="x", pady=(0, 15))

        for i in range(4): filter_panel.grid_columnconfigure(i, weight=1)

        tk.Label(filter_panel, text="House Filter:", bg="#ffffff", font=("Arial", 9)).grid(row=0, column=0, sticky="w")
        self.dept_select = ttk.Combobox(filter_panel, state="readonly")
        self.dept_select.grid(row=1, column=0, padx=5, pady=5, sticky="ew")

        tk.Label(filter_panel, text="Gender Filter:", bg="#ffffff", font=("Arial", 9)).grid(row=0, column=1, sticky="w")
        self.gender_var = tk.StringVar(value="All")
        self.gender_select = ttk.Combobox(filter_panel, textvariable=self.gender_var, state="readonly")
        self.gender_select['values'] = ("All", "Male", "Female")
        self.gender_select.grid(row=1, column=1, padx=5, pady=5, sticky="ew")

        tk.Label(filter_panel, text="Grade Filter:", bg="#ffffff", font=("Arial", 9)).grid(row=0, column=2, sticky="w")
        self.house_var = tk.StringVar(value="All")
        self.house_select = ttk.Combobox(filter_panel, textvariable=self.house_var, state="readonly")
        self.house_select['values'] = ("All", "A-Grade", "B-Grade", "C-Grade", "Open")
        self.house_select.grid(row=1, column=2, padx=5, pady=5, sticky="ew")

        tk.Label(filter_panel, text="Group Results By:", bg="#ffffff", font=("Arial", 9, "bold"), fg="#2980b9").grid(row=0, column=3, sticky="w")
        self.group_var = tk.StringVar(value="None (Individual List)")
        self.group_select = ttk.Combobox(filter_panel, textvariable=self.group_var, state="readonly")
        self.group_select['values'] = ("None (Individual List)", "House Code", "Grade", "Gender")
        self.group_select.grid(row=1, column=3, padx=5, pady=5, sticky="ew")

        self.tree = ttk.Treeview(self, show="headings", height=10)
        self.tree.pack(fill="both", expand=True)

        btn_frame = tk.Frame(self, bg="#ffffff")
        btn_frame.pack(fill="x", pady=(15, 0))
        tk.Button(btn_frame, text="🔍 Generate Custom Table", bg="#2980b9", fg="white", font=("Arial", 10, "bold"), command=self.run_report, padx=15, pady=6, cursor="hand2").pack(side="left", padx=5)
        tk.Button(btn_frame, text="💾 Export to CSV (Desktop)", bg="#27ae60", fg="white", font=("Arial", 10, "bold"), command=self.export_csv, padx=15, pady=6, cursor="hand2").pack(side="left", padx=5)

        self.current_headers, self.current_rows = [], []
        self.on_show()

    def on_show(self):
        conn = sqlite3.connect("sportsday.db")
        cursor = conn.cursor()
        
        cursor.execute("SELECT house_code FROM houses ORDER BY house_code ASC")
        depts = ["All"] + [row[0] for row in cursor.fetchall()]
        self.dept_select["values"] = depts
        self.dept_select.set("All")
        
        conn.close()
        self.run_report()

    def run_report(self):
        house_filter, gender, grade, group = self.dept_select.get(), self.gender_var.get(), self.house_var.get(), self.group_var.get()
        conn = sqlite3.connect("sportsday.db")
        cursor = conn.cursor()

        if group == "None (Individual List)":
            self.current_headers = ("Record No", "Student ID", "English Name", "Chinese Name", "Gender", "Class", "Class No", "Birthday", "House Code", "Grade", "Points")
            query = "SELECT record_no, student_id, english_name, chinese_name, gender, class_name, class_no, birthday, house_code, grade, points_earned FROM participants WHERE 1=1"
            params = []
            if house_filter != "All": query += " AND house_code = ?"; params.append(house_filter)
            if gender != "All": query += " AND gender = ?"; params.append(gender)
            if grade != "All": query += " AND grade = ?"; params.append(grade)
            query += " ORDER BY points_earned DESC"
        else:
            col_mapping = {"House Code": "house_code", "Grade": "grade", "Gender": "gender"}
            col = col_mapping[group]
            self.current_headers = (f"{group} Category", "Total Participants", "Total Score Points", "Average Points")
            query = f"SELECT {col}, COUNT(record_no), SUM(points_earned), ROUND(AVG(points_earned),1) FROM participants WHERE 1=1"
            params = []
            if house_filter != "All": query += " AND house_code = ?"; params.append(house_filter)
            if gender != "All": query += " AND gender = ?"; params.append(gender)
            if grade != "All": query += " AND grade = ?"; params.append(grade)
            query += f" GROUP BY {col} ORDER BY SUM(points_earned) DESC"

        cursor.execute(query, params)
        self.current_rows = cursor.fetchall()
        conn.close()

        self.tree["columns"] = self.current_headers
        for c in self.current_headers:
            self.tree.heading(c, text=c, anchor="center")
            self.tree.column(c, anchor="center", width=110)

        for item in self.tree.get_children(): self.tree.delete(item)
        for r in self.current_rows:
            display_row = tuple(("--" if val is None else val) for val in r)
            self.tree.insert("", "end", values=display_row)

    def export_csv(self):
        if not self.current_rows: return
        try:
            desktop = os.path.join(os.path.expanduser("~"), "Desktop")
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filepath = os.path.join(desktop, f"Sportsday_Report_{timestamp}.csv")
            with open(filepath, mode="w", newline="", encoding="utf-8") as file:
                writer = csv.writer(file)
                writer.writerow(self.current_headers)
                csv_rows = [tuple(("" if val is None else val) for val in r) for r in self.current_rows]
                writer.writerows(csv_rows)
            messagebox.showinfo("Export Successful", f"Saved to Desktop!")
        except Exception as e:
            messagebox.showerror("Export Failed", str(e))


# ==========================================
# --- 3. MAIN WINDOW NAVIGATION CONTROLLER ---
# ==========================================

class DashboardApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("College Sportsday Management Suite")
        self.geometry("1200x720")
        self.minsize(1050, 650)
        self.configure(bg="#f5f6fa")

        # Top Dynamic Banner Layout
        self.header = tk.Frame(self, bg="#2c3e50", height=80)
        self.header.pack(fill="x", side="top")
        self.header.pack_propagate(False)
        
        self.banner_title_lbl = tk.Label(self.header, text="🏆 COLLEGE SPORTSDAY SYSTEM", font=("Arial", 14, "bold"), fg="white", bg="#2c3e50")
        self.banner_title_lbl.pack(side="left", padx=20, pady=(15, 5))
        
        self.banner_meta_lbl = tk.Label(self.header, text="School: -- | Heats: -- | Finals: --", font=("Arial", 9, "italic"), fg="#bdc3c7", bg="#2c3e50")
        self.banner_meta_lbl.pack(side="left", padx=20, pady=(35, 5))

        sep = tk.Frame(self, bg="#1abc9c", height=3)
        sep.pack(fill="x", side="top")

        self.sidebar = tk.Frame(self, bg="#34495e", width=240)
        self.sidebar.pack(fill="y", side="left")
        self.sidebar.pack_propagate(False)

        self.content_area = tk.Frame(self, bg="#f5f6fa")
        self.content_area.pack(fill="both", expand=True, side="right")

        self.frames = {}
        for F in (RegistrationFrame, TeamManagementFrame, EventFrame, HouseFrame, ReportsFrame, SchoolInfoSetupFrame):
            frame_name = F.__name__
            self.frames[frame_name] = F(parent=self.content_area)

        self.setup_sidebar_nav()
        self.update_banner()
        self.show_frame("RegistrationFrame")

    def update_banner(self):
        """Updates main application banner metadata with settings from SQLite database."""
        try:
            conn = sqlite3.connect("sportsday.db")
            cursor = conn.cursor()
            cursor.execute("SELECT setting_key, setting_value FROM system_settings")
            settings = dict(cursor.fetchall())
            conn.close()
            
            school = settings.get("school_name", "Grand Horizon School")
            title = settings.get("comp_title", "Annual Fall Sports Meet")
            year = settings.get("school_year", "2026/2027")
            heats = settings.get("heats_day", "--")
            finals = settings.get("finals_day", "--")
            
            self.banner_title_lbl.configure(text=f"🏆 {title.upper()} ({year})")
            self.banner_meta_lbl.configure(text=f"School: {school}  |  🔥 Heats: {heats}  |  🏁 Finals: {finals}")
        except Exception as e:
            print("Banner reload failed:", e)

    def setup_sidebar_nav(self):
        tk.Label(self.sidebar, text="📌 ATHLETE REGISTRATION", font=("Arial", 8, "bold"), bg="#34495e", fg="#95a5a6").pack(anchor="w", padx=15, pady=(20, 5))

        nav_buttons = [
            ("👥 Athlete Registration", "RegistrationFrame"),
            ("👥 Manage Team Groups", "TeamManagementFrame"),
            ("🏅 Configure Events", "EventFrame"),
            ("🏢 Manage Houses", "HouseFrame"),
            ("📊 Dynamic Reports", "ReportsFrame"),
            ("⚙️ School Info Setup", "SchoolInfoSetupFrame")
        ]

        self.btn_widgets = {}
        for label, target_frame in nav_buttons:
            if label == "🏅 Configure Events":
                tk.Label(self.sidebar, text="⚙️ SYSTEM ADMINISTRATION", font=("Arial", 8, "bold"), bg="#34495e", fg="#95a5a6").pack(anchor="w", padx=15, pady=(15, 5))

            btn = tk.Button(
                self.sidebar, text=label, font=("Arial", 9, "bold"),
                bg="#2c3e50", fg="white", activebackground="#1abc9c", activeforeground="white",
                bd=0, anchor="w", padx=20, pady=10, cursor="hand2",
                command=lambda t=target_frame: self.show_frame(t)
            )
            btn.pack(fill="x", padx=5, pady=2)
            self.btn_widgets[target_frame] = btn

    def show_frame(self, target_frame_name):
        for frame in self.frames.values(): frame.pack_forget()

        frame = self.frames[target_frame_name]
        frame.pack(fill="both", expand=True)

        if hasattr(frame, "on_show"): frame.on_show()

        for name, btn in self.btn_widgets.items():
            btn.configure(bg="#1abc9c" if name == target_frame_name else "#2c3e50", fg="white")


# --- 4. RUNTIME SYSTEM START ---
if __name__ == "__main__":
    init_database()
    app = DashboardApp()
    app.mainloop()
