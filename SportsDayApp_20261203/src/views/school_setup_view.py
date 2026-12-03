"""
School Information Setup & FoxPro Parallel Run Sync View
Path: src/views/school_setup_view.py
Sports Day Game Management System
Christian Alliance Cheng Wing Gee College
"""

import tkinter as tk
from tkinter import messagebox, ttk, filedialog
import sqlite3
from src.database.connection import get_connection
from src.database.sync_foxpro import sync_from_foxpro


class SchoolInfoSetupFrame(tk.Frame):
    """Module: Admin management of school details, scoring rules, and legacy FoxPro synchronization."""

    def __init__(self, parent):
        super().__init__(parent, bg="#ffffff", padx=10, pady=10)

        # Scrollable UI Frame via native canvas integration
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

        # PANEL 4: PARALLEL RUN FOXPRO SYNC
        f4 = tk.LabelFrame(
            self.scroll_frame, text=" 🔄 Parallel Run - Foxpro Sync Console ", 
            font=("Arial", 10, "bold"), bg="#ffffff", fg="#2980b9", padx=15, pady=10
        )
        f4.pack(fill="x", pady=10)
        f4.columnconfigure(0, weight=1)

        tk.Label(
            f4,
            text="Run in parallel with your legacy FoxPro Sports Competition System.\n"
                 "Select the folder containing your legacy *.DBF files (STUDENT, SYSCODES, SYSHOUSE, PRGMHEAT, LANEHEAT, etc.)\n"
                 "to synchronize all houses, athletes, events, event scheduling, and lane allocations directly into SQLite.",
            bg="#ffffff", font=("Arial", 8, "italic"), justify="left", fg="#7f8c8d"
        ).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 10))

        def execute_foxpro_sync():
            foxpro_dir = filedialog.askdirectory(title="Select Folder Containing FoxPro *.DBF Files")
            if not foxpro_dir:
                return

            success, message = sync_from_foxpro(foxpro_dir)
            if success:
                messagebox.showinfo("Sync Success", f"FoxPro Data Sync Completed Successfully!\n\n{message}")
                if hasattr(self, "master") and hasattr(self.master, "master") and hasattr(self.master.master, "update_banner"):
                    self.master.master.update_banner()
            else:
                messagebox.showerror("Sync Failed", f"Synchronization could not complete.\n\nError: {message}")

        tk.Button(
            f4, text="🔄 Select DBF Folder & Run Full Sync", bg="#2980b9", fg="white",
            font=("Arial", 9, "bold"), command=execute_foxpro_sync, cursor="hand2", padx=15, pady=6
        ).grid(row=1, column=0, sticky="w", pady=5)

        # SAVE CONFIGURATIONS ACTIONS BUTTON
        tk.Button(
            self.scroll_frame, text="💾 Save Configurations", bg="#27ae60", fg="white", 
            font=("Arial", 10, "bold"), command=self.save_settings, padx=15, pady=8, cursor="hand2"
        ).pack(anchor="w", pady=20)

        self.on_show()

    def on_show(self):
        try:
            conn = get_connection()
            cursor = conn.cursor()
            cursor.execute("SELECT setting_key, setting_value FROM system_settings")
            settings = dict(cursor.fetchall())
            conn.close()
        except Exception:
            settings = {}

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

        conn = get_connection()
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

            if hasattr(self, "master") and hasattr(self.master, "master") and hasattr(self.master.master, "update_banner"):
                self.master.master.update_banner()
            messagebox.showinfo("Success", "School setup parameters saved successfully!")
        except Exception as e:
            conn.close()
            messagebox.showerror("Database Error", f"Failed to save configurations.\nError: {str(e)}")


3.