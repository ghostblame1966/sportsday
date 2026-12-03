import tkinter as tk
from tkinter import ttk
from src.database.connection import get_connection
from src.views.scheduling.print_preview import open_print_preview_dialog

class ChampionshipsReportWindow(tk.Toplevel):
    def __init__(self, parent, day_type):
        super().__init__(parent)
        self.day_type = day_type

        self.title(f"{self.day_type} Day Championships Report Console")
        self.geometry("1100x680")
        self.configure(bg="#ffffff")
        self.grab_set()

        tk.Label(self, text=f"{self.day_type} Day Championships Multi-Category Standings", font=("Arial", 11, "bold"), bg="#8e44ad", fg="white", pady=8).pack(fill="x")

        tab_parent = ttk.Notebook(self)
        tab_parent.pack(fill="both", expand=True, padx=15, pady=10)

        # Tab Category A: Athlete Standings
        tab_a = tk.Frame(tab_parent, bg="#ffffff")
        tab_parent.add(tab_a, text="Individual Standings")
        tree_a = ttk.Treeview(tab_a, columns=("rank", "std_id", "ename", "class", "house", "grade", "score"), show="headings", height=15)
        for col in ("rank", "std_id", "class", "house", "grade", "score"):
            tree_a.column(col, anchor="center", width=120)
        tree_a.heading("rank", text="Rank")
        tree_a.heading("std_id", text="Student ID")
        tree_a.heading("ename", text="Athlete Name")
        tree_a.heading("class", text="Class")
        tree_a.heading("house", text="House Code")
        tree_a.heading("grade", text="Grade")
        tree_a.heading("score", text="Total Score Points")
        tree_a.pack(fill="both", expand=True, padx=10, pady=10)

        def load_athlete_champs():
            for item in tree_a.get_children():
                tree_a.delete(item)
            conn_ref = get_connection()
            cursor_ref = conn_ref.cursor()
            cursor_ref.execute("SELECT student_id, english_name, class_name, house_code, grade, points_earned FROM participants ORDER BY points_earned DESC")
            for idx, r in enumerate(cursor_ref.fetchall(), start=1):
                tree_a.insert("", "end", values=(idx, r[0], r[1] or "--", r[2] or "--", r[3] or "--", r[4] or "--", f"{r[5]} pts"))
            conn_ref.close()

        # Tab Category B: Class Standings
        tab_b = tk.Frame(tab_parent, bg="#ffffff")
        tab_parent.add(tab_b, text="Class Championships")
        tree_b = ttk.Treeview(tab_b, columns=("rank", "class", "grade", "score"), show="headings", height=15)
        for col in ("rank", "class", "grade", "score"):
            tree_b.column(col, anchor="center", width=160)
        tree_b.heading("rank", text="Rank")
        tree_b.heading("class", text="Class Name")
        tree_b.heading("grade", text="Grade Segment")
        tree_b.heading("score", text="Class Accumulated Scores")
        tree_b.pack(fill="both", expand=True, padx=10, pady=10)

        def load_class_champs():
            for item in tree_b.get_children():
                tree_b.delete(item)
            conn_ref = get_connection()
            cursor_ref = conn_ref.cursor()
            cursor_ref.execute("SELECT class_name, grade, SUM(points_earned) FROM participants WHERE class_name IS NOT NULL GROUP BY class_name, grade ORDER BY SUM(points_earned) DESC")
            for idx, r in enumerate(cursor_ref.fetchall(), start=1):
                tree_b.insert("", "end", values=(idx, r[0], r[1] or "Open", f"{r[2]} pts"))
            conn_ref.close()

        # Tab Category C: House Standings
        tab_c = tk.Frame(tab_parent, bg="#ffffff")
        tab_parent.add(tab_c, text="House Standings")
        tree_c = ttk.Treeview(tab_c, columns=("rank", "code", "name", "gold", "silver", "bronze", "score"), show="headings", height=15)
        for col in ("rank", "code", "gold", "silver", "bronze", "score"):
            tree_c.column(col, anchor="center", width=120)
        tree_c.heading("rank", text="Rank")
        tree_c.heading("code", text="House Code")
        tree_c.heading("name", text="House Name")
        tree_c.heading("gold", text="🥇 Gold Medals")
        tree_c.heading("silver", text="🥈 Silver Medals")
        tree_c.heading("bronze", text="🥉 Bronze Medals")
        tree_c.heading("score", text="Accumulated Standings Scores")
        tree_c.pack(fill="both", expand=True, padx=10, pady=10)

        def load_house_champs():
            for item in tree_c.get_children():
                tree_c.delete(item)
            conn_ref = get_connection()
            cursor_ref = conn_ref.cursor()
            cursor_ref.execute("""
                SELECT hs.house_code, h.house_name, hs.gold_medals, hs.silver_medals, hs.bronze_medals, hs.total_points 
                FROM house_standings hs
                JOIN houses h ON hs.house_code = h.house_code
                ORDER BY hs.total_points DESC
            """)
            for idx, r in enumerate(cursor_ref.fetchall(), start=1):
                tree_c.insert("", "end", values=(idx, r[0], r[1], r[2], r[3], r[4], f"{r[5]} pts"))
            conn_ref.close()

        load_athlete_champs()
        load_class_champs()
        load_house_champs()

        bottom_frm = tk.Frame(self, bg="#ffffff")
        bottom_frm.pack(fill="x", padx=15, pady=10)
        tk.Button(bottom_frm, text="🖨️ Print Active Standing Summary Sheet", bg="#8e44ad", fg="white", font=("Arial", 10, "bold"), command=lambda: open_print_preview_dialog("Championship Standing Summary"), cursor="hand2", padx=20, pady=5).pack(side="right")

