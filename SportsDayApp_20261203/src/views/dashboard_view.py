"""
Module: Native Tkinter Dashboard View (No Matplotlib Required)
Path: src/views/dashboard_view.py
"""

import tkinter as tk
from tkinter import ttk
import sqlite3
import re
from src.database.connection import get_connection

class DashboardFrame(tk.Frame):
    def __init__(self, parent):
        super().__init__(parent, bg="#f5f6fa", padx=25, pady=20)
        
        # Configure Grid Weights for 2x2 layout
        self.grid_rowconfigure(1, weight=1)
        self.grid_rowconfigure(2, weight=1)
        self.grid_columnconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=1)

        self.draw_dashboard()

    def on_show(self):
        self.draw_dashboard()

    def query_dashboard_data(self):
        conn = get_connection()
        cursor = conn.cursor()
        
        data = {
            "progression": {"completed": 0, "total": 0},
            "ratio": {"M": 0, "F": 0, "Track": 0, "Field": 0},
            "houses": {},
            "medals": {}
        }
        
        try:
            # 1. Events Progression
            cursor.execute("SELECT COUNT(*) FROM heats_program")
            h_count = cursor.fetchone()[0]
            cursor.execute("SELECT COUNT(*) FROM finals_program")
            f_count = cursor.fetchone()[0]
            cursor.execute("SELECT COUNT(*) FROM semis_program")
            s_count = cursor.fetchone()[0]
            data["progression"]["total"] = h_count + f_count + s_count
            
            cursor.execute("SELECT COUNT(DISTINCT event_no) FROM lane_heats WHERE student_id IS NOT NULL")
            h_done = cursor.fetchone()[0]
            cursor.execute("SELECT COUNT(DISTINCT event_no) FROM lane_finals WHERE student_id IS NOT NULL")
            f_done = cursor.fetchone()[0]
            cursor.execute("SELECT COUNT(DISTINCT event_no) FROM lane_semis WHERE student_id IS NOT NULL")
            s_done = cursor.fetchone()[0]
            data["progression"]["completed"] = h_done + f_done + s_done

            # 2. Total participants
            cursor.execute("SELECT gender, COUNT(*) FROM participants GROUP BY gender")
            for gen, cnt in cursor.fetchall():
                if gen in ("M", "Male"): data["ratio"]["M"] += cnt
                elif gen in ("F", "Female"): data["ratio"]["F"] += cnt

            # 3. Houses performance
            cursor.execute("SELECT DISTINCT house_code FROM houses")
            all_houses = [r[0] for r in cursor.fetchall() if r[0]]
            for h in all_houses:
                data["houses"][h] = 0
                data["medals"][h] = {"Gold": 0, "Silver": 0, "Bronze": 0}

            cursor.execute("SELECT p.house_code, SUM(lh.id) FROM lane_heats lh JOIN participants p ON lh.student_id = p.student_id GROUP BY p.house_code")
            for h, sc in cursor.fetchall():
                if h in data["houses"]: data["houses"][h] += (sc or 0)
                
            cursor.execute("SELECT p.house_code, SUM(lf.id) FROM lane_finals lf JOIN participants p ON lf.student_id = p.student_id GROUP BY p.house_code")
            for h, sc in cursor.fetchall():
                if h in data["houses"]: data["houses"][h] += (sc or 0)

            cursor.execute("SELECT p.house_code, SUM(ls.id) FROM lane_semis ls JOIN participants p ON ls.student_id = p.student_id GROUP BY p.house_code")
            for h, sc in cursor.fetchall():
                if h in data["houses"]: data["houses"][h] += (sc or 0)

            # 4. Medal count
            cursor.execute("SELECT p.house_code, lf.position, COUNT(*) FROM lane_finals lf JOIN participants p ON lf.student_id = p.student_id WHERE lf.position IN (1, 2, 3) GROUP BY p.house_code, lf.position")
            for h, pos, cnt in cursor.fetchall():
                if h in data["medals"]:
                    if pos == 1: data["medals"][h]["Gold"] += cnt
                    elif pos == 2: data["medals"][h]["Silver"] += cnt
                    elif pos == 3: data["medals"][h]["Bronze"] += cnt

        except Exception as e:
            print("Dashboard query failed:", e)
        finally:
            conn.close()
            
        return data

    def draw_dashboard(self):
        for child in self.winfo_children():
            child.destroy()

        db_data = self.query_dashboard_data()

        # Header Title
        tk.Label(self, text="📊 Sports Day Analytics & Performance Dashboard", font=("Arial", 16, "bold"), bg="#f5f6fa", fg="#2c3e50").grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 15))

        # Quadrant 1: Events Progression Horizontal Progress Bar
        q1_frm = tk.LabelFrame(self, text=" 🏃‍♂️ Events Progression Summary ", font=("Arial", 10, "bold"), bg="#ffffff", fg="#2c3e50", padx=15, pady=15)
        q1_frm.grid(row=1, column=0, sticky="nsew", padx=10, pady=10)
        
        prog = db_data["progression"]
        pct = (prog["completed"] / prog["total"] * 100) if prog["total"] > 0 else 0.0
        
        canvas1 = tk.Canvas(q1_frm, bg="#ffffff", height=150, bd=0, highlightthickness=0)
        canvas1.pack(fill="both", expand=True)
        
        canvas1.create_text(15, 30, text=f"Meets Configured: {prog['total']}", font=("Arial", 10, "bold"), fill="#2c3e50", anchor="w")
        canvas1.create_text(15, 55, text=f"Completed (Results entered): {prog['completed']}", font=("Arial", 10, "bold"), fill="#2ecc71", anchor="w")
        
        # Progress Bar drawing
        canvas1.create_rectangle(15, 85, 380, 110, fill="#eaeded", outline="#d5dbdb", width=1)
        if pct > 0:
            fill_w = 15 + (365 * (pct / 100))
            canvas1.create_rectangle(15, 85, fill_w, 110, fill="#2ecc71", outline="#27ae60", width=1)
            canvas1.create_text(197, 97, text=f"{pct:.1f}% Finished", font=("Arial", 9, "bold"), fill="#ffffff")

        # Quadrant 2: Participant Gender Ratio & Categories
        q2_frm = tk.LabelFrame(self, text=" 🧬 Participants Gender Ratio ", font=("Arial", 10, "bold"), bg="#ffffff", fg="#2c3e50", padx=15, pady=15)
        q2_frm.grid(row=1, column=1, sticky="nsew", padx=10, pady=10)
        
        ratio = db_data["ratio"]
        total_p = ratio["M"] + ratio["F"]
        
        canvas2 = tk.Canvas(q2_frm, bg="#ffffff", height=150, bd=0, highlightthickness=0)
        canvas2.pack(fill="both", expand=True)
        
        if total_p > 0:
            m_pct = (ratio["M"] / total_p * 360)
            f_pct = (ratio["F"] / total_p * 360)
            
            # Pie Sectors
            canvas2.create_arc(25, 10, 155, 140, start=0, extent=m_pct, fill="#3498db", outline="#ffffff", width=1)
            canvas2.create_arc(25, 10, 155, 140, start=m_pct, extent=f_pct, fill="#e74c3c", outline="#ffffff", width=1)
            
            canvas2.create_rectangle(190, 30, 205, 45, fill="#3498db", outline="")
            canvas2.create_text(215, 37, text=f"Male: {ratio['M']} ({ratio['M']/total_p*100:.1f}%)", font=("Arial", 9, "bold"), fill="#2c3e50", anchor="w")
            
            canvas2.create_rectangle(190, 65, 205, 80, fill="#e74c3c", outline="")
            canvas2.create_text(215, 72, text=f"Female: {ratio['F']} ({ratio['F']/total_p*100:.1f}%)", font=("Arial", 9, "bold"), fill="#2c3e50", anchor="w")
            
            canvas2.create_text(190, 110, text=f"Total: {total_p} Competitors", font=("Arial", 10, "bold"), fill="#2c3e50", anchor="w")
        else:
            canvas2.create_text(190, 75, text="No Registered Competitors Yet", font=("Arial", 10, "bold"), fill="#7f8c8d")

        # Quadrant 3: House Performance Standings
        q3_frm = tk.LabelFrame(self, text=" 🏢 Houses Championship Standing ", font=("Arial", 10, "bold"), bg="#ffffff", fg="#2c3e50", padx=15, pady=15)
        q3_frm.grid(row=2, column=0, sticky="nsew", padx=10, pady=10)
        
        houses_scores = db_data["houses"]
        house_names = list(houses_scores.keys())
        house_vals = list(houses_scores.values())
        max_sc = max(house_vals) if house_vals and max(house_vals) > 0 else 100
        
        canvas3 = tk.Canvas(q3_frm, bg="#ffffff", height=150, bd=0, highlightthickness=0)
        canvas3.pack(fill="both", expand=True)
        
        if house_names:
            colors = ["#e74c3c", "#3498db", "#2ecc71", "#f1c40f", "#9b59b6", "#e67e22"]
            for idx, (h, val) in enumerate(houses_scores.items()):
                x1 = 30 + (idx * 85)
                x2 = x1 + 45
                bar_h = (val / max_sc) * 90
                y1 = 120 - bar_h
                y2 = 120
                
                canvas3.create_rectangle(x1, y1, x2, y2, fill=colors[idx % len(colors)], outline="#333333")
                canvas3.create_text((x1 + x2)//2, 135, text=h, font=("Arial", 9, "bold"), fill="#2c3e50")
                canvas3.create_text((x1 + x2)//2, y1 - 10, text=str(val), font=("Arial", 8, "bold"), fill="#2c3e50")
        else:
            canvas3.create_text(190, 75, text="No Houses Configured Yet", font=("Arial", 10, "bold"), fill="#7f8c8d")

        # Quadrant 4: Medal Standings
        q4_frm = tk.LabelFrame(self, text=" 🥇 Medal Counts standings ", font=("Arial", 10, "bold"), bg="#ffffff", fg="#2c3e50", padx=15, pady=15)
        q4_frm.grid(row=2, column=1, sticky="nsew", padx=10, pady=10)
        
        medals = db_data["medals"]
        h_medals = list(medals.keys())
        
        canvas4 = tk.Canvas(q4_frm, bg="#ffffff", height=150, bd=0, highlightthickness=0)
        canvas4.pack(fill="both", expand=True)
        
        if h_medals:
            for idx, h in enumerate(h_medals):
                y_pos = 20 + (idx * 32)
                canvas4.create_text(15, y_pos, text=h, font=("Arial", 9, "bold"), fill="#2c3e50", anchor="w")
                
                g = medals[h]["Gold"]
                s = medals[h]["Silver"]
                b = medals[h]["Bronze"]
                
                canvas4.create_oval(100, y_pos - 8, 116, y_pos + 8, fill="#f1c40f", outline="#b7950b")
                canvas4.create_text(108, y_pos, text=str(g), font=("Arial", 8, "bold"), fill="#ffffff")
                
                canvas4.create_oval(150, y_pos - 8, 166, y_pos + 8, fill="#d5dbdb", outline="#95a5a6")
                canvas4.create_text(158, y_pos, text=str(s), font=("Arial", 8, "bold"), fill="#7f8c8d")
                
                canvas4.create_oval(200, y_pos - 8, 216, y_pos + 8, fill="#e59866", outline="#ba4a00")
                canvas4.create_text(208, y_pos, text=str(b), font=("Arial", 8, "bold"), fill="#ffffff")
                
                tot = g + s + b
                canvas4.create_text(250, y_pos, text=f"Total: {tot}", font=("Arial", 9, "italic"), fill="#7f8c8d", anchor="w")
        else:
            canvas4.create_text(190, 75, text="No Medals Awarded Yet", font=("Arial", 10, "bold"), fill="#7f8c8d")
