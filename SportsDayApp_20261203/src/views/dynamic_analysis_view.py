"""
Module: Dynamic Analysis Reports Frame
Path: src/views/dynamic_analysis_view.py
Sports Day Game Management System
Matches: Heats, Finals, and Individual Athlete Breakdown Charts
"""

import csv
import os
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import sqlite3
import re
from src.database.connection import get_connection

def parse_record_to_float(raw_val):
    if not raw_val or str(raw_val).strip() in ('', '--', 'None'):
        return None
    try:
        if ":" in str(raw_val):
            parts = str(raw_val).split(":")
            if len(parts) == 2:
                return float(parts[0]) * 60 + float(parts[1])
            elif len(parts) == 3:
                return float(parts[0]) * 3600 + float(parts[1]) * 60 + float(parts[2])
        return float(re.sub(r"[^\d.]", "", str(raw_val)))
    except Exception:
        return None

def format_record_value(raw_val, is_track):
    if not raw_val or str(raw_val).strip() in ('', '--', 'None'):
        return "--"
    
    val_str = str(raw_val).strip()
    
    if is_track:
        try:
            if re.match(r"^\d{2}:\d{2}\.\d{2}$", val_str):
                return val_str
                
            total_seconds = None
            if ":" in val_str:
                parts = val_str.split(":")
                if len(parts) == 2:
                    sub_parts = parts[1].split(".")
                    sec_part = float(sub_parts[0])
                    centi_part = float(sub_parts[1])/100.0 if len(sub_parts) > 1 else 0.0
                    total_seconds = float(parts[0]) * 60 + sec_part + centi_part
                elif len(parts) == 3:
                    total_seconds = float(parts[0]) * 3600 + float(parts[1]) * 60 + float(parts[2])
            else:
                num_only = re.sub(r"[^\d.]", "", val_str)
                if num_only:
                    total_seconds = float(num_only)
            
            if total_seconds is not None:
                minutes = int(total_seconds // 60)
                seconds = int(total_seconds % 60)
                centiseconds = int(round((total_seconds % 1) * 100))
                if centiseconds >= 100:
                    centiseconds = 0
                    seconds += 1
                    if seconds == 60:
                        seconds = 0
                        minutes += 1
                return f"{minutes:02d}:{seconds:02d}.{centiseconds:02d}"
        except Exception:
            pass
        return val_str
    else:
        try:
            num_only = re.sub(r"[^\d.]", "", val_str)
            if num_only:
                val_float = float(num_only)
                return f"{val_float:.2f} m"
        except Exception:
            pass
        return val_str

def treeview_sort_column(tv, col, reverse):
    """Sorts treeview column dynamically, handling both numeric and alphabetical values."""
    l = [(tv.set(k, col), k) for k in tv.get_children("")]
    
    def safe_sort_key(val):
        raw = str(val[0]).strip().replace("x", "")
        # Remove any leading '**' best record mark
        if raw.startswith("**"):
            raw = raw.replace("**", "")
        try:
            return (0, float(raw))
        except ValueError:
            return (1, raw.lower())
            
    l.sort(key=safe_sort_key, reverse=reverse)
    
    for index, (val, k) in enumerate(l):
        tv.move(k, "", index)
        
    tv.heading(col, command=lambda: treeview_sort_column(tv, col, not reverse))


class DynamicAnalysisFrame(tk.Frame):
    def __init__(self, parent):
        super().__init__(parent, bg="#ffffff", padx=20, pady=20)
        
        # Header title
        tk.Label(self, text="📊 Dynamic Performance Analysis & Reports Console", font=("Arial", 14, "bold"), bg="#ffffff", fg="#2c3e50").pack(anchor="w", pady=(0, 15))
        
        # Layout Split: Left (Controls) and Right (Data View)
        workspace = tk.Frame(self, bg="#ffffff")
        workspace.pack(fill="both", expand=True)
        workspace.grid_rowconfigure(0, weight=1)
        workspace.grid_columnconfigure(0, weight=1, minsize=320) # Controls
        workspace.grid_columnconfigure(1, weight=3) # Data Grid
        
        # Left Panel: Factor Configurations
        left_panel = tk.LabelFrame(workspace, text=" Factor & Flow Configurations ", bg="#ffffff", font=("Arial", 10, "bold"), fg="#2c3e50", padx=15, pady=15)
        left_panel.grid(row=0, column=0, sticky="nsew", padx=(0, 15))
        
        # Step 1: Choose Factor (Central Dashed Box in Diagram)
        self.factor_combo = ttk.Combobox(left_panel, values=["Athlete (Individual)", "House", "Class", "Level", "Sex (Gender)"], state="readonly")
        self.factor_combo.pack(fill="x", pady=(0, 12))
        self.factor_combo.set("House")
        self.factor_combo.bind("<<ComboboxSelected>>", self.on_factor_changed)
        
        # Step 2: Choose Flow Scope (Left Flow vs Right Flow)
        tk.Label(left_panel, text="2. Select Flow Scope:", font=("Arial", 9, "bold"), bg="#ffffff").pack(anchor="w", pady=(5, 2))
        self.scope_var = tk.StringVar(value="CROSS_EVENT")
        
        rb_cross = tk.Radiobutton(left_panel, text="Cross-Event Overall Analysis (Right Flow)", variable=self.scope_var, value="CROSS_EVENT", bg="#ffffff", font=("Arial", 9), command=self.toggle_scope_fields)
        rb_cross.pack(anchor="w")
        rb_event = tk.Radiobutton(left_panel, text="Event-Specific Performance (Left Flow)", variable=self.scope_var, value="EVENT_SPECIFIC", bg="#ffffff", font=("Arial", 9), command=self.toggle_scope_fields)
        rb_event.pack(anchor="w", pady=(0, 12))
        
        # Step 3: Event Specific Options (Left Flow in Diagram)
        self.event_options_lbl = tk.Label(left_panel, text="3. Event-Specific Parameters:", font=("Arial", 9, "bold"), bg="#ffffff")
        self.event_options_lbl.pack(anchor="w", pady=(5, 2))
        
        self.event_frame_sub = tk.Frame(left_panel, bg="#ffffff")
        self.event_frame_sub.pack(fill="x")
        
        tk.Label(self.event_frame_sub, text="Select Target Event:", bg="#ffffff", font=("Arial", 8)).pack(anchor="w")
        self.event_select = ttk.Combobox(self.event_frame_sub, state="readonly")
        self.event_select.pack(fill="x", pady=(0, 6))
        self.event_select.bind("<<ComboboxSelected>>", self.on_event_changed)
        
        tk.Label(self.event_frame_sub, text="Select Heat Code:", bg="#ffffff", font=("Arial", 8)).pack(anchor="w")
        self.heat_select = ttk.Combobox(self.event_frame_sub, state="readonly")
        self.heat_select.pack(fill="x", pady=(0, 12))
        self.heat_select.bind("<<ComboboxSelected>>", lambda e: self.generate_report())

        # Step 4: Athlete Filter Options (Right Flow - Athlete Individual Mode)
        self.athlete_filters_lbl = tk.Label(left_panel, text="3. Athlete Filter Options:", font=("Arial", 9, "bold"), bg="#ffffff")
        self.athlete_filters_frm = tk.Frame(left_panel, bg="#ffffff")
        
        # Filter 1: Text Search (ID No, Student ID, Athlete Name)
        tk.Label(self.athlete_filters_frm, text="Search ID No / Student ID / Name:", bg="#ffffff", font=("Arial", 8)).pack(anchor="w", pady=(2, 0))
        self.athlete_search_entry = tk.Entry(self.athlete_filters_frm, font=("Arial", 9))
        self.athlete_search_entry.pack(fill="x", pady=(0, 6))
        self.athlete_search_entry.bind("<KeyRelease>", lambda e: self.generate_report())
        
        # Filter 2: Sex Combo
        tk.Label(self.athlete_filters_frm, text="Filter by Sex:", bg="#ffffff", font=("Arial", 8)).pack(anchor="w", pady=(2, 0))
        self.athlete_sex_combo = ttk.Combobox(self.athlete_filters_frm, values=["All", "M", "F", "X"], state="readonly")
        self.athlete_sex_combo.pack(fill="x", pady=(0, 6))
        self.athlete_sex_combo.set("All")
        self.athlete_sex_combo.bind("<<ComboboxSelected>>", lambda e: self.generate_report())
        
        # Filter 3: Class Combo
        tk.Label(self.athlete_filters_frm, text="Filter by Class:", bg="#ffffff", font=("Arial", 8)).pack(anchor="w", pady=(2, 0))
        self.athlete_class_combo = ttk.Combobox(self.athlete_filters_frm, state="readonly")
        self.athlete_class_combo.pack(fill="x", pady=(0, 6))
        self.athlete_class_combo.bind("<<ComboboxSelected>>", lambda e: self.generate_report())
        
        # Filter 4: Grade Combo
        tk.Label(self.athlete_filters_frm, text="Filter by Grade:", bg="#ffffff", font=("Arial", 8)).pack(anchor="w", pady=(2, 0))
        self.athlete_grade_combo = ttk.Combobox(self.athlete_filters_frm, state="readonly")
        self.athlete_grade_combo.pack(fill="x", pady=(0, 6))
        self.athlete_grade_combo.bind("<<ComboboxSelected>>", lambda e: self.generate_report())
        
        # Filter 5: House Combo
        tk.Label(self.athlete_filters_frm, text="Filter by House:", bg="#ffffff", font=("Arial", 8)).pack(anchor="w", pady=(2, 0))
        self.athlete_house_combo = ttk.Combobox(self.athlete_filters_frm, state="readonly")
        self.athlete_house_combo.pack(fill="x", pady=(0, 10))
        self.athlete_house_combo.bind("<<ComboboxSelected>>", lambda e: self.generate_report())
        
        # Actions Section
        tk.Button(left_panel, text="🔍 Generate Performance Report", bg="#2980b9", fg="white", font=("Arial", 10, "bold"), command=self.generate_report, pady=8, cursor="hand2").pack(fill="x", pady=(15, 5))
        tk.Button(left_panel, text="🖨️ Print House Overall Championship", bg="#e67e22", fg="white", font=("Arial", 10, "bold"), command=self.print_house_overall_championship, pady=6, cursor="hand2").pack(fill="x", pady=5)
        tk.Button(left_panel, text="📈 Show Performance Chart", bg="#9b59b6", fg="white", font=("Arial", 10, "bold"), command=self.plot_scores_chart, pady=6, cursor="hand2").pack(fill="x", pady=5)
        tk.Button(left_panel, text="💾 Export Report to CSV", bg="#27ae60", fg="white", font=("Arial", 10, "bold"), command=self.export_csv, pady=6, cursor="hand2").pack(fill="x", pady=5)
        
        # Right Panel: Treeview Report Grid
        right_panel = tk.LabelFrame(workspace, text=" Dynamic Analytics View Grid (Click Column Header to Sort / Double Click Row for Profile) ", bg="#ffffff", font=("Arial", 10, "bold"), fg="#2c3e50", padx=10, pady=10)
        right_panel.grid(row=0, column=1, sticky="nsew")
        
        self.tree = ttk.Treeview(right_panel, show="headings", selectmode="browse")
        scroll_y = ttk.Scrollbar(right_panel, orient="vertical", command=self.tree.yview)
        scroll_x = ttk.Scrollbar(right_panel, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=scroll_y.set, xscrollcommand=scroll_x.set)
        
        self.tree.pack(fill="both", expand=True)
        scroll_y.pack(side="right", fill="y")
        scroll_x.pack(side="bottom", fill="x")
        
        # Bind Double-Click Event on the Grid
        self.tree.bind("<Double-1>", self.on_grid_double_click)
        
        self.current_headers, self.current_rows = [], []
        self.on_show()

    def on_show(self):
        self.populate_events_list()
        self.populate_classes_list()
        self.populate_grades_and_houses_list()
        self.toggle_scope_fields()
        self.generate_report()

    def populate_events_list(self):
        conn = get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute("SELECT id, event_name, event_code FROM events ORDER BY event_name ASC")
            rows = cursor.fetchall()
            events = [f"{row[0]} | {row[1]} ({row[2]})" for row in rows]
            self.event_select["values"] = events
            if events:
                self.event_select.set(events[0])
                self.on_event_changed(None)
        except Exception:
            pass
        finally:
            conn.close()

    def populate_classes_list(self):
        conn = get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute("SELECT DISTINCT class_name FROM participants WHERE class_name IS NOT NULL AND TRIM(class_name) != '' ORDER BY class_name ASC")
            classes = ["All"] + [r[0] for r in cursor.fetchall()]
            self.athlete_class_combo["values"] = classes
            self.athlete_class_combo.set("All")
        except Exception as e:
            print("Failed to populate classes list:", e)
        finally:
            conn.close()

    def populate_grades_and_houses_list(self):
        conn = get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute("SELECT DISTINCT grade_name FROM grades ORDER BY grade_name ASC")
            grades = ["All"] + [r[0] for r in cursor.fetchall()]
            self.athlete_grade_combo["values"] = grades
            self.athlete_grade_combo.set("All")
            
            cursor.execute("SELECT house_code FROM houses ORDER BY house_code ASC")
            houses = ["All"] + [r[0] for r in cursor.fetchall()]
            self.athlete_house_combo["values"] = houses
            self.athlete_house_combo.set("All")
        except Exception as e:
            print("Failed to populate grades and houses list:", e)
        finally:
            conn.close()

    def on_factor_changed(self, event):
        self.toggle_scope_fields()
        self.generate_report()

    def on_event_changed(self, event):
        raw_event = self.event_select.get()
        if not raw_event:
            return
        
        event_id = int(raw_event.split(" | ")[0])
        conn = get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute("SELECT event_code FROM events WHERE id=?", (event_id,))
            ev_code_res = cursor.fetchone()
            if ev_code_res:
                ev_code = ev_code_res[0]
                heats = ["All Heats"]
                # TIME-ORDERED HEATS SELECTION RESOLUTION
                cursor.execute("SELECT event_no, event_time, total_heats FROM heats_program WHERE event_code=? ORDER BY event_time ASC, event_no ASC", (ev_code,))
                heats_list = cursor.fetchall()
                for idx, h_row in enumerate(heats_list, start=1):
                    tot_h = h_row[2] if h_row[2] else len(heats_list)
                    heats.append(f"{idx} of {tot_h}")
                self.heat_select["values"] = heats
                self.heat_select.set("All Heats")
        except Exception as e:
            print("on_event_changed failed:", e)
        finally:
            conn.close()

    def toggle_scope_fields(self):
        factor = self.factor_combo.get()
        scope = self.scope_var.get()
        
        # Pack forget all step 3 frames
        self.event_options_lbl.pack_forget()
        self.event_frame_sub.pack_forget()
        self.athlete_filters_lbl.pack_forget()
        self.athlete_filters_frm.pack_forget()
        
        if scope == "EVENT_SPECIFIC":
            self.event_options_lbl.pack(anchor="w", pady=(5, 2))
            self.event_frame_sub.pack(fill="x")
        else: # CROSS_EVENT
            if factor == "Athlete (Individual)":
                self.athlete_filters_lbl.pack(anchor="w", pady=(5, 2))
                self.athlete_filters_frm.pack(fill="x")

    def generate_report(self):
        for item in self.tree.get_children():
            self.tree.delete(item)
            
        factor = self.factor_combo.get()
        scope = self.scope_var.get()
        
        conn = get_connection()
        cursor = conn.cursor()
        
        # Detect database column support dynamically
        cursor.execute("PRAGMA table_info(lane_heats);")
        lh_cols = [row[1].lower() for row in cursor.fetchall()]
        
        has_pos = "position" in lh_cols
        has_score = "score" in lh_cols
        
        score_expr = "score" if has_score else (
            "CASE WHEN position = 1 THEN 10 WHEN position = 2 THEN 8 WHEN position = 3 THEN 6 WHEN position IS NOT NULL AND position != '' THEN 1 ELSE 0 END" if has_pos else "0"
        )
        
        if scope == "CROSS_EVENT":
            # For CROSS_EVENT scope, we respect the user configurations of modulates:
            # - Athlete (Individual) should only count events where self_score = 1
            # - Class & Level should only count events where class_score = 1
            # - House should only count events where house_score = 1
            
            # Detect which filter column to check on events table based on the Factor
            if factor == "Athlete (Individual)":
                filter_col = "e.self_score = 1"
            elif factor in ("Class", "Level"):
                filter_col = "e.class_score = 1"
            elif factor == "House":
                filter_col = "e.house_score = 1"
            else:
                filter_col = "1=1" # fallback
                
            if factor == "Athlete (Individual)":
                self.current_headers = ["Rank", "ID No", "Student ID", "Athlete Name", "Sex", "Class", "Class No", "Grade", "House", "Total Scores", "Total Participations"]
                
                # Fetch filtering criteria dynamically
                search_text = self.athlete_search_entry.get().strip()
                sex_filter = self.athlete_sex_combo.get()
                class_filter = self.athlete_class_combo.get()
                grade_filter = self.athlete_grade_combo.get()
                house_filter = self.athlete_house_combo.get()
                
                where_clauses = []
                params = []
                
                if search_text:
                    where_clauses.append("(p.id_no LIKE ? OR p.student_id LIKE ? OR p.english_name LIKE ?)")
                    params.extend([f"%{search_text}%", f"%{search_text}%", f"%{search_text}%"])
                if sex_filter and sex_filter != "All":
                    where_clauses.append("p.gender = ?")
                    params.append(sex_filter)
                if class_filter and class_filter != "All":
                    where_clauses.append("p.class_name = ?")
                    params.append(class_filter)
                if grade_filter and grade_filter != "All":
                    where_clauses.append("p.grade = ?")
                    params.append(grade_filter)
                if house_filter and house_filter != "All":
                    where_clauses.append("p.house_code = ?")
                    params.append(house_filter)
                    
                where_sql = ""
                if where_clauses:
                    where_sql = "WHERE " + " AND ".join(where_clauses)
                
                query = f"""
                    SELECT p.id_no, p.student_id, p.english_name, p.gender, p.class_name, p.class_no,
                           (COALESCE(h_scores.tot_score, 0) + COALESCE(s_scores.tot_score, 0) + COALESCE(f_scores.tot_score, 0)) as total_score,
                           (COALESCE(h_scores.cnt, 0) + COALESCE(s_scores.cnt, 0) + COALESCE(f_scores.cnt, 0)) as participations,
                           p.grade, p.house_code
                    FROM participants p
                    LEFT JOIN (
                        SELECT lh.student_id, SUM(COALESCE(lh.{score_expr}, 0)) as tot_score, COUNT(*) as cnt
                        FROM lane_heats lh
                        JOIN heats_program hp ON lh.event_no = hp.event_no
                        JOIN events e ON hp.event_code = e.event_code
                        WHERE {filter_col}
                        GROUP BY lh.student_id
                    ) h_scores ON TRIM(p.student_id) = TRIM(h_scores.student_id)
                    LEFT JOIN (
                        SELECT ls.student_id, SUM(COALESCE(ls.score, 0)) as tot_score, COUNT(*) as cnt
                        FROM lane_semis ls
                        JOIN semis_program sp ON ls.event_no = sp.event_no
                        JOIN events e ON sp.event_code = e.event_code
                        WHERE {filter_col}
                        GROUP BY ls.student_id
                    ) s_scores ON TRIM(p.student_id) = TRIM(s_scores.student_id)
                    LEFT JOIN (
                        SELECT lf.student_id, SUM(COALESCE(lf.{score_expr}, 0)) as tot_score, COUNT(*) as cnt
                        FROM lane_finals lf
                        JOIN finals_program fp ON lf.event_no = fp.event_no
                        JOIN events e ON fp.event_code = e.event_code
                        WHERE {filter_col}
                        GROUP BY lf.student_id
                    ) f_scores ON TRIM(p.student_id) = TRIM(f_scores.student_id)
                    {where_sql}
                    ORDER BY total_score DESC, p.student_id ASC
                """
                
                try:
                    cursor.execute(query, params)
                    rows = cursor.fetchall()
                    self.current_rows = []
                    for idx, row in enumerate(rows, start=1):
                        gender_display = row[3]
                        if str(gender_display).upper() == "M": gender_display = "M"
                        elif str(gender_display).upper() == "F": gender_display = "F"
                        elif str(gender_display).upper() == "X": gender_display = "X (Open)"
                        self.current_rows.append((idx, row[0] or "--", row[1], row[2], gender_display, row[4], row[5], row[8] or "--", row[9] or "--", row[6], row[7]))
                except Exception as e:
                    print("Athlete Query failed:", e)
                    self.current_rows = []
            else:
                self.current_headers = ["Rank", "Factor Group", "Total Scores", "Total Participations"]
                
                col_map = {
                    "House": "p.house_code",
                    "Class": "p.class_name",
                    "Level": "p.level",
                    "Sex (Gender)": "p.gender"
                }
                target_col = col_map.get(factor, "p.house_code")
                
                query = f"""
                    SELECT {target_col} as group_val, 
                           SUM(COALESCE(h_scores.tot_score, 0) + COALESCE(s_scores.tot_score, 0) + COALESCE(f_scores.tot_score, 0)) as total_score,
                           SUM(COALESCE(h_scores.cnt, 0) + COALESCE(s_scores.cnt, 0) + COALESCE(f_scores.cnt, 0)) as participations
                    FROM participants p
                    LEFT JOIN (
                        SELECT lh.student_id, SUM(COALESCE(lh.{score_expr}, 0)) as tot_score, COUNT(*) as cnt
                        FROM lane_heats lh
                        JOIN heats_program hp ON lh.event_no = hp.event_no
                        JOIN events e ON hp.event_code = e.event_code
                        WHERE {filter_col}
                        GROUP BY lh.student_id
                    ) h_scores ON TRIM(p.student_id) = TRIM(h_scores.student_id)
                    LEFT JOIN (
                        SELECT ls.student_id, SUM(COALESCE(ls.score, 0)) as tot_score, COUNT(*) as cnt
                        FROM lane_semis ls
                        JOIN semis_program sp ON ls.event_no = sp.event_no
                        JOIN events e ON sp.event_code = e.event_code
                        WHERE {filter_col}
                        GROUP BY ls.student_id
                    ) s_scores ON TRIM(p.student_id) = TRIM(s_scores.student_id)
                    LEFT JOIN (
                        SELECT lf.student_id, SUM(COALESCE(lf.{score_expr}, 0)) as tot_score, COUNT(*) as cnt
                        FROM lane_finals lf
                        JOIN finals_program fp ON lf.event_no = fp.event_no
                        JOIN events e ON fp.event_code = e.event_code
                        WHERE {filter_col}
                        GROUP BY lf.student_id
                    ) f_scores ON TRIM(p.student_id) = TRIM(f_scores.student_id)
                    WHERE group_val IS NOT NULL AND TRIM(group_val) != '' AND TRIM(group_val) != '--'
                    GROUP BY group_val
                    ORDER BY total_score DESC
                """
                
                try:
                    cursor.execute(query)
                    rows = cursor.fetchall()
                    self.current_rows = []
                    for idx, row in enumerate(rows, start=1):
                        g_val = row[0]
                        if factor == "Sex (Gender)":
                            if str(g_val).upper() == "M": g_val = "M (Male)"
                            elif str(g_val).upper() == "F": g_val = "F (Female)"
                            elif str(g_val).upper() == "X": g_val = "X (Open / Mixed)"
                        self.current_rows.append((idx, g_val, row[1], row[2]))
                except Exception as e:
                    print("Factor Query failed:", e)
                    self.current_rows = []
                
        else:
            # Event-Specific Performance (Left Flow) with "Record" column placed next to "Position"
            self.current_headers = ["Heat No", "Lane No", "Student ID", "English Name", "Class", "House", "Position", "Record", "Score"]
            
            raw_event = self.event_select.get()
            heat_filter = self.heat_select.get()
            
            if not raw_event:
                conn.close()
                return
                
            event_id = int(raw_event.split(" | ")[0])
            
            cursor.execute("SELECT event_code FROM events WHERE id=?", (event_id,))
            ev_code_res = cursor.fetchone()
            event_code = ev_code_res[0] if ev_code_res else ""
            
            # Fetch Heats
            cursor.execute("SELECT event_no, total_heats FROM heats_program WHERE event_code=? ORDER BY event_time ASC, event_no ASC", (event_code,))
            heats_list = cursor.fetchall()
            
            event_no_to_heat_str = {}
            for idx, h_row in enumerate(heats_list, start=1):
                tot_h = h_row[1] if h_row[1] else len(heats_list)
                event_no_to_heat_str[h_row[0]] = f"{idx} of {tot_h}"
                
            heat_event_nos = [h[0] for h in heats_list]
            self.current_rows = []
            
            # Query standard columns dynamically from events table
            cursor.execute("PRAGMA table_info(events)")
            ev_cols = [r[1].lower() for r in cursor.fetchall()]
            e_std_col = "standard_time" if "standard_time" in ev_cols else ("standard_score" if "standard_score" in ev_cols else "NULL")
            e_rec_col = "record_time" if "record_time" in ev_cols else ("record_holder" if "record_holder" in ev_cols else "NULL")
            
            # Load system scoring settings
            cursor.execute("SELECT setting_key, setting_value FROM system_settings")
            settings = dict(cursor.fetchall())
            std_score = float(settings.get("std_score_heats", "1.0"))
            rec_break = float(settings.get("record_break_heats", "3.0"))
            rec_even = float(settings.get("record_even_heats", "2.0"))
            part_score = float(settings.get("bonus_participation", "1.0"))

            # 1. Fetch Heats if appropriate
            show_heats = (heat_filter == "All Heats" or "of" in heat_filter)
            if heat_event_nos and show_heats:
                pos_col = "lh.position" if has_pos else "''"
                score_col = "lh.score" if has_score else (
                    f"({score_expr})" if has_pos else "0"
                )
                record_col = "lh.result_time" if "result_time" in lh_cols else (
                    "lh.result" if "result" in lh_cols else (
                        "lh.time_recorded" if "time_recorded" in lh_cols else (
                            "lh.record" if "record" in lh_cols else "''"
                        )
                    )
                )

                placeholders = ",".join(["?"] * len(heat_event_nos))
                query = f"""
                    SELECT lh.event_no, lh.lane_no, p.student_id, p.english_name, p.class_name, p.house_code,
                           COALESCE({pos_col}, '--'), COALESCE({record_col}, '--'), COALESCE({score_col}, 0),
                           e.track_field, COALESCE(e.{e_std_col}, ''), COALESCE(e.{e_rec_col}, ''),
                           hp.partbonus, hp.stdbonus, hp.recbonus
                    FROM lane_heats lh
                    JOIN participants p ON TRIM(lh.student_id) = TRIM(p.student_id)
                    JOIN heats_program hp ON lh.event_no = hp.event_no
                    LEFT JOIN events e ON hp.event_code = e.event_code
                    WHERE lh.event_no IN ({placeholders})
                """
                params = list(heat_event_nos)
                
                if heat_filter and heat_filter != "All Heats":
                    selected_event_no = None
                    for ev_no, heat_str in event_no_to_heat_str.items():
                        if heat_str == heat_filter:
                            selected_event_no = ev_no
                            break
                    if selected_event_no is not None:
                        query += " AND lh.event_no = ?"
                        params.append(selected_event_no)
                
                query += " ORDER BY lh.event_no ASC, lh.lane_no ASC"
                try:
                    cursor.execute(query, params)
                    raw_rows = cursor.fetchall()
                    
                    for r in raw_rows:
                        heat_str = event_no_to_heat_str.get(r[0], f"Heat {r[0]}")
                        
                        athlete_record = str(r[7]).strip()
                        raw_db_score = r[8]
                        track_field = str(r[9]).upper()
                        is_track_evt = track_field != "F"
                        
                        standard_rec_str = r[10]
                        best_rec_str = r[11]
                        
                        cal_part_score = r[12]
                        cal_standard_score = r[13]
                        cal_break_record = r[14]
                        
                        # Determine if relay
                        cursor.execute("SELECT event_type, event_name FROM events WHERE event_code = (SELECT event_code FROM heats_program WHERE event_no = ?)", (r[0],))
                        evt_meta = cursor.fetchone()
                        is_relay = False
                        if evt_meta:
                            evt_type, evt_name = str(evt_meta[0]).lower(), str(evt_meta[1]).lower()
                            is_relay = "relay" in evt_type or "relay" in evt_name or "4x" in evt_name
                        
                        athlete_val = parse_record_to_float(athlete_record)
                        standard_val = parse_record_to_float(standard_rec_str)
                        best_val = parse_record_to_float(best_rec_str)
                        
                        try:
                            final_score = int(r[8])
                        except Exception:
                            final_score = r[8]

                        formatted_rec = format_record_value(athlete_record, is_track_evt)
                        self.current_rows.append((heat_str, r[1], r[2], r[3], r[4], r[5], r[6], formatted_rec, final_score))
                except Exception as e:
                    print("Heats Query failed:", e)

            # 2. Fetch Semi-Finals if "All Heats" is selected
            if heat_filter == "All Heats":
                cursor.execute("SELECT event_no, total_heats FROM semis_program WHERE event_code=? ORDER BY event_time ASC, event_no ASC", (event_code,))
                semis_list = cursor.fetchall()
                
                semis_event_no_to_heat_str = {}
                for idx, h_row in enumerate(semis_list, start=1):
                    tot_h = h_row[1] if h_row[1] else len(semis_list)
                    semis_event_no_to_heat_str[h_row[0]] = f"Semi {idx} of {tot_h}"
                    
                semis_event_nos = [h[0] for h in semis_list]
                if semis_event_nos:
                    placeholders_semis = ",".join(["?"] * len(semis_event_nos))
                    
                    cursor.execute("PRAGMA table_info(lane_semis);")
                    ls_cols = [row[1].lower() for row in cursor.fetchall()]
                    record_col_semis = "ls.result_time" if "result_time" in ls_cols else (
                        "ls.result" if "result" in ls_cols else (
                            "ls.time_recorded" if "time_recorded" in ls_cols else (
                                "ls.record" if "record" in ls_cols else "''"
                            )
                        )
                    )
                    pos_col_semis = "ls.position" if "position" in ls_cols else "''"
                    score_col_semis = "ls.score" if "score" in ls_cols else "0"

                    query_semis = f"""
                        SELECT ls.event_no, ls.lane_no, p.student_id, p.english_name, p.class_name, p.house_code,
                               COALESCE({pos_col_semis}, '--'), COALESCE({record_col_semis}, '--'), COALESCE({score_col_semis}, 0),
                               e.track_field, COALESCE(e.{e_std_col}, ''), COALESCE(e.{e_rec_col}, ''),
                               sp.partbonus, sp.stdbonus, sp.recbonus
                        FROM lane_semis ls
                        JOIN participants p ON TRIM(ls.student_id) = TRIM(p.student_id)
                        JOIN semis_program sp ON ls.event_no = sp.event_no
                        LEFT JOIN events e ON sp.event_code = e.event_code
                        WHERE ls.event_no IN ({placeholders_semis})
                        ORDER BY ls.event_no ASC, ls.lane_no ASC
                    """
                    try:
                        cursor.execute(query_semis, semis_event_nos)
                        raw_rows_semis = cursor.fetchall()
                        
                        for r in raw_rows_semis:
                            heat_str = semis_event_no_to_heat_str.get(r[0], f"Semi {r[0]}")
                            
                            athlete_record = str(r[7]).strip()
                            raw_db_score = r[8]
                            track_field = str(r[9]).upper()
                            is_track_evt = track_field != "F"
                            
                            standard_rec_str = r[10]
                            best_rec_str = r[11]
                            
                            cal_part_score = r[12]
                            cal_standard_score = r[13]
                            cal_break_record = r[14]
                            
                            # Determine if relay
                            cursor.execute("SELECT event_type, event_name FROM events WHERE event_code = (SELECT event_code FROM semis_program WHERE event_no = ?)", (r[0],))
                            evt_meta = cursor.fetchone()
                            is_relay = False
                            if evt_meta:
                                evt_type, evt_name = str(evt_meta[0]).lower(), str(evt_meta[1]).lower()
                                is_relay = "relay" in evt_type or "relay" in evt_name or "4x" in evt_name
                            
                            athlete_val = parse_record_to_float(athlete_record)
                            standard_val = parse_record_to_float(standard_rec_str)
                            best_val = parse_record_to_float(best_rec_str)
                            
                            try:
                                final_score = int(r[8])
                            except Exception:
                                final_score = r[8]

                            formatted_rec = format_record_value(athlete_record, is_track_evt)
                            self.current_rows.append((heat_str, r[1], r[2], r[3], r[4], r[5], r[6], formatted_rec, final_score))
                    except Exception as e:
                        print("Semis Query failed:", e)
                
        conn.close()
        
        self.tree["columns"] = self.current_headers
        for col in self.current_headers:
            self.tree.heading(col, text=col, anchor="center", command=lambda c=col: treeview_sort_column(self.tree, c, False))
            self.tree.column(col, anchor="center", width=120)
            
        for row in self.current_rows:
            self.tree.insert("", "end", values=tuple(("--" if val is None else val) for val in row))

    def on_grid_double_click(self, event):
        """Handles double-clicking on an athlete row to popup profile breakdown."""
        selected = self.tree.selection()
        if not selected:
            return
            
        if self.factor_combo.get() != "Athlete (Individual)" or self.scope_var.get() != "CROSS_EVENT":
            return
            
        vals = self.tree.item(selected[0])["values"]
        if not vals:
            return
            
        rank = vals[0]
        id_no = vals[1]
        student_id = vals[2]
        
        pop = tk.Toplevel(self)
        pop.title(f"🏅 Athlete Profile - {student_id}")
        pop.geometry("640x520")
        pop.configure(bg="#ffffff")
        pop.grab_set()
        
        tk.Label(pop, text=f"🏅 Athlete Performance Profile Detail", font=("Arial", 11, "bold"), bg="#2980b9", fg="white", pady=10).pack(fill="x")
        
        body = tk.Frame(pop, bg="#ffffff", padx=20, pady=15)
        body.pack(fill="both", expand=True)
        
        conn = get_connection()
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT english_name, gender, class_name, class_no, house_code, id_no, grade
            FROM participants 
            WHERE student_id = ?
        """, (student_id,))
        res = cursor.fetchone()
        
        name = res[0] if res and res[0] else "--"
        gender = res[1] if res and res[1] else "--"
        class_name = res[2] if res and res[2] else "--"
        class_no = res[3] if res and res[3] else "--"
        house = res[4] if res and res[4] else "--"
        db_id_no = res[5] if res and res[5] else id_no
        grade = res[6] if res and res[6] else "--"
        
        gender_display = gender
        if str(gender).upper() == "M": gender_display = "M (Male)"
        elif str(gender).upper() == "F": gender_display = "F (Female)"
        elif str(gender).upper() == "X": gender_display = "X (Open / Mixed)"
        
        demo_frame = tk.LabelFrame(body, text=" Athlete Demographic Profile ", font=("Arial", 8, "bold"), bg="#f8f9fa", fg="#7f8c8d", padx=10, pady=8)
        demo_frame.pack(fill="x", pady=(0, 15))
        
        tk.Label(demo_frame, text=f"Athlete Name: {name}", font=("Arial", 9, "bold"), bg="#f8f9fa", anchor="w").grid(row=0, column=0, sticky="w", pady=2)
        tk.Label(demo_frame, text=f"Overall Rank: {rank}", font=("Arial", 9, "bold"), bg="#f8f9fa", anchor="w").grid(row=0, column=1, sticky="w", padx=15, pady=2)
        
        tk.Label(demo_frame, text=f"ID No (id_no): {db_id_no}", font=("Arial", 9), bg="#f8f9fa", anchor="w").grid(row=1, column=0, sticky="w", pady=2)
        tk.Label(demo_frame, text=f"Student ID: {student_id}", font=("Arial", 9), bg="#f8f9fa", anchor="w").grid(row=1, column=1, sticky="w", padx=15, pady=2)
        
        tk.Label(demo_frame, text=f"Grade: {grade}", font=("Arial", 9), bg="#f8f9fa", anchor="w").grid(row=2, column=0, sticky="w", pady=2)
        tk.Label(demo_frame, text=f"Sex (Gender): {gender_display}", font=("Arial", 9), bg="#f8f9fa", anchor="w").grid(row=2, column=1, sticky="w", padx=15, pady=2)
        
        tk.Label(demo_frame, text=f"Class: {class_name} ({class_no})", font=("Arial", 9), bg="#f8f9fa", anchor="w").grid(row=3, column=0, sticky="w", pady=2)
        tk.Label(demo_frame, text=f"House: {house}", font=("Arial", 9), bg="#f8f9fa", anchor="w").grid(row=3, column=1, sticky="w", padx=15, pady=2)
        
        cursor.execute("PRAGMA table_info(lane_heats);")
        lh_cols = [row[1].lower() for row in cursor.fetchall()]
        has_pos = "position" in lh_cols
        has_score = "score" in lh_cols
        
        score_expr = "score" if has_score else (
            "CASE WHEN position = 1 THEN 10 WHEN position = 2 THEN 8 WHEN position = 3 THEN 6 WHEN position IS NOT NULL AND position != '' THEN 1 ELSE 0 END" if has_pos else "0"
        )
        
        record_col = "record" if "record" in lh_cols else (
            "result_time" if "result_time" in lh_cols else (
                "result" if "result" in lh_cols else (
                    "time_recorded" if "time_recorded" in lh_cols else "''"
                )
            )
        )
        prize_expr = "CASE WHEN position = 1 THEN 'Gold' WHEN position = 2 THEN 'Silver' WHEN position = 3 THEN 'Bronze' ELSE '' END" if has_pos else "''"

        prize_expr_semis = "CASE WHEN ls.position = 1 THEN 'Gold' WHEN ls.position = 2 THEN 'Silver' WHEN ls.position = 3 THEN 'Bronze' ELSE '' END" if has_pos else "''"
        
        query = f"""
            SELECT COALESCE(e.event_name, lh.event_no) as ev_name, 
                   lh.event_no, 
                   lh.lane_no, 
                   COALESCE(lh.position, '--') as pos, 
                   COALESCE({record_col}, '--') as rec,
                   COALESCE({prize_expr}, '') as prize,
                   COALESCE({score_expr}, 0) as pt,
                   COALESCE(lh.comment, '') as comment,
                   CASE WHEN UPPER(e.event_type) = 'F' OR UPPER(e.track_field) = 'F' THEN 'Field' ELSE 'Track' END as etype
            FROM lane_heats lh
            JOIN heats_program hp ON lh.event_no = hp.event_no
            JOIN events e ON hp.event_code = e.event_code
            WHERE TRIM(lh.student_id) = TRIM(?)
            UNION ALL
            SELECT COALESCE(e.event_name, ls.event_no) as ev_name, 
                   ls.event_no, 
                   ls.lane_no, 
                   COALESCE(ls.position, '--') as pos, 
                   COALESCE(ls.result_time, COALESCE(ls.record, '--')) as rec,
                   COALESCE({prize_expr_semis}, '') as prize,
                   COALESCE(ls.score, 0) as pt,
                   COALESCE(ls.comment, '') as comment,
                   CASE WHEN UPPER(e.event_type) = 'F' OR UPPER(e.track_field) = 'F' THEN 'Field' ELSE 'Track' END as etype
            FROM lane_semis ls
            JOIN semis_program sp ON ls.event_no = sp.event_no
            JOIN events e ON sp.event_code = e.event_code
            WHERE TRIM(ls.student_id) = TRIM(?)
            UNION ALL
            SELECT COALESCE(e.event_name, lf.event_no) as ev_name, 
                   lf.event_no, 
                   lf.lane_no, 
                   COALESCE(lf.position, '--') as pos, 
                   COALESCE({record_col}, '--') as rec,
                   COALESCE({prize_expr}, '') as prize,
                   COALESCE({score_expr}, 0) as pt,
                   COALESCE(lf.comment, '') as comment,
                   CASE WHEN UPPER(e.event_type) = 'F' OR UPPER(e.track_field) = 'F' THEN 'Field' ELSE 'Track' END as etype
            FROM lane_finals lf
            JOIN finals_program fp ON lf.event_no = fp.event_no
            JOIN events e ON fp.event_code = e.event_code
            WHERE TRIM(lf.student_id) = TRIM(?)
        """
        
        try:
            cursor.execute(query, (student_id, student_id, student_id))
            rows = cursor.fetchall()
            # For each run, let's map event_no to a chronological "Heat X of Y"
            mapped_rows = []
            for r in rows:
                ev_name, ev_no, lane_no, pos, rec, prize, pt, comment, etype = r
                cursor.execute("SELECT event_code FROM heats_program WHERE event_no=?", (ev_no,))
                ev_code_res = cursor.fetchone()
                if not ev_code_res:
                    cursor.execute("SELECT event_code FROM finals_program WHERE event_no=?", (ev_no,))
                    ev_code_res = cursor.fetchone()
                
                heat_str = "Final"
                if ev_code_res:
                    ev_code = ev_code_res[0]
                    cursor.execute("SELECT event_no, total_heats FROM heats_program WHERE event_code=? ORDER BY event_time ASC, event_no ASC", (ev_code,))
                    heats_list = cursor.fetchall()
                    for idx, h_row in enumerate(heats_list, start=1):
                        if h_row[0] == ev_no:
                            tot_h = h_row[1] if h_row[1] else len(heats_list)
                            heat_str = f"{idx} of {tot_h}"
                            break
                
                is_track = str(etype).upper() == "TRACK"
                formatted_rec = format_record_value(rec, is_track)
                # plus ** for marking the record breaking best record
                if comment and ("record" in str(comment).lower() or "break" in str(comment).lower()):
                    formatted_rec = f"**{formatted_rec}"
                    
                mapped_rows.append((ev_name, heat_str, lane_no, pos, formatted_rec, prize, pt))
        except Exception as e:
            print("Profile event details query failed:", e)
            mapped_rows = []
            
        conn.close()
        
        tk.Label(body, text="📝 Participated Events & Point Breakdown:", font=("Arial", 9, "bold"), bg="#ffffff", fg="#2c3e50").pack(anchor="w", pady=(0, 5))
        
        sub_tbl = ttk.Treeview(body, columns=("event_name", "heat_no", "lane_no", "position", "record", "prize", "score"), show="headings", height=8)
        sub_tbl.heading("event_name", text="Participated Event")
        sub_tbl.heading("heat_no", text="Heat No")
        sub_tbl.heading("lane_no", text="Lane")
        sub_tbl.heading("position", text="Position")
        sub_tbl.heading("record", text="Record")
        sub_tbl.heading("prize", text="Prize")
        sub_tbl.heading("score", text="Score (Points)")
        
        for c in ("event_name", "heat_no", "lane_no", "position", "record", "prize", "score"):
            sub_tbl.column(c, anchor="center", width=70)
        sub_tbl.column("event_name", width=180, anchor="w")
        sub_tbl.column("record", width=120, anchor="center")
        
        sub_tbl.pack(fill="both", expand=True)
        
        for r in mapped_rows:
            sub_tbl.insert("", "end", values=r)
            
        tk.Button(body, text="❌ Close Profile View", bg="#e74c3c", fg="white", font=("Arial", 9, "bold"), command=pop.destroy, cursor="hand2", pady=5).pack(fill="x", pady=(15, 0))

    def print_house_overall_championship(self):
        # Calculates scoring totals per House (Blue, Green, Red, Yellow) grouped by Grade & Sex
        conn = get_connection()
        cursor = conn.cursor()
        try:
            cursor.execute("PRAGMA table_info(lane_heats);")
            lh_cols = [row[1].lower() for row in cursor.fetchall()]
            has_pos = "position" in lh_cols
            has_score = "score" in lh_cols
            score_expr = "score" if has_score else (
                "CASE WHEN position = 1 THEN 10 WHEN position = 2 THEN 8 WHEN position = 3 THEN 6 WHEN position IS NOT NULL AND position != '' THEN 1 ELSE 0 END" if has_pos else "0"
            )

            # Fetch dynamic headings from database system_settings
            cursor.execute("SELECT setting_key, setting_value FROM system_settings")
            settings = dict(cursor.fetchall())
            school_name = settings.get("school_name", "CHRISTIAN ALLIANCE CHENG WING GEE COLLEGE")
            comp_title = settings.get("comp_title", "52th Sports Day")
            school_year = settings.get("school_year", "2026-2027")

            # Pull all house codes, grade codes, and genders
            cursor.execute("SELECT DISTINCT house_code FROM houses WHERE house_code IS NOT NULL AND house_code != '' ORDER BY house_code ASC")
            db_houses = [r[0] for r in cursor.fetchall()]
            if not db_houses:
                db_houses = ["Blue", "Green", "Red", "Yellow"]

            # Dynamic grades from grades table, excluding "Open" grades
            cursor.execute("SELECT DISTINCT grade_code FROM grades WHERE LOWER(grade_code) NOT LIKE '%open%' ORDER BY grade_code ASC")
            grades_list = [r[0] for r in cursor.fetchall()]
            if not grades_list:
                grades_list = ["Grade A", "Grade B", "Grade C"]

            # Initialize multidimensional score matrix
            house_scores = {}
            for h in db_houses:
                house_scores[h] = {}
                for g in grades_list:
                    house_scores[h][g] = {"M": 0.0, "F": 0.0}
            
            # Keep separate track of Open Grades
            open_scores = {h: 0.0 for h in db_houses}

            # Query heats scores (filtering on e.house_score = 1 OR e.self_score = 1)
            cursor.execute(f"""
                SELECT p.house_code, p.grade, p.gender, SUM(COALESCE(lh.{score_expr}, 0))
                FROM lane_heats lh
                JOIN participants p ON TRIM(lh.student_id) = TRIM(p.student_id)
                JOIN heats_program hp ON lh.event_no = hp.event_no
                JOIN events e ON hp.event_code = e.event_code
                WHERE p.house_code IS NOT NULL AND p.house_code != '' AND (e.house_score = 1 OR e.self_score = 1)
                GROUP BY p.house_code, p.grade, p.gender
            """)
            for h_code, grade, gender, pt in cursor.fetchall():
                normalized_house = next((h for h in db_houses if h.lower() in h_code.lower()), h_code)
                if normalized_house in db_houses:
                    if "open" in str(grade).lower():
                        open_scores[normalized_house] += float(pt)
                    else:
                        normalized_grade = next((g for g in grades_list if g.lower() in grade.lower() or grade.lower() in g.lower()), grade)
                        normalized_gender = "M" if str(gender).upper().startswith("M") else "F"
                        if normalized_grade in house_scores[normalized_house]:
                            house_scores[normalized_house][normalized_grade][normalized_gender] += float(pt)

            # Query semis scores (filtering on e.house_score = 1 OR e.self_score = 1 as configured)
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='lane_semis'")
            if cursor.fetchone():
                cursor.execute(f"""
                    SELECT p.house_code, p.grade, p.gender, SUM(COALESCE(ls.score, 0))
                    FROM lane_semis ls
                    JOIN participants p ON TRIM(ls.student_id) = TRIM(p.student_id)
                    JOIN semis_program sp ON ls.event_no = sp.event_no
                    JOIN events e ON sp.event_code = e.event_code
                    WHERE p.house_code IS NOT NULL AND p.house_code != '' AND (e.house_score = 1 OR e.self_score = 1)
                    GROUP BY p.house_code, p.grade, p.gender
                """)
                for h_code, grade, gender, pt in cursor.fetchall():
                    normalized_house = next((h for h in db_houses if h.lower() in h_code.lower()), h_code)
                    if normalized_house in db_houses:
                        if "open" in str(grade).lower():
                            open_scores[normalized_house] += float(pt)
                        else:
                            normalized_grade = next((g for g in grades_list if g.lower() in grade.lower() or grade.lower() in g.lower()), grade)
                            normalized_gender = "M" if str(gender).upper().startswith("M") else "F"
                            if normalized_grade in house_scores[normalized_house]:
                                house_scores[normalized_house][normalized_grade][normalized_gender] += float(pt)

            # Query finals scores (filtering on e.house_score = 1 OR e.self_score = 1 as configured)
            cursor.execute(f"""
                SELECT p.house_code, p.grade, p.gender, SUM(COALESCE(lf.{score_expr}, 0))
                FROM lane_finals lf
                JOIN participants p ON TRIM(lf.student_id) = TRIM(p.student_id)
                JOIN finals_program fp ON lf.event_no = fp.event_no
                JOIN events e ON fp.event_code = e.event_code
                WHERE p.house_code IS NOT NULL AND p.house_code != '' AND (e.house_score = 1 OR e.self_score = 1)
                GROUP BY p.house_code, p.grade, p.gender
            """)
            for h_code, grade, gender, pt in cursor.fetchall():
                normalized_house = next((h for h in db_houses if h.lower() in h_code.lower()), h_code)
                if normalized_house in db_houses:
                    if "open" in str(grade).lower():
                        open_scores[normalized_house] += float(pt)
                    else:
                        normalized_grade = next((g for g in grades_list if g.lower() in grade.lower() or grade.lower() in g.lower()), grade)
                        normalized_gender = "M" if str(gender).upper().startswith("M") else "F"
                        if normalized_grade in house_scores[normalized_house]:
                            house_scores[normalized_house][normalized_grade][normalized_gender] += float(pt)

            # Build HTML Layout matching PDF report design perfectly
            rows_html = ""
            total_cols = {"M": {}, "F": {}}
            for g in grades_list:
                total_cols["M"][g] = 0.0
                total_cols["F"][g] = 0.0
            overall_total = 0.0

            for h in db_houses:
                house_total = 0.0
                row_cells_html = f"<td style='padding:8px 5px; font-weight:bold; border:1px solid #333;'>{h}</td>"
                for g in grades_list:
                    bm = house_scores[h][g]["M"]
                    gf = house_scores[h][g]["F"]
                    tot = bm + gf
                    house_total += tot
                    
                    total_cols["M"][g] += bm
                    total_cols["F"][g] += gf
                    
                    row_cells_html += f"""
                        <td style='padding:6px; border:1px solid #333; text-align:center;'>{bm:.1f}</td>
                        <td style='padding:6px; border:1px solid #333; text-align:center;'>{gf:.1f}</td>
                        <td style='padding:6px; border:1px solid #333; text-align:center; font-weight:bold; background:#f9f9f9;'>{tot:.1f}</td>
                    """
                overall_total += house_total
                house_open_total = house_total + open_scores[h]
                row_cells_html += f"""
                    <td style='padding:8px 5px; border:1px solid #333; text-align:center; font-weight:bold; background:#e9ecef;'>{house_total:.1f}</td>
                    <td style='padding:8px 5px; border:1px solid #333; text-align:center; font-weight:bold; background:#e9ecef;'>{house_open_total:.1f}</td>
                """
                rows_html += f"<tr>{row_cells_html}</tr>"

            # Draw Totals row
            totals_row_html = "<td style='padding:8px 5px; font-weight:bold; border:1px solid #333; background:#e9ecef;'>Total</td>"
            grand_tot_af = 0.0
            for g in grades_list:
                t_bm = total_cols["M"][g]
                t_gf = total_cols["F"][g]
                t_tot = t_bm + t_gf
                grand_tot_af += t_tot
                totals_row_html += f"""
                    <td style='padding:6px; border:1px solid #333; text-align:center; font-weight:bold; background:#e9ecef;'>{t_bm:.1f}</td>
                    <td style='padding:6px; border:1px solid #333; text-align:center; font-weight:bold; background:#e9ecef;'>{t_gf:.1f}</td>
                    <td style='padding:6px; border:1px solid #333; text-align:center; font-weight:bold; background:#dee2e6;'>{t_tot:.1f}</td>
                """
            grand_tot_open_af = grand_tot_af + sum(open_scores.values())
            totals_row_html += f"""
                <td style='padding:8px 5px; border:1px solid #333; text-align:center; font-weight:bold; background:#dee2e6;'>{grand_tot_af:.1f}</td>
                <td style='padding:8px 5px; border:1px solid #333; text-align:center; font-weight:bold; background:#dee2e6;'>{grand_tot_open_af:.1f}</td>
            """
            rows_html += f"<tr>{totals_row_html}</tr>"

            # Create Prize Giving Memo list
            ranking_list = []
            for h in db_houses:
                tot_s = sum(house_scores[h][g]["M"] + house_scores[h][g]["F"] for g in grades_list) + open_scores[h]
                ranking_list.append((h, tot_s))
            ranking_list.sort(key=lambda x: x[1], reverse=True)
            
            memo_html = "<div style='font-family: Arial, sans-serif; margin-top: 30px; line-height: 1.6; font-size:11.5px; page-break-before: always; break-before: page;'>"
            memo_html += "<h2 style='text-align:center; font-size:16px; font-weight:bold; margin-bottom:15px;'>House Overall Championship Prize Giving Memo</h2>"
            
            # Dynamic grades joined string
            grades_joined_lbl = "".join([g.replace("Grade ", "") for g in grades_list])
            memo_html += f"<strong>House Overall Champion ({grades_joined_lbl} Grades)-- :</strong><br>"
            memo_html += " " + " &nbsp;&nbsp; ".join([f"({idx}) {h} House-{int(val)}" for idx, (h, val) in enumerate(ranking_list, start=1)]) + "<br><br>"
            
            memo_html += "<strong>House Overall Champion (All Grades)-- :</strong><br>"
            memo_html += " " + " &nbsp;&nbsp; ".join([f"({idx}) {h} House-{int(val)}" for idx, (h, val) in enumerate(ranking_list, start=1)]) + "<br><br>"

            for g in grades_list:
                g_rank = []
                for h in db_houses:
                    g_val = house_scores[h][g]["M"] + house_scores[h][g]["F"]
                    g_rank.append((h, g_val))
                g_rank.sort(key=lambda x: x[1], reverse=True)
                
                # Boys ranking
                b_rank = []
                for h in db_houses:
                    b_val = house_scores[h][g]["M"]
                    b_rank.append((h, b_val))
                b_rank.sort(key=lambda x: x[1], reverse=True)
                
                # Girls ranking
                g_girl_rank = []
                for h in db_houses:
                    g_girl_val = house_scores[h][g]["F"]
                    g_girl_rank.append((h, g_girl_val))
                g_girl_rank.sort(key=lambda x: x[1], reverse=True)

                g_short = g.replace("Grade ", "")
                memo_html += f"<strong>House Grade {g_short} Position...</strong>" + " &nbsp;&nbsp; ".join([f"({idx}) {h} House-{int(val)}" for idx, (h, val) in enumerate(g_rank, start=1)]) + "<br>"
                memo_html += f"<strong>House Boy {g_short} Grade Position....</strong>" + " &nbsp;&nbsp; ".join([f"({idx}) {h} House-{int(val)}" for idx, (h, val) in enumerate(b_rank, start=1)]) + "<br>"
                memo_html += f"<strong>House Girl {g_short} Grade Posit</strong>" + " &nbsp;&nbsp; ".join([f"({idx}) {h} House-{int(val)}" for idx, (h, val) in enumerate(g_girl_rank, start=1)]) + "<br><br>"
            memo_html += "</div>"

            # Dynamic thead headers:
            th_cols_html = ""
            th_sub_cols_html = ""
            for g in grades_list:
                th_cols_html += f'<th colspan="3">{g}</th>'
                th_sub_cols_html += '<th style="font-size:9px;">Boy</th><th style="font-size:9px;">Girl</th><th style="font-size:9px; background:#e9ecef;">Tot</th>'
            
            grades_joined_dash = "-".join([g.replace("Grade ", "") for g in grades_list])

            # Launch HTML report in browser
            import tempfile
            import webbrowser
            
            html_template = """<!DOCTYPE html>
            <html>
            <head>
                <meta charset="utf-8">
                <title>House Overall Championship by Grade and Sex</title>
                <style>
                    @page { size: A4 landscape; margin: 8mm 6mm; }
                    body { font-family: Arial, sans-serif; color: #111; margin: 0; padding: 20px; }
                    table, th, td { border: 1px solid #333; }
                    th { background:#f2f2f2; font-size:10px; font-weight:bold; }
                    td { font-size:9.5px; }
                    @media print { .no-print { display: none; } }
                </style>
            </head>
            <body>
                <div class="no-print" style="text-align:right; margin-bottom:15px;">
                    <button onclick="window.print()" style="font-weight:bold; padding:8px 18px; cursor:pointer; background:#107c41; color:white; border:none; border-radius:3px;">🖨️ Print Document / Save PDF</button>
                </div>
                
                <div style="display:flex; justify-content:space-between; align-items:flex-start; margin-bottom:10px;">
                    <span style="font-size:11px; font-weight:bold;">HOUSE_SEX_CHAM.DBF</span>
                    <div style="text-align:center;">
                        <h1 style="margin:0; font-size:16px;">__SCHOOL_NAME__</h1>
                        <h2 style="margin:4px 0; font-size:13.5px;">__COMP_TITLE__ (__SCHOOL_YEAR__)</h2>
                        <h3 style="margin:4px 0; font-size:12.5px; text-decoration:underline;">Heats Day House Overall Championship by Grade and Sex (combining all Open Scores already)</h3>
                    </div>
                    <span style="font-size:10px;">28/10/2026 12:46:43</span>
                </div>

                <table style="width:100%; border-collapse:collapse; table-layout:fixed; margin-top:15px;">
                    <thead>
                        <tr>
                            <th rowspan="2" style="width: 8%;">HOUSE</th>
                            __TH_COLS__
                            <th rowspan="2" style="width: 6.5%;">__GRADES_DASH__ Grade<br>Total Score</th>
                            <th rowspan="2" style="width: 6.5%;">Total Score<br>+ O Grades</th>
                        </tr>
                        <tr>
                            __TH_SUB_COLS__
                        </tr>
                    </thead>
                    <tbody>
                        __ROWS_HTML__
                    </tbody>
                </table>
                
                __MEMO_HTML__
                
                <script>window.onload = function() { window.print(); };</script>
            </body>
            </html>"""
            html_template = html_template.replace("__SCHOOL_NAME__", school_name)
            html_template = html_template.replace("__COMP_TITLE__", comp_title)
            html_template = html_template.replace("__SCHOOL_YEAR__", school_year)
            html_template = html_template.replace("__TH_COLS__", th_cols_html)
            html_template = html_template.replace("__TH_SUB_COLS__", th_sub_cols_html)
            html_template = html_template.replace("__GRADES_DASH__", grades_joined_dash)
            html_template = html_template.replace("__ROWS_HTML__", rows_html)
            html_template = html_template.replace("__MEMO_HTML__", memo_html)
            
            with tempfile.NamedTemporaryFile(delete=False, suffix=".html", mode="w", encoding="utf-8") as tmp:
                tmp.write(html_template)
                webbrowser.open(f"file://{os.path.abspath(tmp.name)}")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to generate House Overall report: {e}")
        finally:
            conn.close()

    def plot_scores_chart(self):
        """Displays score distribution bar chart based on report data, with standard Tkinter Canvas fallback if matplotlib is missing."""
        if not self.current_rows:
            messagebox.showwarning("Empty Report", "Please generate a report first before plotting the chart.")
            return
            
        labels = [str(row[1]) for row in self.current_rows]
        score_idx = 7 if self.factor_combo.get() == "Athlete (Individual)" else 2
        
        def parse_score(val):
            try:
                return float(str(val).replace("x", ""))
            except ValueError:
                return 0.0
                
        scores = [parse_score(row[score_idx]) for row in self.current_rows]

        # Filter out top 10 for better rendering
        labels = labels[:10]
        scores = scores[:10]

        try:
            import matplotlib.pyplot as plt
            
            # Create Plot
            fig, ax = plt.subplots(figsize=(6, 4))
            bars = ax.bar(labels, scores, color='#2980b9')
            
            # Styling
            ax.set_title(f"Score breakdown by {self.factor_combo.get()} (Top 10)", fontdict={'fontsize': 11, 'fontweight': 'bold'})
            ax.set_ylabel("Total Score (Points)", fontdict={'fontsize': 9})
            ax.set_xlabel(self.factor_combo.get(), fontdict={'fontsize': 9})
            ax.grid(axis='y', linestyle='--', alpha=0.7)
            
            for bar in bars:
                height = bar.get_height()
                ax.annotate(f'{height:.1f}' if height % 1 != 0 else f'{int(height)}',
                            xy=(bar.get_x() + bar.get_width() / 2, height),
                            xytext=(0, 3),
                            textcoords="offset points",
                            ha='center', va='bottom', fontsize=8)
                            
            plt.tight_layout()
            plt.show()
            
        except ImportError:
            # Display premium fallback chart via native Tkinter Canvas!
            pop = tk.Toplevel(self)
            pop.title(f"Performance Chart - {self.factor_combo.get()}")
            pop.geometry("720x520")
            pop.configure(bg="#f5f6fa")
            pop.grab_set()
            
            # Header Container
            header_frame = tk.Frame(pop, bg="#ffffff", pady=12, bd=1, relief="groove")
            header_frame.pack(fill="x")
            tk.Label(header_frame, text=f"📊 Score breakdown by {self.factor_combo.get()} (Top 10)", font=("Arial", 13, "bold"), bg="#ffffff", fg="#2f3542").pack()
            
            # Main Canvas
            canvas = tk.Canvas(pop, width=640, height=380, bg="#ffffff", bd=1, relief="solid", highlightthickness=0)
            canvas.pack(pady=15)
            
            # Draw professional thin grid lines in background
            max_score = max(scores) if scores else 10.0
            if max_score == 0: max_score = 10.0
            
            for i in range(5):
                y_val = max_score * (i / 4.0)
                y_pos = 320 - (i * 250 / 4)
                # Dashed light gray grid lines
                canvas.create_line(60, y_pos, 600, y_pos, fill="#f1f2f6", width=1)
                # Ticks
                canvas.create_line(56, y_pos, 60, y_pos, fill="#a4b0be", width=1)
                canvas.create_text(48, y_pos, text=f"{y_val:.1f}" if y_val % 1 != 0 else f"{int(y_val)}", font=("Arial", 8, "bold"), fill="#57606f", anchor="e")

            # Draw axes
            canvas.create_line(60, 320, 600, 320, fill="#2f3542", width=2) # X Axis
            canvas.create_line(60, 50, 60, 320, fill="#2f3542", width=2) # Y Axis
            
            # Modern Sports Day theme color palette for bars
            bar_colors = [
                "#f1c40f",  # 1st - Gold
                "#95a5a6",  # 2nd - Silver
                "#e67e22",  # 3rd - Bronze
                "#3498db",  # 4th - Soft Blue
                "#2ecc71",  # 5th - Emerald Green
                "#9b59b6",  # 6th - Amethyst Purple
                "#1abc9c",  # 7th - Turquoise
                "#34495e",  # 8th - Slate Blue
                "#e84118",  # 9th - Red
                "#2c3e50"   # 10th - Midnight Blue
            ]
                
            num_bars = len(labels)
            avail_width = 520
            bar_width = min(38, (avail_width / max(1, num_bars)) - 12)
            
            for idx, (lbl, val) in enumerate(zip(labels, scores)):
                # Distribute bar coordinates evenly
                cx = 95 + idx * (avail_width / max(1, num_bars))
                x0 = cx - bar_width/2
                x1 = cx + bar_width/2
                
                # Calculate Y position relative to max_score (height 250 pixels max)
                y_bar = 320 - (val * 250 / max_score)
                
                color = bar_colors[idx % len(bar_colors)]
                
                # Draw subtle Drop Shadow for each bar
                canvas.create_rectangle(x0+3, y_bar+3, x1+3, 320, fill="#f1f2f6", outline="", width=0)
                
                # Draw Bar with dynamic colors
                canvas.create_rectangle(x0, y_bar, x1, 320, fill=color, outline="#ffffff", width=1)
                
                # Draw clean label
                label_txt = lbl
                if len(label_txt) > 14:
                    label_txt = label_txt[:12] + ".."
                canvas.create_text(cx, 330, text=label_txt, font=("Arial", 8, "bold"), fill="#2f3542", anchor="n")
                
                # Draw Value atop the bar in a bold format
                canvas.create_text(cx, y_bar - 8, text=f"{val:.1f}" if val % 1 != 0 else f"{int(val)}", font=("Arial", 9, "bold"), fill="#2f3542", anchor="s")

            tk.Button(pop, text="Close Chart Console", bg="#2f3542", fg="white", font=("Arial", 9, "bold"), padx=15, pady=6, command=pop.destroy, cursor="hand2").pack(pady=10)

    def export_csv(self):
        if not self.current_rows:
            messagebox.showwarning("Empty Grid", "No report rows to export.")
            return
            
        save_path = filedialog.asksaveasfilename(
            defaultextension=".csv",
            filetypes=[("CSV File", "*.csv")],
            initialfile=f"dynamic_analysis_{self.factor_combo.get().replace(' ', '_')}.csv"
        )
        if not save_path:
            return
            
        try:
            with open(save_path, "w", newline="", encoding="utf-8-sig") as f:
                writer = csv.writer(f)
                writer.writerow(self.current_headers)
                for r in self.current_rows:
                    writer.writerow(r)
            messagebox.showinfo("Export Successful", f"Saved successfully to: {save_path}")
        except Exception as e:
            messagebox.showerror("Export Failed", f"Failed to save csv file. Error: {e}")
