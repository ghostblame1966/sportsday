import sqlite3
import tkinter as tk
from tkinter import messagebox, ttk
import re
from src.database.connection import get_connection
from src.views.scheduling.print_preview import open_print_preview_dialog

# Reuses format_record_value function
def format_record_value(raw_val, is_track):
    if not raw_val or str(raw_val).strip() in ('', '--', 'None'):
        return "--"

    val_str = str(raw_val).strip()

    if is_track:
        try:
            if "'" in val_str:
                return val_str
            if re.match(r"^\d{2}:\d{2}\.\d{2}$", val_str):
                minutes = int(val_str.split(":")[0])
                rest = val_str.split(":")[1]
                return f"{minutes}'{rest}"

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
                if minutes > 0:
                    return f"{minutes}'{seconds:02d}.{centiseconds:02d}"
                else:
                    return f"{seconds}.{centiseconds:02d}"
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

# Reuses parse_record_to_float function
def parse_record_to_float(val_str):
    if not val_str or str(val_str).strip() in ('', '--', 'None'):
        return None
    val_str = str(val_str).strip().lower()
    val_str = val_str.replace('m', '').replace('s', '').strip()
    try:
        if "'" in val_str:
            parts = val_str.split("'")
            if len(parts) == 2:
                if "." in parts[1]:
                    return float(parts[0]) * 60 + float(parts[1])
                else:
                    return float(parts[0]) + float(parts[1]) / 100.0
        elif ":" in val_str:
            parts = val_str.split(":")
            if len(parts) == 2:
                return float(parts[0]) * 60 + float(parts[1])
            elif len(parts) == 3:
                return float(parts[0]) * 3600 + float(parts[1]) * 60 + float(parts[2])
        return float(val_str)
    except Exception:
        return None

class SemiFinalsResultsInputWindow(tk.Toplevel):
    def __init__(self, parent):
        super().__init__(parent)
        self.day_type = "Semi-Finals"
        self.p_table = "semis_program"
        self.l_table = "lane_semis"

        # Ensure lane_semis has result_time2 column dynamically for 2nd best attempts
        conn_mig = get_connection()
        cursor_mig = conn_mig.cursor()
        try:
            cursor_mig.execute("PRAGMA table_info(lane_semis)")
            cols = [r[1].lower() for r in cursor_mig.fetchall()]
            if "result_time2" not in cols:
                cursor_mig.execute("ALTER TABLE lane_semis ADD COLUMN result_time2 TEXT DEFAULT NULL")
            conn_mig.commit()
        except Exception as e:
            print("Semis migration error:", e)
        finally:
            conn_mig.close()

        self.title("Input Semi-Finals Day Event Results")
        self.geometry("1200x650")
        self.configure(bg="#ffffff")
        self.grab_set()

        tk.Label(
            self, text="Input Semi-Finals Day Event Results Terminal", 
            font=("Arial", 11, "bold"), bg="#d35400", fg="white", pady=8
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
        canvas.create_window((0, 0), window=self.grid_container, anchor="nw")
        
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

        canvas.bind("<Enter>", lambda e: canvas.bind_all("<MouseWheel>", _on_mouse_wheel))
        canvas.bind("<Leave>", lambda e: canvas.unbind_all("<MouseWheel>"))

        self.prog_tree.bind("<<TreeviewSelect>>", self.load_results_grid)
        self.refresh_program_sidebar()

        btn_frm = tk.LabelFrame(self, text=" Action Operations Controls ", bg="#ffffff", font=("Arial", 9, "bold"))
        btn_frm.pack(fill="x", padx=15, pady=10)
        
        tk.Button(btn_frm, text="🖨️ Print Results (by Lane No.)", bg="#1abc9c", fg="white", font=("Arial", 8, "bold"), command=self.print_by_lane, cursor="hand2").pack(side="left", padx=5, pady=8)
        tk.Button(btn_frm, text="🖨️ Print Results (by Position)", bg="#3498db", fg="white", font=("Arial", 8, "bold"), command=self.print_by_position, cursor="hand2").pack(side="left", padx=5, pady=8)

    def refresh_program_sidebar(self):
        for item in self.prog_tree.get_children():
            self.prog_tree.delete(item)
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT event_no, event_time, event_code FROM semis_program ORDER BY event_time ASC, event_no ASC")
        for r in cursor.fetchall():
            self.prog_tree.insert("", "end", values=(f"{r[0]:03d}", r[1] or "09:00", r[2] or ""), tags=(r[0],))
        conn.close()

    def load_results_grid(self, event=None):
        selected = self.prog_tree.selection()
        if not selected:
            return
        p_id = self.prog_tree.item(selected[0], "tags")[0]
        
        for child in self.grid_container.winfo_children():
            child.destroy()
            
        try:
            conn = get_connection()
            cursor = conn.cursor()
            
            cursor.execute("SELECT event_code, totheats FROM semis_program WHERE event_no=?", (p_id,))
            p_info = cursor.fetchone()
            ev_code = p_info[0] if p_info else ""
            tot_heats = p_info[1] if (p_info and p_info[1]) else 1

            cursor.execute("SELECT event_no FROM semis_program WHERE event_code=? ORDER BY event_time ASC, event_no ASC", (ev_code,))
            code_events = [row[0] for row in cursor.fetchall()]
            current_order = (code_events.index(int(p_id)) + 1) if int(p_id) in code_events else 1
            heat_order_txt = f"{current_order} of {tot_heats}"

            cursor.execute("SELECT setting_key, setting_value FROM system_settings")
            settings = dict(cursor.fetchall())
            absent_score = settings.get("absence_penalty", "-1.0")

            # Check if result_time2 exists dynamically
            cursor.execute(f"PRAGMA table_info({self.l_table})")
            tbl_cols = [row[1].lower() for row in cursor.fetchall()]
            rec2_col_sql = "l.result_time2" if "result_time2" in tbl_cols else "NULL"

            cursor.execute(f"""
                SELECT l.id, l.heat_no, l.lane_no, p.id_no, p.class_name, p.class_no, 
                       p.student_id, p.english_name, p.house_code, l.position, l.result_time, l.comment,
                       l.score, {rec2_col_sql}
                FROM lane_semis l
                LEFT JOIN participants p ON l.student_id = p.student_id
                WHERE l.event_no = ?
                ORDER BY l.heat_no ASC, l.lane_no ASC
            """, (int(p_id),))
            rows = cursor.fetchall()
            
            cursor.execute("SELECT event_type, standard_score, record_holder FROM events WHERE event_code = ?", (ev_code,))
            ev_tf_res = cursor.fetchone()
            is_track_evt = True
            standard_str = ""
            best_str = ""
            if ev_tf_res:
                if ev_tf_res[0] and str(ev_tf_res[0]).strip().upper().startswith('F'):
                    is_track_evt = False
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
                    score_str = str(score_val) if score_val is not None else "--"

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
                    heat_order_txt, r[2], r[3] or "--", r[4] or "--", r[5] or "--",
                    r[6] or "--", r[7] or "--", r[8] or "--"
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

            conn.close()
        except Exception as ex:
            import traceback
            tb = traceback.format_exc()
            print("Error loading results grid:", tb)
            messagebox.showerror("Error", f"Failed to load participants:\n{ex}", parent=self)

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
            day_type="Semis",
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
            day_type="Semis",
            event_no=p_id,
            sort_by="position"
        )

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
                "rec": "result_time",
                "rec2": "result_time2",
                "score": "score",
                "comment": "comment"
            }.get(column_name)
            
            if not db_column:
                conn.close()
                return

            cursor.execute("SELECT event_type FROM events WHERE event_code = (SELECT event_code FROM " + self.p_table + " WHERE event_no = ?)", (event_no,))
            temp_res = cursor.fetchone()
            is_track_evt = True
            if temp_res and temp_res[0] and str(temp_res[0]).strip().upper().startswith('F'):
                is_track_evt = False

            if db_column == "position":
                val_upper = new_val.upper()
                if "ABSENT" in val_upper:
                    if "PEN" in val_upper or "-1" in val_upper:
                        pos_val = -1
                    else:
                        pos_val = 0
                elif not new_val or new_val == "--":
                    pos_val = None
                else:
                    try:
                        pos_val = int(new_val)
                    except ValueError:
                        messagebox.showerror("Error", "Please input an integer for position ranking.", parent=self)
                        conn.close()
                        return
                cursor.execute(f"UPDATE {self.l_table} SET position=? WHERE id=?", (pos_val, res_db_id))
                
            elif db_column in ("result_time", "result_time2"):
                if db_column == "result_time":
                    rec_val = format_record_value(new_val, is_track_evt) if new_val else None
                    cursor.execute(f"UPDATE {self.l_table} SET result_time=? WHERE id=?", (rec_val, res_db_id))
                else:
                    rec2_val = format_record_value(new_val, is_track_evt) if new_val else None
                    cursor.execute(f"UPDATE {self.l_table} SET result_time2=? WHERE id=?", (rec2_val, res_db_id))
                
                cursor.execute(f"SELECT id, result_time, result_time2 FROM {self.l_table} WHERE event_no = ?", (event_no,))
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
                if not new_val or new_val == "--":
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
        
        # Fetch all lanes for this event with participant details to resolve record holder matching
        cursor.execute(f"""
            SELECT ls.id, ls.position, ls.result_time, p.student_id, p.english_name, p.id_no
            FROM {self.l_table} ls
            LEFT JOIN participants p ON ls.student_id = p.student_id
            WHERE ls.event_no=?
        """, (event_no,))
        rows = cursor.fetchall()
        
        for res_db_id, pos_val, rec_val, student_id, english_name, id_no in rows:
            cursor.execute("SELECT COALESCE(sp.partbonus, 1), COALESCE(sp.stdbonus, 1), COALESCE(sp.recbonus, 1), e.event_type, e.event_name, e.standard_score, e.record_holder, e.record_athlete FROM " + self.l_table + " ls JOIN " + self.p_table + " sp ON ls.event_no = sp.event_no LEFT JOIN events e ON sp.event_code = e.event_code WHERE ls.id = ?", (res_db_id,))
            cfg = cursor.fetchone()
            
            if cfg:
                cal_part, cal_std, cal_break = cfg[0], cfg[1], cfg[2]
                is_track_evt_cfg = str(cfg[3]).upper() != "FIELD" and not str(cfg[3]).upper().startswith("F")
                is_relay = "relay" in str(cfg[3]).lower() or "relay" in str(cfg[4]).lower() or "4x" in str(cfg[4]).lower()
                standard_str = cfg[5]
                best_str = cfg[6]
                record_athlete = cfg[7]
                
                calculated_score = 0.0
                
                if pos_val is None or pos_val == 0 or pos_val == -1:
                    calculated_score = float(settings.get("absence_penalty", "-1.0"))
                else:
                    # Semi-Final scoring rule has NO Participation Bonus!
                    # 1. Position Score
                    cursor.execute("SELECT position_score FROM position_lane_settings WHERE position=?", (pos_val,))
                    pos_score_row = cursor.fetchone()
                    pos_score = pos_score_row[0] if pos_score_row else 0
                    calculated_score += pos_score
                    
                    athlete_val = parse_record_to_float(rec_val)
                    standard_val = parse_record_to_float(standard_str)
                    best_val = parse_record_to_float(best_str)
                    
                    # 2. Standard score
                    std_score = 0.0
                    if cal_std == 1 and standard_val is not None and athlete_val is not None:
                        std_key = "std_score_heats"
                        if is_track_evt_cfg:
                            if athlete_val <= standard_val:
                                std_score = float(settings.get(std_key, "1.0"))
                        else:
                            if athlete_val >= standard_val:
                                std_score = float(settings.get(std_key, "1.0"))
                                
                    # 3. Record score
                    record_score = 0.0
                    
                    is_current_athlete_holder = False
                    if record_athlete:
                        athlete_name_clean = str(english_name).strip().lower() if english_name else ""
                        athlete_sid_clean = str(student_id).strip().lower() if student_id else ""
                        athlete_idno_clean = str(id_no).strip().lower() if id_no else ""
                        holder_val = str(record_athlete).strip().lower()
                        if (athlete_name_clean and athlete_name_clean in holder_val) or                            (athlete_sid_clean and athlete_sid_clean in holder_val) or                            (athlete_idno_clean and athlete_idno_clean in holder_val):
                            is_current_athlete_holder = True

                    if cal_break == 1 and best_val is not None and athlete_val is not None:
                        break_key = "record_break_heats"
                        even_key = "record_even_heats"
                        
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

                    # Determine comment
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
                                
                    if is_relay:
                        calculated_score *= float(settings.get("relay_multiplier", "2.0"))
                
                cursor.execute(f"UPDATE {self.l_table} SET score=? WHERE id=?", (int(calculated_score), res_db_id))
