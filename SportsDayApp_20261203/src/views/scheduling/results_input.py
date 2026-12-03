"""
Module: Heats Results Input Grid Window
Path: src/views/scheduling/results_input.py
"""

import sqlite3
import tkinter as tk
from tkinter import messagebox, ttk
import re
from src.database.connection import get_connection
from src.views.scheduling.print_preview import open_print_preview_dialog

def migrate_results_tables():
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("PRAGMA table_info(grades)")
        grades_cols = [r[1].lower() for r in cursor.fetchall()]
        if "grade_code" not in grades_cols:
            cursor.execute("ALTER TABLE grades ADD COLUMN grade_code TEXT")
            
        cursor.execute("PRAGMA table_info(lane_heats)")
        lh_cols = [r[1].lower() for r in cursor.fetchall()]
        columns_to_add = {
            "position": "INTEGER DEFAULT NULL",
            "record": "TEXT DEFAULT NULL",
            "score": "INTEGER DEFAULT NULL",
            "comment": "TEXT DEFAULT NULL"
        }
        for col, col_def in columns_to_add.items():
            if col not in lh_cols:
                cursor.execute(f"ALTER TABLE lane_heats ADD COLUMN {col} {col_def}")
                
        cursor.execute("PRAGMA table_info(lane_finals)")
        lf_cols = [r[1].lower() for r in cursor.fetchall()]
        for col, col_def in columns_to_add.items():
            if col not in lf_cols:
                cursor.execute(f"ALTER TABLE lane_finals ADD COLUMN {col} {col_def}")
                
        # Alter lane_heats and lane_finals to add record2 column dynamically for 2nd best field attempts
        cursor.execute("PRAGMA table_info(lane_heats)")
        lh_cols2 = [r[1].lower() for r in cursor.fetchall()]
        if "record2" not in lh_cols2:
            cursor.execute("ALTER TABLE lane_heats ADD COLUMN record2 TEXT DEFAULT NULL")
            
        cursor.execute("PRAGMA table_info(lane_finals)")
        lf_cols2 = [r[1].lower() for r in cursor.fetchall()]
        if "record2" not in lf_cols2:
            cursor.execute("ALTER TABLE lane_finals ADD COLUMN record2 TEXT DEFAULT NULL")
                
        conn.commit()
    except Exception as e:
        print("Scoring migration failed:", e)
    finally:
        conn.close()


def is_field_event(evt_type, evt_name, evt_code):
    evt_type = str(evt_type or "").strip().upper()
    evt_name = str(evt_name or "").strip().lower()
    evt_code = str(evt_code or "").strip().lower()
    
    # 1. Check type explicitly
    if "FIELD" in evt_type or evt_type.startswith("F"):
        return True
        
    # 2. Check English and Chinese terms for field events in name
    field_terms = [
        "jump", "throw", "put", "javelin", "discus", "shot put", "vault",
        "跳高", "跳遠", "三級跳", "鉛球", "鐵餅", "標槍", "撐竿跳", "田賽"
    ]
    if any(term in evt_name for term in field_terms):
        return True
        
    # 3. Check clean alphabetical code prefix
    code_clean = re.sub(r'[^a-z]', '', evt_code)
    if any(code_clean.startswith(prefix) for prefix in ["fl", "hj", "lj", "tj", "sp", "dt", "jt", "pv"]):
        return True
        
    return False

def format_record_value(raw_val, is_track):
    if not raw_val or str(raw_val).strip() in ('', '', 'None'):
        return ""

    val_str = str(raw_val).strip()

    if is_track:
        try:
            if re.match(r"^\d{2}:\d{2}\.\d{2}$", val_str):
                return val_str
            if "'" in val_str:
                parts = val_str.split("'")
                minutes = int(parts[0])
                rest = parts[1].split(".")
                seconds = int(rest[0])
                centiseconds = int(rest[1]) if len(rest) > 1 else 0
                return f"{minutes:02d}:{seconds:02d}.{centiseconds:02d}"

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
        parts = re.split(r"[/,;]+", val_str)
        if len(parts) == 1:
            num_matches = re.findall(r"\d+\.?\d*", val_str)
            if len(num_matches) >= 2:
                parts = num_matches[:2]
        
        cleaned_parts = []
        for p in parts:
            p_clean = re.sub(r"[^\d.]", "", p).strip()
            if p_clean:
                try:
                    val_float = float(p_clean)
                    cleaned_parts.append(f"{val_float:.2f} m")
                except ValueError:
                    pass
        if cleaned_parts:
            return " / ".join(cleaned_parts)
        return val_str

def parse_record_to_float(val_str):
    if not val_str or str(val_str).strip() in ('', '', 'None'):
        return None
    val_str = str(val_str).strip().lower()
    
    # Check for track time
    if ":" in val_str or "'" in val_str:
        try:
            if "'" in val_str:
                parts = val_str.split("'")
                if len(parts) == 2:
                    if "." in parts[1]:
                        return (float(parts[0]) * 60 + float(parts[1]), 0.0)
                    else:
                        return (float(parts[0]) + float(parts[1]) / 100.0, 0.0)
            elif ":" in val_str:
                parts = val_str.split(":")
                if len(parts) == 2:
                    return (float(parts[0]) * 60 + float(parts[1]), 0.0)
                elif len(parts) == 3:
                    return (float(parts[0]) * 3600 + float(parts[1]) * 60 + float(parts[2]), 0.0)
        except Exception:
            pass
            
    parts = re.split(r"[/,;]+", val_str)
    if len(parts) == 1:
        num_matches = re.findall(r"\d+\.?\d*", val_str)
        if len(num_matches) >= 2:
            parts = num_matches[:2]
            
    floats = []
    for p in parts:
        p_clean = re.sub(r"[^\d.]", "", p).strip()
        if p_clean:
            try:
                floats.append(float(p_clean))
            except ValueError:
                pass
    if len(floats) == 1:
        return (floats[0], 0.0)
    elif len(floats) >= 2:
        return (floats[0], floats[1])
        
    try:
        val_clean = re.sub(r"[^\d.]", "", val_str)
        if val_clean:
            return (float(val_clean), 0.0)
    except Exception:
        pass
        
    return None

class ResultsInputWindow(tk.Toplevel):
    def __init__(self, parent, day_type, p_table, l_table):
        super().__init__(parent)
        self.day_type = day_type
        self.p_table = p_table
        self.l_table = l_table

        migrate_results_tables()

        self.title(f"Input {self.day_type} Day Event Results")
        self.geometry("1200x650")
        self.configure(bg="#ffffff")
        self.grab_set()

        tk.Label(
            self, text=f"Input {self.day_type} Day Event Results Terminal", 
            font=("Arial", 11, "bold"), bg="#2980b9", fg="white", pady=8
        ).pack(fill="x")
        
        workspace = tk.Frame(self, bg="#ffffff")
        workspace.pack(fill="both", expand=True, padx=15, pady=10)
        workspace.grid_columnconfigure(0, weight=1)
        workspace.grid_columnconfigure(1, weight=3)
        workspace.grid_rowconfigure(0, weight=1)

        left_frm = tk.LabelFrame(workspace, text=" Scheduled Program ", bg="#ffffff", font=("Arial", 9, "bold"))
        left_frm.grid(row=0, column=0, sticky="nsew", padx=(0, 10))

        self.prog_tree = ttk.Treeview(left_frm, columns=("no", "time", "code"), show="headings", height=15)
        self.prog_tree.heading("no", text="Event No")
        self.prog_tree.heading("time", text="Time")
        self.prog_tree.heading("code", text="Event Code")
        for c in ("no", "time", "code"):
            self.prog_tree.column(c, anchor="center", width=80)
        self.prog_tree.pack(fill="both", expand=True, padx=5, pady=5)

        right_frm = tk.LabelFrame(workspace, text=" Input Results (Spreadsheet Table - Edit Cell Directly & Press Enter to Save) ", bg="#ffffff", font=("Arial", 9, "bold"))
        right_frm.grid(row=0, column=1, sticky="nsew")

        canvas = tk.Canvas(right_frm, bg="#ffffff", bd=0, highlightthickness=0)
        scroll_y = ttk.Scrollbar(right_frm, orient="vertical", command=canvas.yview)
        scroll_x = ttk.Scrollbar(right_frm, orient="horizontal", command=canvas.xview)
        
        self.grid_container = tk.Frame(canvas, bg="#ffffff")
        self.grid_container_win = canvas.create_window((0, 0), window=self.grid_container, anchor="nw")
        
        self.grid_container.bind(
            "<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
        )
        
        canvas.configure(yscrollcommand=scroll_y.set, xscrollcommand=scroll_x.set)
        
        canvas.grid(row=0, column=0, sticky="nsew", padx=5, pady=5)
        scroll_y.grid(row=0, column=1, sticky="ns")
        scroll_x.grid(row=1, column=0, sticky="ew")
        
        right_frm.grid_rowconfigure(0, weight=1)
        right_frm.grid_columnconfigure(0, weight=1)

        def _on_mouse_wheel(event):
            if event.delta:
                canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
            elif event.num == 4:
                canvas.yview_scroll(-1, "units")
            elif event.num == 5:
                canvas.yview_scroll(1, "units")

        canvas.bind("<Enter>", lambda e: canvas.bind_all("<MouseWheel>", _on_mouse_wheel))
        canvas.bind("<Leave>", lambda e: canvas.unbind_all("<MouseWheel>"))

        self.prog_tree.bind("<<TreeviewSelect>>", self.load_results_grid)
        self.refresh_program_sidebar()

        btn_frm = tk.LabelFrame(self, text=" Action Operations Controls ", bg="#ffffff", font=("Arial", 9, "bold"))
        btn_frm.pack(fill="x", padx=15, pady=10)
        
        tk.Button(btn_frm, text="🖨️ Print Results (by Lane No.)", bg="#1abc9c", fg="white", font=("Arial", 8, "bold"), command=self.print_by_lane, cursor="hand2").pack(side="left", padx=5, pady=8)
        tk.Button(btn_frm, text="🖨️ Print Results (by Position)", bg="#3498db", fg="white", font=("Arial", 8, "bold"), command=self.print_by_position, cursor="hand2").pack(side="left", padx=5, pady=8)
        tk.Button(btn_frm, text="⚙️ Records, Standards & Position Settings", bg="#8e44ad", fg="white", font=("Arial", 8, "bold"), command=self.open_records_standards_settings, cursor="hand2").pack(side="left", padx=5, pady=8)

    def refresh_program_sidebar(self):
        for item in self.prog_tree.get_children():
            self.prog_tree.delete(item)
        conn_ref = get_connection()
        cursor_ref = conn_ref.cursor()
        cursor_ref.execute(f"SELECT event_no, event_time, event_code FROM {self.p_table} ORDER BY event_time ASC, event_no ASC")
        for r in cursor_ref.fetchall():
            self.prog_tree.insert("", "end", values=(f"{r[0]:03d}", r[1] or "09:00", r[2] or ""), tags=(r[0],))
        conn_ref.close()

    def load_results_grid(self, event=None):
        selected = self.prog_tree.selection()
        if not selected:
            return
        p_id = self.prog_tree.item(selected[0], "tags")[0]
        
        for child in self.grid_container.winfo_children():
            child.destroy()
            
        try:
            conn_l = get_connection()
            cursor_l = conn_l.cursor()
            
            cursor_l.execute(f"SELECT event_code, total_heats FROM {self.p_table} WHERE event_no=?", (p_id,))
            p_info = cursor_l.fetchone()
            ev_code = p_info[0] if p_info else ""
            tot_heats = p_info[1] if (p_info and p_info[1]) else 1

            cursor_l.execute(f"SELECT event_no FROM {self.p_table} WHERE event_code=? ORDER BY event_time ASC, event_no ASC", (ev_code,))
            code_events = [row[0] for row in cursor_l.fetchall()]
            current_order = (code_events.index(int(p_id)) + 1) if int(p_id) in code_events else 1
            heat_order_txt = f"{current_order} of {tot_heats}"

            cursor_l.execute("SELECT setting_key, setting_value FROM system_settings")
            settings = dict(cursor_l.fetchall())
            absent_score = settings.get("absence_penalty", "-1.0")

            try:
                p_id_val = int(p_id)
            except ValueError:
                p_id_val = p_id

            # Check if record2 column exists
            cursor_l.execute(f"PRAGMA table_info({self.l_table})")
            tbl_cols = [row[1].lower() for row in cursor_l.fetchall()]
            rec2_col_sql = "l.record2" if "record2" in tbl_cols else "NULL"

            cursor_l.execute(f"""
                SELECT l.id, l.heat_no, l.lane_no, p.id_no, p.class_name, p.class_no, 
                       p.student_id, p.english_name, p.house_code, l.position, l.record, l.comment,
                       l.score, {rec2_col_sql}
                FROM {self.l_table} l
                LEFT JOIN participants p ON l.student_id = p.student_id
                WHERE l.event_no = ?
                ORDER BY l.heat_no ASC, l.lane_no ASC
            """, (p_id_val,))
            
            rows = cursor_l.fetchall()
            
            cursor_l.execute("SELECT event_type, standard_score, record_holder, event_name FROM events WHERE event_code = ?", (ev_code,))
            ev_tf_res = cursor_l.fetchone()
            is_track_evt = True
            standard_str = ""
            best_str = ""
            if ev_tf_res:
                is_track_evt = not is_field_event(ev_tf_res[0], ev_tf_res[3], ev_code)
                standard_str = ev_tf_res[1] or ""
                best_str = ev_tf_res[2] or ""

            if not is_track_evt:
                headers = ["No. of heats order", "Lane", "ID.No", "Class", "No.", "Student ID", "Athlete Name", "House Code", "Position", "Record", "2nd Record", "Score", "Comment"]
            else:
                headers = ["No. of heats order", "Lane", "ID.No", "Class", "No.", "Student ID", "Athlete Name", "House Code", "Position", "Record", "Score", "Comment"]
            for col_idx, h in enumerate(headers):
                lbl = tk.Label(self.grid_container, text=h, font=("Arial", 9, "bold"), bg="#f2f2f2", fg="#2c3e50", relief="groove", borderwidth=1, padx=8, pady=6)
                lbl.grid(row=0, column=col_idx, sticky="nsew")

            for row_idx, r in enumerate(rows, start=1):
                res_db_id = r[0]
                pos_val = r[9]
                rec_val = r[10]
                score_val = r[12]
                rec2_val = r[13] if len(r) > 13 else None

                if pos_val is None or pos_val == 0:
                    pos_str = "Absent"
                elif pos_val == -1:
                    pos_str = "Absent (Pen)"
                else:
                    pos_str = str(pos_val)

                if pos_val is None or pos_val == 0 or pos_val == -1:
                    score_str = str(absent_score)
                else:
                    score_str = str(score_val) if score_val is not None else ""

                formatted_rec = format_record_value(rec_val, is_track_evt)

                athlete_val = parse_record_to_float(formatted_rec)
                standard_val = parse_record_to_float(standard_str)
                best_val = parse_record_to_float(best_str)
                
                comment_txt = r[11] or ""
                is_special = False
                
                if athlete_val is not None:
                    if best_val is not None:
                        if is_track_evt:
                            if athlete_val < best_val:
                                comment_txt = "**New Record**"
                                is_special = True
                        else:
                            if athlete_val > best_val:
                                comment_txt = "**New Record**"
                                is_special = True
                    
                    if not is_special and standard_val is not None:
                        if is_track_evt:
                            if athlete_val <= standard_val:
                                comment_txt = "**Standard**"
                                is_special = True
                        else:
                            if athlete_val >= standard_val:
                                comment_txt = "**Standard**"
                                is_special = True

                read_only_vals = [
                    heat_order_txt, r[2], r[3] or "", r[4] or "", r[5] or "",
                    r[6] or "", r[7] or "", r[8] or ""
                ]
                for col_idx, val in enumerate(read_only_vals):
                    lbl = tk.Label(self.grid_container, text=str(val), font=("Arial", 9), fg="#000000", bg="#ffffff", relief="groove", borderwidth=1, padx=8, pady=5)
                    lbl.grid(row=row_idx, column=col_idx, sticky="nsew")

                # Position Entry (column 8)
                pos_entry = tk.Entry(self.grid_container, font=("Arial", 9), width=10, justify="center", bd=1, relief="solid")
                pos_entry.insert(0, pos_str)
                pos_entry.grid(row=row_idx, column=8, padx=2, pady=2, sticky="nsew")
                pos_entry.bind("<FocusOut>", lambda e, rid=res_db_id, entry=pos_entry: self.save_inline_grid_value(rid, "pos", entry.get()))
                pos_entry.bind("<Return>", lambda e, rid=res_db_id, entry=pos_entry: self.save_inline_grid_value(rid, "pos", entry.get()))

                # 1st Record Entry (column 9)
                rec_entry = tk.Entry(self.grid_container, font=("Arial", 9), width=12, justify="center", bd=1, relief="solid")
                rec_entry.insert(0, formatted_rec)
                rec_entry.grid(row=row_idx, column=9, padx=2, pady=2, sticky="nsew")
                rec_entry.bind("<FocusOut>", lambda e, rid=res_db_id, entry=rec_entry: self.save_inline_grid_value(rid, "rec", entry.get()))
                rec_entry.bind("<Return>", lambda e, rid=res_db_id, entry=rec_entry: self.save_inline_grid_value(rid, "rec", entry.get()))

                if not is_track_evt:
                    formatted_rec2 = format_record_value(rec2_val, False)
                    rec2_entry = tk.Entry(self.grid_container, font=("Arial", 9), width=12, justify="center", bd=1, relief="solid")
                    rec2_entry.insert(0, formatted_rec2)
                    rec2_entry.grid(row=row_idx, column=10, padx=2, pady=2, sticky="nsew")
                    rec2_entry.bind("<FocusOut>", lambda e, rid=res_db_id, entry=rec2_entry: self.save_inline_grid_value(rid, "rec2", entry.get()))
                    rec2_entry.bind("<Return>", lambda e, rid=res_db_id, entry=rec2_entry: self.save_inline_grid_value(rid, "rec2", entry.get()))
                    score_col = 11
                    comment_col = 12
                else:
                    score_col = 10
                    comment_col = 11

                # Score Entry
                score_entry = tk.Entry(self.grid_container, font=("Arial", 9), width=10, justify="center", bd=1, relief="solid")
                score_entry.insert(0, score_str)
                score_entry.grid(row=row_idx, column=score_col, padx=2, pady=2, sticky="nsew")
                score_entry.bind("<FocusOut>", lambda e, rid=res_db_id, entry=score_entry: self.save_inline_grid_value(rid, "score", entry.get()))
                score_entry.bind("<Return>", lambda e, rid=res_db_id, entry=score_entry: self.save_inline_grid_value(rid, "score", entry.get()))

                # Comment Label
                if is_special:
                    comment_lbl = tk.Label(self.grid_container, text=comment_txt, font=("Arial", 9, "bold"), fg="red", bg="#ffffff", relief="groove", borderwidth=1, padx=8, pady=5)
                else:
                    comment_lbl = tk.Label(self.grid_container, text=comment_txt, font=("Arial", 9), fg="#000000", bg="#ffffff", relief="groove", borderwidth=1, padx=8, pady=5)
                comment_lbl.grid(row=row_idx, column=comment_col, sticky="nsew")

            conn_l.close()
        except Exception as ex:
            import traceback
            tb = traceback.format_exc()
            print("Error loading results grid:", tb)
            messagebox.showerror("Error", f"Failed to load participants:\n{ex}\n\nTraceback:\n{tb}", parent=self)

    def save_inline_grid_value(self, res_db_id, column_name, new_val):
        self.update_single_cell_in_db(res_db_id, column_name, new_val)

    def print_by_lane(self):
        selected = self.prog_tree.selection()
        if not selected:
            messagebox.showwarning("Selection Required", "Please select an event from the Scheduled Program first.", parent=self)
            return
        p_id = self.prog_tree.item(selected[0], "tags")[0]
        
        open_print_preview_dialog(
            document_name="result_input_Lane",
            p_table=self.p_table,
            day_type=self.day_type,
            event_no=p_id,
            sort_by="lane"
        )

    def print_by_position(self):
        selected = self.prog_tree.selection()
        if not selected:
            messagebox.showwarning("Selection Required", "Please select an event from the Scheduled Program first.", parent=self)
            return
        p_id = self.prog_tree.item(selected[0], "tags")[0]
        
        open_print_preview_dialog(
            document_name="result_input_Pos",
            p_table=self.p_table,
            day_type=self.day_type,
            event_no=p_id,
            sort_by="position"
        )

    def open_records_standards_settings(self):
        RecordsStandardsSettingsWindow(self)

    def update_single_cell_in_db(self, res_db_id, column_name, new_val):
        conn = get_connection()
        cursor = conn.cursor()
        try:
            cursor.execute(f"SELECT event_no FROM {self.l_table} WHERE id=?", (res_db_id,))
            event_no_row = cursor.fetchone()
            if not event_no_row:
                conn.close()
                return
            event_no = event_no_row[0]

            db_column = {
                "pos": "position",
                "rec": "record",
                "rec2": "record2",
                "score": "score",
                "comment": "comment"
            }.get(column_name)
            
            if not db_column:
                conn.close()
                return

            cursor.execute("SELECT event_type, event_name, event_code FROM events WHERE event_code = (SELECT event_code FROM " + self.p_table + " WHERE event_no = ?)", (event_no,))
            temp_res = cursor.fetchone()
            is_track_evt = True
            if temp_res:
                is_track_evt = not is_field_event(temp_res[0], temp_res[1], temp_res[2])

            if db_column == "position":
                val_upper = new_val.upper()
                if "ABSENT" in val_upper:
                    if "PEN" in val_upper or "-1" in val_upper:
                        pos_val = -1
                    else:
                        pos_val = 0
                elif not new_val or new_val == "":
                    pos_val = None
                else:
                    try:
                        pos_val = int(new_val)
                    except ValueError:
                        messagebox.showerror("Error", "Please input an integer for position ranking (or 'Absent', 'Absent (Pen)').", parent=self)
                        conn.close()
                        return
                cursor.execute(f"UPDATE {self.l_table} SET position=? WHERE id=?", (pos_val, res_db_id))
                
            elif db_column in ("record", "record2"):
                if db_column == "record":
                    rec_val = format_record_value(new_val, is_track_evt) if new_val else None
                    cursor.execute(f"UPDATE {self.l_table} SET record=? WHERE id=?", (rec_val, res_db_id))
                else:
                    rec2_val = format_record_value(new_val, is_track_evt) if new_val else None
                    cursor.execute(f"UPDATE {self.l_table} SET record2=? WHERE id=?", (rec2_val, res_db_id))
                
                cursor.execute(f"SELECT id, record, record2 FROM {self.l_table} WHERE event_no = ?", (event_no,))
                all_lanes = cursor.fetchall()
                
                valid_lanes = []
                for r_id, r_rec, r_rec2 in all_lanes:
                    p1 = parse_record_to_float(r_rec)
                    p2 = parse_record_to_float(r_rec2)
                    if p1 is not None:
                        f1 = p1[0] if isinstance(p1, tuple) else p1
                        f2 = p2[0] if isinstance(p2, tuple) else (p2 or 0.0)
                        valid_lanes.append((r_id, (f1, f2)))
                
                valid_lanes.sort(key=lambda x: x[1], reverse=not is_track_evt)
                
                for rank, (r_id, parsed_tuple) in enumerate(valid_lanes, start=1):
                    cursor.execute(f"UPDATE {self.l_table} SET position=? WHERE id=?", (rank, r_id))
                    
                valid_ids = {x[0] for x in valid_lanes}
                for r_id, r_rec, r_rec2 in all_lanes:
                    if r_id not in valid_ids:
                        cursor.execute(f"UPDATE {self.l_table} SET position=0 WHERE id=?", (r_id,))
                
            elif db_column == "score":
                if not new_val or new_val == "":
                    score_val = None
                else:
                    try:
                        score_val = int(float(new_val))
                    except ValueError:
                        messagebox.showerror("Error", "Please input an integer for Score.", parent=self)
                        conn.close()
                        return
                cursor.execute(f"UPDATE {self.l_table} SET score=? WHERE id=?", (score_val, res_db_id))
                
            elif db_column == "comment":
                comment_val = new_val if new_val else None
                cursor.execute(f"UPDATE {self.l_table} SET comment=? WHERE id=?", (comment_val, res_db_id))

            conn.commit()

            self.recalculate_scores_for_event(cursor, event_no)
            conn.commit()
            conn.close()
            
            self.load_results_grid()
            
        except Exception as e:
            import traceback
            print("Error in inline database update:", traceback.format_exc())
            conn.close()

    def recalculate_scores_for_event(self, cursor, event_no):
        cursor.execute("SELECT setting_key, setting_value FROM system_settings")
        settings = dict(cursor.fetchall())
        
        cursor.execute(f"""
            SELECT lh.id, lh.position, lh.record, p.student_id, p.english_name, p.id_no
            FROM {self.l_table} lh
            LEFT JOIN participants p ON lh.student_id = p.student_id
            WHERE lh.event_no=?
        """, (event_no,))
        rows = cursor.fetchall()
        
        for res_db_id, pos_val, rec_val, student_id, english_name, id_no in rows:
            cursor.execute("SELECT COALESCE(hp.partbonus, 1), COALESCE(hp.stdbonus, 1), COALESCE(hp.recbonus, 1), e.event_type, e.event_name, e.standard_score, e.record_holder, COALESCE(hp.isfinal, 0), e.record_athlete, COALESCE(hp.extra_bonus, 1.0), e.event_code FROM " + self.l_table + " l JOIN " + self.p_table + " hp ON l.event_no = hp.event_no LEFT JOIN events e ON hp.event_code = e.event_code WHERE l.id = ?", (res_db_id,))
            cfg = cursor.fetchone()
            
            if cfg:
                cal_part, cal_std, cal_break = cfg[0], cfg[1], cfg[2]
                standard_str = cfg[5]
                best_str = cfg[6]
                is_straight_final = cfg[7]
                record_athlete = cfg[8]
                extra_bonus = float(cfg[9]) if cfg[9] is not None else 1.0
                
                is_track_evt_cfg = True
                is_relay = False
                if cfg[3]:
                    is_track_evt_cfg = not is_field_event(cfg[3], cfg[4], cfg[10])
                    is_relay = "relay" in str(cfg[3]).lower() or "relay" in str(cfg[4]).lower() or "4x" in str(cfg[4]).lower()

                calculated_score = 0.0
                
                if pos_val is None or pos_val == 0 or pos_val == -1:
                    calculated_score = float(settings.get("absence_penalty", "-1.0"))
                else:
                    if cal_part == 1:
                        part_bonus_val = float(settings.get("bonus_participation", "1.0"))
                        if is_relay:
                            calculated_score += part_bonus_val * extra_bonus
                        else:
                            calculated_score += part_bonus_val
                        
                    if is_straight_final == 1:
                        cursor.execute("SELECT position_score FROM position_lane_settings WHERE position=?", (pos_val,))
                        pos_score_row = cursor.fetchone()
                        pos_score = float(pos_score_row[0]) if pos_score_row else 0.0
                    else:
                        pos_score = 0.0
                    calculated_score += pos_score
                    
                    athlete_val = parse_record_to_float(rec_val)
                    standard_val = parse_record_to_float(standard_str)
                    best_val = parse_record_to_float(best_str)
                    
                    std_score = 0.0
                    if cal_std == 1 and standard_val is not None and athlete_val is not None:
                        std_key = "std_score_heats" if "heat" in self.p_table.lower() else "std_score_finals"
                        if is_track_evt_cfg:
                            if athlete_val <= standard_val:
                                std_score = float(settings.get(std_key, "1.0"))
                        else:
                            if athlete_val >= standard_val:
                                std_score = float(settings.get(std_key, "1.0"))
                                
                    record_score = 0.0
                    
                    is_current_athlete_holder = False
                    if record_athlete:
                        athlete_name_clean = str(english_name).strip().lower() if english_name else ""
                        athlete_sid_clean = str(student_id).strip().lower() if student_id else ""
                        athlete_idno_clean = str(id_no).strip().lower() if id_no else ""
                        holder_val = str(record_athlete).strip().lower()
                        if (athlete_name_clean and athlete_name_clean in holder_val) or \
                           (athlete_sid_clean and athlete_sid_clean in holder_val) or \
                           (athlete_idno_clean and athlete_idno_clean in holder_val):
                            is_current_athlete_holder = True

                    if cal_break == 1 and best_val is not None and athlete_val is not None:
                        break_key = "record_break_heats" if "heat" in self.p_table.lower() else "record_break_finals"
                        even_key = "record_even_heats" if "heat" in self.p_table.lower() else "record_even_finals"
                        
                        is_rec_break = False
                        is_rec_even = False
                        
                        if is_track_evt_cfg:
                            if athlete_val < best_val:
                                is_rec_break = True
                            elif athlete_val == best_val:
                                if is_current_athlete_holder:
                                    is_rec_break = True
                                else:
                                    is_rec_even = True
                        else:
                            if athlete_val > best_val:
                                is_rec_break = True
                            elif athlete_val == best_val:
                                if is_current_athlete_holder:
                                    is_rec_break = True
                                else:
                                    is_rec_even = True

                        if is_rec_break:
                            record_score = float(settings.get(break_key, "3.0"))
                        elif is_rec_even:
                            record_score = float(settings.get(even_key, "2.0"))
                                
                    calculated_score += std_score + record_score

                    comment_val = None
                    if athlete_val is not None:
                        is_rec_break = False
                        is_rec_even = False
                        is_std_met = False
                        
                        if best_val is not None:
                            if is_track_evt_cfg:
                                if athlete_val < best_val:
                                    is_rec_break = True
                                elif athlete_val == best_val:
                                    if is_current_athlete_holder:
                                        is_rec_break = True
                                    else:
                                        is_rec_even = True
                            else:
                                if athlete_val > best_val:
                                    is_rec_break = True
                                elif athlete_val == best_val:
                                    if is_current_athlete_holder:
                                        is_rec_break = True
                                    else:
                                        is_rec_even = True
                                    
                        if not is_rec_break and not is_rec_even and standard_val is not None:
                            if is_track_evt_cfg:
                                if athlete_val <= standard_val:
                                    is_std_met = True
                            else:
                                if athlete_val >= standard_val:
                                    is_std_met = True
                                    
                        if is_rec_break:
                            comment_val = "**New Record**"
                        elif is_rec_even:
                            comment_val = "**Record Even**"
                        elif is_std_met:
                            comment_val = "**Standard**"
                            
                    cursor.execute(f"SELECT comment FROM {self.l_table} WHERE id=?", (res_db_id,))
                    existing_comment_row = cursor.fetchone()
                    existing_comment = existing_comment_row[0] if existing_comment_row else ""
                    if not existing_comment or existing_comment in ("**New Record**", "**Standard**", "**Record Even**"):
                        cursor.execute(f"UPDATE {self.l_table} SET comment=? WHERE id=?", (comment_val, res_db_id))
                
                cursor.execute(f"UPDATE {self.l_table} SET score=? WHERE id=?", (int(calculated_score), res_db_id))

class RecordsStandardsSettingsWindow(tk.Toplevel):
    def __init__(self, parent):
        super().__init__(parent)
        self.title("Records, Standards & Position Settings")
        self.geometry("1100x600")
        self.configure(bg="#ffffff")
        self.grab_set()
        
        tk.Label(
            self, text="⚙️ Records, Standards & Position Settings Panel", 
            font=("Arial", 12, "bold"), bg="#8e44ad", fg="white", pady=10
        ).pack(fill="x")
        
        # Create Tabbed Notebook
        notebook = ttk.Notebook(self)
        notebook.pack(fill="both", expand=True, padx=10, pady=10)
        
        # --- TAB 1: Records & Standards ---
        tab1 = tk.Frame(notebook, bg="#ffffff")
        notebook.add(tab1, text=" Records & Standards ")
        
        tk.Label(
            tab1, text="💡 Double-click any editable cell (Holder / House Code / Record Year / Best Record / Standard) to edit directly.", 
            font=("Arial", 8, "italic"), bg="#ffffff", fg="#7f8c8d"
        ).pack(anchor="w", padx=10, pady=(5, 5))
        
        self.standards_tree = ttk.Treeview(
            tab1, columns=("code", "name", "grade", "sex", "holder", "house", "year", "best_rec", "standard"), 
            show="headings", selectmode="browse"
        )
        self.standards_tree.heading("code", text="Event Code")
        self.standards_tree.heading("name", text="Event Name")
        self.standards_tree.heading("grade", text="Grade")
        self.standards_tree.heading("sex", text="Sex Limit")
        self.standards_tree.heading("holder", text="Holder")
        self.standards_tree.heading("house", text="House Code")
        self.standards_tree.heading("year", text="Record Year")
        self.standards_tree.heading("best_rec", text="Best Record")
        self.standards_tree.heading("standard", text="Standard")
        
        for c in ("code", "name", "grade", "sex", "holder", "house", "year", "best_rec", "standard"):
            self.standards_tree.column(c, anchor="center", width=110)
        self.standards_tree.column("name", width=180, anchor="w")
        self.standards_tree.pack(fill="both", expand=True, padx=10, pady=5)
        
        # --- TAB 2: Position Scores & Lane Priority ---
        tab2 = tk.Frame(notebook, bg="#ffffff")
        notebook.add(tab2, text=" Position Scores & Lane Settings ")
        
        tk.Label(
            tab2, text="💡 Double-click any cell (Lane Priority / Position Score) to edit. Add or delete lanes below.", 
            font=("Arial", 8, "italic"), bg="#ffffff", fg="#7f8c8d"
        ).pack(anchor="w", padx=10, pady=(5, 5))
        
        self.settings_tree = ttk.Treeview(
            tab2, columns=("pos", "lane", "score"), show="headings", selectmode="browse"
        )
        self.settings_tree.heading("pos", text="Position")
        self.settings_tree.heading("lane", text="Lane Priority")
        self.settings_tree.heading("score", text="Position Score")
        
        for c in ("pos", "lane", "score"):
            self.settings_tree.column(c, anchor="center", width=200)
        self.settings_tree.pack(fill="both", expand=True, padx=10, pady=5)
        
        # Action controls for Lane settings
        ctrl_frame = tk.Frame(tab2, bg="#ffffff")
        ctrl_frame.pack(fill="x", padx=10, pady=10)
        
        tk.Button(
            ctrl_frame, text="➕ Add Lane Row", bg="#2ecc71", fg="white", 
            font=("Arial", 9, "bold"), padx=10, pady=5, command=self.add_lane_row, cursor="hand2"
        ).pack(side="left", padx=5)
        
        tk.Button(
            ctrl_frame, text="❌ Delete Selected Lane Row", bg="#e74c3c", fg="white", 
            font=("Arial", 9, "bold"), padx=10, pady=5, command=self.delete_lane_row, cursor="hand2"
        ).pack(side="left", padx=5)
        
        # Bind double clicks
        self.standards_tree.bind("<Double-1>", self.on_double_click_standards)
        self.settings_tree.bind("<Double-1>", self.on_double_click_settings)
        
        # Load tables
        self.load_standards_data()
        self.load_settings_data()
        
    def load_standards_data(self):
        for item in self.standards_tree.get_children():
            self.standards_tree.delete(item)
            
        conn = get_connection()
        cursor = conn.cursor()
        
        # Standard columns check
        cursor.execute("PRAGMA table_info(events)")
        cols = [r[1].lower() for r in cursor.fetchall()]
        std_col = "standard_score" if "standard_score" in cols else "standard_time"
        
        cursor.execute(f"SELECT id, event_code, event_name, grade, event_sex, COALESCE(record_athlete, ''), COALESCE(record_house, ''), COALESCE(record_year, ''), COALESCE(record_holder, ''), COALESCE({std_col}, ''), event_type FROM events ORDER BY event_code ASC")
        for r in cursor.fetchall():
            is_track = not is_field_event(r[10], r[2], r[1])
            formatted_best = format_record_value(r[8], is_track)
            formatted_std = format_record_value(r[9], is_track)
            
            self.standards_tree.insert("", "end", values=(
                r[1], r[2], r[3], r[4], r[5] or "", r[6] or "", r[7] or "", formatted_best, formatted_std
            ), tags=(r[0],))
        conn.close()
        
    def load_settings_data(self):
        for item in self.settings_tree.get_children():
            self.settings_tree.delete(item)
            
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT position, lane_priority, position_score FROM position_lane_settings ORDER BY position ASC")
        for r in cursor.fetchall():
            self.settings_tree.insert("", "end", values=(r[0], r[1] if r[1] is not None else "", r[2]), tags=(r[0],))
        conn.close()
        
    def on_double_click_standards(self, event):
        region = self.standards_tree.identify_region(event.x, event.y)
        if region != "cell":
            return
        column = self.standards_tree.identify_column(event.x)
        item = self.standards_tree.identify_row(event.y)
        if not item:
            return
            
        col_index = int(column.replace("#", "")) - 1
        # We allow inline editing for Holder (4), House (5), Year (6), Best Record (7), and Standard (8)
        if col_index not in (4, 5, 6, 7, 8):
            return
            
        x, y, w, h = self.standards_tree.bbox(item, column)
        entry = tk.Entry(self.standards_tree, bd=1, relief="solid")
        entry.place(x=x, y=y, width=w, height=h)
        
        current_val = self.standards_tree.item(item, "values")[col_index]
        if current_val == "":
            current_val = ""
        entry.insert(0, str(current_val))
        entry.focus_set()
        
        def save_std_val(evt=None):
            new_val = entry.get().strip()
            entry.destroy()
            event_id = self.standards_tree.item(item, "tags")[0]
            
            conn = get_connection()
            cursor = conn.cursor()
            cursor.execute("SELECT event_type, event_name, event_code FROM events WHERE id=?", (event_id,))
            ev_meta = cursor.fetchone()
            is_track = True
            if ev_meta:
                is_track = not is_field_event(ev_meta[0], ev_meta[1], ev_meta[2])
                
            cursor.execute("PRAGMA table_info(events)")
            cols = [r[1].lower() for r in cursor.fetchall()]
            std_col = "standard_score" if "standard_score" in cols else "standard_time"
            
            if col_index == 4: # Holder
                cursor.execute("UPDATE events SET record_athlete=? WHERE id=?", (new_val or None, event_id))
            elif col_index == 5: # House Code
                cursor.execute("UPDATE events SET record_house=? WHERE id=?", (new_val.upper() or None, event_id))
            elif col_index == 6: # Record Year
                cursor.execute("UPDATE events SET record_year=? WHERE id=?", (new_val or None, event_id))
            elif col_index == 7: # Best Record
                formatted_val = format_record_value(new_val, is_track) if new_val else None
                cursor.execute("UPDATE events SET record_holder=? WHERE id=?", (formatted_val, event_id))
            elif col_index == 8: # Standard Limit
                formatted_val = format_record_value(new_val, is_track) if new_val else None
                cursor.execute(f"UPDATE events SET {std_col}=? WHERE id=?", (formatted_val, event_id))
            
            conn.commit()
            conn.close()
            self.load_standards_data()
            
        entry.bind("<Return>", save_std_val)
        entry.bind("<FocusOut>", lambda e: entry.destroy())
        
    def on_double_click_settings(self, event):
        region = self.settings_tree.identify_region(event.x, event.y)
        if region != "cell":
            return
        column = self.settings_tree.identify_column(event.x)
        item = self.settings_tree.identify_row(event.y)
        if not item:
            return
            
        col_index = int(column.replace("#", "")) - 1
        if col_index not in (1, 2): # Only allow editing lane priority and position score
            return
            
        x, y, w, h = self.settings_tree.bbox(item, column)
        entry = tk.Entry(self.settings_tree, bd=1, relief="solid")
        entry.place(x=x, y=y, width=w, height=h)
        
        current_val = self.settings_tree.item(item, "values")[col_index]
        if current_val == "":
            current_val = ""
        entry.insert(0, str(current_val))
        entry.focus_set()
        
        def save_set_val(evt=None):
            new_val = entry.get().strip()
            entry.destroy()
            pos_id = self.settings_tree.item(item, "tags")[0]
            
            db_col = "lane_priority" if col_index == 1 else "position_score"
            
            if not new_val:
                db_val = None
            else:
                try:
                    db_val = int(new_val)
                except ValueError:
                    messagebox.showerror("Error", "Please input an integer value.", parent=self)
                    return
                    
            conn = get_connection()
            cursor = conn.cursor()
            cursor.execute(f"UPDATE position_lane_settings SET {db_col}=? WHERE position=?", (db_val, pos_id))
            conn.commit()
            conn.close()
            self.load_settings_data()
            
        entry.bind("<Return>", save_set_val)
        entry.bind("<FocusOut>", lambda e: entry.destroy())
        
    def add_lane_row(self):
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT MAX(position) FROM position_lane_settings")
        max_pos = cursor.fetchone()[0]
        next_pos = (max_pos + 1) if max_pos else 1
        
        cursor.execute("INSERT INTO position_lane_settings (position, lane_priority, position_score) VALUES (?, NULL, 0)", (next_pos,))
        conn.commit()
        conn.close()
        self.load_settings_data()
        
    def delete_lane_row(self):
        selected = self.settings_tree.selection()
        if not selected:
            return
        pos_id = self.settings_tree.item(selected[0], "tags")[0]
        
        if messagebox.askyesno("Confirm Delete", f"Are you sure you want to delete Position {pos_id}?", parent=self):
            conn = get_connection()
            cursor = conn.cursor()
            cursor.execute("DELETE FROM position_lane_settings WHERE position=?", (pos_id,))
            conn.commit()
            conn.close()
            self.load_settings_data()
