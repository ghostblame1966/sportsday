"""
Main MainWindow Dashboard Console
Path: src/views/main_window.py
Sports Day Game Management System
"""

import tkinter as tk
import sqlite3
from src.database.connection import get_connection

# Import Views Modules
from src.views.dashboard_view import DashboardFrame
from src.views.registration_view import RegistrationFrame
from src.views.team_view import TeamManagementFrame
from src.views.event_view import EventFrame
from src.views.house_view import HouseFrame
from src.views.reports_view import ReportsFrame
from src.views.school_setup_view import SchoolInfoSetupFrame
from src.views.scoreboard import ScoreboardFrame
from src.views.scorer_input import ScorerInputFrame
from src.views.dynamic_analysis_view import DynamicAnalysisFrame
from src.views.records_standards_view import RecordHoldersStandardsFrame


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

        # Create and Register all View Frames inside dictionary
        self.frames = {}
        for F in (DashboardFrame, RegistrationFrame, TeamManagementFrame, EventFrame, HouseFrame, ReportsFrame, SchoolInfoSetupFrame, ScoreboardFrame, ScorerInputFrame, DynamicAnalysisFrame, RecordHoldersStandardsFrame):
            frame_name = F.__name__
            self.frames[frame_name] = F(self.content_area)

        self.setup_sidebar_nav()
        self.update_banner()
        self.show_frame("DashboardFrame")

    def update_banner(self):
        """Updates main application banner metadata with settings from SQLite database."""
        try:
            conn = get_connection()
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
        nav_buttons = [
            ("📊 System Dashboard", "DashboardFrame"),
            ("⚙️ School Info Setup", "SchoolInfoSetupFrame"),
            ("👥 Athlete Registration", "RegistrationFrame"),
            ("🏢 Manage Houses", "HouseFrame"),
            ("👥 Manage Team Groups", "TeamManagementFrame"),
            ("✍️ Scorer Point Logger", "ScorerInputFrame"),
            ("🏅 Records & Standards", "RecordHoldersStandardsFrame"),
            ("🏅 Events Management", "EventFrame"),
            ("📈 Performance Analytics", "DynamicAnalysisFrame"),
            ("🏆 Live Scoreboard", "ScoreboardFrame"),
            ("📊 Dynamic Reports", "ReportsFrame")
        ]
        
        self.btn_widgets = {}
        for label, target_frame in nav_buttons:
            if label == "👥 Athlete Registration":
                tk.Label(self.sidebar, text="📌 ATHLETE & HOUSE REGISTRATION", font=("Arial", 8, "bold"), bg="#34495e", fg="#95a5a6").pack(anchor="w", padx=15, pady=(15, 5))

            if label == "🏅 Records & Standards":
                tk.Label(self.sidebar, text="⚙️ SYSTEM ADMINISTRATION", font=("Arial", 8, "bold"), bg="#34495e", fg="#95a5a6").pack(anchor="w", padx=15, pady=(15, 5))

            if label == "📈 Performance Analytics":
                 tk.Label(self.sidebar, text="🏆 REPORT & ANALYSIS", font=("Arial", 8, "bold"), bg="#34495e", fg="#95a5a6").pack(anchor="w", padx=15, pady=(15, 5))

            btn = tk.Button(
                self.sidebar, text=label, font=("Arial", 9, "bold"),
                bg="#2c3e50", fg="white", activebackground="#1abc9c", activeforeground="white",
                bd=0, anchor="w", padx=20, pady=10, cursor="hand2",
                command=lambda t=target_frame: self.show_frame(t)
            )
            btn.pack(fill="x", padx=5, pady=2)
            self.btn_widgets[target_frame] = btn

    def show_frame(self, target_frame_name):
        for frame in self.frames.values(): 
            frame.pack_forget()
            
        frame = self.frames[target_frame_name]
        frame.pack(fill="both", expand=True)
        if hasattr(frame, "on_show"): 
            frame.on_show()
            
        for name, btn in self.btn_widgets.items():
            btn.configure(bg="#1abc9c" if name == target_frame_name else "#2c3e50", fg="white")


if __name__ == "__main__":
    app = DashboardApp()
    app.mainloop()
