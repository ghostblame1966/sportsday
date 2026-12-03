import math
import random
import tkinter as tk
import sqlite3
import re
from tkinter import messagebox, ttk
from src.database.connection import get_connection
from src.views.scheduling.print_preview import UniversalPrintDialog, open_print_preview_dialog


class LaneDistributionWindow(tk.Toplevel):
    def __init__(self, parent, day_type, p_table, l_table):
        super().__init__(parent)
        self.day_type = day_type
        self.p_table = p_table
        self.l_table = l_table

        self.title("Lane Distribution Control Panel")
        self.geometry("480x320")
        self.configure(bg="#ffffff")
        self.grab_set()

        tk.Label(self, text="Lane Distribution Sub-Menu", font=("Arial", 11, "bold"), bg="#16a085", fg="white", pady=10).pack(fill="x")
        f = tk.Frame(self, bg="#ffffff", padx=20, pady=20)
        f.pack(fill="both", expand=True)

        tk.Button(f, text="⚡ Distribute Lanes by the Computer (Auto-Alloc)", bg="#2ecc71", fg="white", font=("Arial", 10, "bold"), height=2, command=self.run_auto_allocation, cursor="hand2", bd=0).pack(fill="x", pady=6)
        tk.Button(f, text="✏️ Manually Edit Lane Distribution", bg="#f39c12", fg="white", font=("Arial", 10, "bold"), height=2, command=self.open_manual_lane_editor, cursor="hand2", bd=0).pack(fill="x", pady=6)
        tk.Button(f, text="🖨️ Print Distributions & Record Sheets Menu", bg="#2980b9", fg="white", font=("Arial", 10, "bold"), height=2, command=self.open_print_menu, cursor="hand2", bd=0).pack(fill="x", pady=6)

    def run_auto_allocation(self):
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute(f"SELECT event_no, event_code FROM {self.p_table} ORDER BY event_no ASC")
        programs = cursor.fetchall()

        if not programs:
            messagebox.showwarning("Empty Program", f"No events scheduled on the {self.day_type} Day program list.", parent=self)
            conn.close()
            return

        if not messagebox.askyesno("Confirm Auto-Allocation", f"This will reset ALL lane allocations in '{self.l_table}' and re-assign athletes. Continue?", parent=self):
            conn.close()
            return

        cursor.execute(f"DELETE FROM {self.l_table}")
        total_allocated = 0
        allocated_by_code = {}

        for event_no, code in programs:
            cursor.execute("SELECT grade, event_sex, event_type, id, event_name FROM events WHERE event_code=?", (code,))
            ev_meta = cursor.fetchone()
            if not ev_meta:
                continue

            grade, sex_limit, event_type, event_id, event_name = ev_meta
            is_relay = False
            if event_type and "relay" in event_type.lower():
                is_relay = True
            elif event_name and "relay" in event_name.lower():
                is_relay = True
            elif event_name and "4x" in event_name.lower():
                is_relay = True

            if is_relay:
                cursor.execute("SELECT id, team_name FROM teams WHERE event_id=?", (event_id,))
                teams_list = cursor.fetchall()
                if not teams_list:
                    continue

                random.shuffle(teams_list)
                current_lane = 1
                current_heat = 1

                for team_db_id, t_name in teams_list:
                    cursor.execute("""
                        SELECT p.student_id 
                        FROM team_members tm
                        JOIN participants p ON tm.participant_id = p.record_no
                        WHERE tm.team_id = ?
                    """, (team_db_id,))
                    members = [r[0] for r in cursor.fetchall() if r[0]]

                    if not members:
                        continue

                    for std_id in members:
                        cursor.execute(f"""
                            INSERT INTO {self.l_table} (event_no, heat_no, lane_no, student_id)
                            VALUES (?, ?, ?, ?)
                        """, (event_no, current_heat, current_lane, std_id))
                        total_allocated += 1

                    current_lane += 1
                    if current_lane > 10:
                        current_lane = 1
                        current_heat += 1
            else:
                q_part = "SELECT student_id FROM participants WHERE 1=1"
                params = []
                
                if grade and grade.strip().lower() not in ("open", ""):
                    clean_grade = grade.strip()
                    if clean_grade.lower().startswith("grade "):
                        short_grade = clean_grade[6:].strip()
                        q_part += " AND (grade = ? OR grade = ?)"
                        params.extend([clean_grade, short_grade])
                    else:
                        long_grade = f"Grade {clean_grade}"
                        q_part += " AND (grade = ? OR grade = ?)"
                        params.extend([clean_grade, long_grade])
                
                if sex_limit and sex_limit.strip().lower() not in ("mixed", ""):
                    clean_sex = sex_limit.strip().lower()
                    if clean_sex in ("male", "m"):
                        q_part += " AND (gender = 'M' OR gender = 'Male')"
                    elif clean_sex in ("female", "f"):
                        q_part += " AND (gender = 'F' OR gender = 'Female')" 

                cursor.execute(q_part, params)
                all_matching = [r[0] for r in cursor.fetchall() if r[0]]
                if not all_matching:
                    continue

                if code not in allocated_by_code:
                    allocated_by_code[code] = set()

                available_athletes = [sid for sid in all_matching if sid not in allocated_by_code[code]]
                if not available_athletes:
                    continue

                random.shuffle(available_athletes)
                take_count = min(10, len(available_athletes))
                heat_athletes = available_athletes[:take_count]

                for lane, std_id in enumerate(heat_athletes, start=1):
                    cursor.execute(f"INSERT INTO {self.l_table} (event_no, heat_no, lane_no, student_id) VALUES (?, 1, ?, ?)",
                                   (event_no, lane, std_id))
                    allocated_by_code[code].add(std_id)
                    total_allocated += 1

        conn.commit()
        conn.close()
        messagebox.showinfo("Auto Allocation Completed", f"✅ Successfully assigned {total_allocated} athletes. Each athlete allocated at most once per event code (except relay teams).", parent=self)

    def open_manual_lane_editor(self):
        pop = tk.Toplevel(self)
        pop.title("Manually Edit Lane Distribution")
        pop.geometry("1200x650")
        pop.configure(bg="#ffffff")
        pop.grab_set()

        tk.Label(pop, text="Manually Edit Lane Distribution Grid", font=("Arial", 11, "bold"), bg="#f39c12", fg="white", pady=8).pack(fill="x")
        workspace = tk.Frame(pop, bg="#ffffff")
        workspace.pack(fill="both", expand=True, padx=15, pady=10)
        workspace.grid_columnconfigure(0, weight=1)
        workspace.grid_columnconfigure(1, weight=3)
        workspace.grid_rowconfigure(0, weight=1)

        left_frm = tk.LabelFrame(workspace, text=" Scheduled Program ", bg="#ffffff", font=("Arial", 9, "bold"))
        left_frm.grid(row=0, column=0, sticky="nsew", padx=(0, 10))

        prog_tree = ttk.Treeview(left_frm, columns=("no", "time", "code"), show="headings", height=15)
        prog_tree.heading("no", text="Event No")
        prog_tree.heading("time", text="Time")
        prog_tree.heading("code", text="Event Code")
        for c in ("no", "time", "code"):
            prog_tree.column(c, anchor="center", width=80)
        prog_tree.pack(fill="both", expand=True, padx=5, pady=5)

        right_frm = tk.LabelFrame(workspace, text=" Input Lane Assignments (Spreadsheet Table - Edit Cell Directly & Press Enter to Save) ", bg="#ffffff", font=("Arial", 9, "bold"))
        right_frm.grid(row=0, column=1, sticky="nsew")

        canvas = tk.Canvas(right_frm, bg="#ffffff", bd=0, highlightthickness=0)
        scroll_y = ttk.Scrollbar(right_frm, orient="vertical", command=canvas.yview)
        scroll_x = ttk.Scrollbar(right_frm, orient="horizontal", command=canvas.xview)
        
        grid_container = tk.Frame(canvas, bg="#ffffff")
        grid_container_win = canvas.create_window((0, 0), window=grid_container, anchor="nw")
        
        grid_container.bind(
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

        widgets_grid = {}

        def refresh_program_sidebar():
            for item in prog_tree.get_children():
                prog_tree.delete(item)
            conn_ref = get_connection()
            cursor_ref = conn_ref.cursor()
            cursor_ref.execute("SELECT event_no, event_time, event_code FROM " + self.p_table + " ORDER BY event_time ASC, event_no ASC")
            for r in cursor_ref.fetchall():
                prog_tree.insert("", "end", values=(f"{r[0]:03d}", r[1] or "09:00", r[2] or ""), tags=(r[0],))
            conn_ref.close()

        def load_lane_assignments(event=None):
            selected = prog_tree.selection()
            if not selected:
                return
            p_id = prog_tree.item(selected[0], "tags")[0]
            
            for child in grid_container.winfo_children():
                child.destroy()
            widgets_grid.clear()

            # Auto-healing: Consolidate split heats back to Heat 1 if total lanes <= 10
            conn_heal = get_connection()
            cursor_heal = conn_heal.cursor()
            try:
                cursor_heal.execute("SELECT COUNT(*) FROM " + self.l_table + " WHERE event_no=?", (p_id,))
                total_lanes_count = cursor_heal.fetchone()[0]
                if total_lanes_count <= 10:
                    cursor_heal.execute("UPDATE " + self.l_table + " SET heat_no = 1 WHERE event_no=?", (p_id,))
                    conn_heal.commit()
            except Exception as ex_heal:
                print("Heal failed:", ex_heal)
            finally:
                conn_heal.close()

            conn_l = get_connection()
            cursor_l = conn_l.cursor()

            # Get total heats and current heat index for this event
            cursor_l.execute("SELECT event_code, total_heats, COALESCE(is_final, 0) FROM " + self.p_table + " WHERE event_no=?", (p_id,))
            p_info = cursor_l.fetchone()
            ev_code = p_info[0] if p_info else ""
            tot_heats = p_info[1] if (p_info and p_info[1]) else 1
            is_final_val = p_info[2] if p_info else 0
            is_final_txt = "T" if is_final_val == 1 else "F"

            cursor_l.execute("SELECT event_no FROM " + self.p_table + " WHERE event_code=? ORDER BY event_time ASC, event_no ASC", (ev_code,))
            code_events = [row[0] for row in cursor_l.fetchall()]
            current_order = (code_events.index(int(p_id)) + 1) if int(p_id) in code_events else 1
            heat_order_txt = f"{current_order} of {tot_heats}"

            # Get the current event's grade and sex limit
            cursor_l.execute("SELECT grade, event_sex FROM events WHERE event_code=?", (ev_code,))
            ev_meta = cursor_l.fetchone()
            
            # Query qualified athletes matching Grade & Sex Limit (Notice: grade selected at index 7!)
            cursor_l.execute("SELECT student_id, english_name, chinese_name, class_name, class_no, gender, id_no, grade FROM participants")
            all_participants = cursor_l.fetchall()
            
            qualified_athletes = []
            if ev_meta:
                grade, sex_limit = ev_meta
                for ath in all_participants:
                    grade_match = True
                    if grade and grade.strip().lower() not in ("open", ""):
                        clean_grade = grade.strip().lower()
                        ath_grade = str(ath[7]).strip().lower() if ath[7] else ""
                        if clean_grade.startswith("grade "):
                            short_grade = clean_grade[6:].strip()
                            grade_match = (ath_grade == clean_grade or ath_grade == short_grade)
                        else:
                            long_grade = f"grade {clean_grade}"
                            grade_match = (ath_grade == clean_grade or ath_grade == long_grade)
                    
                    sex_match = True
                    if sex_limit and sex_limit.strip().lower() not in ("mixed", ""):
                        clean_sex = sex_limit.strip().lower()
                        ath_sex = str(ath[5]).strip().lower() if ath[5] else ""
                        if clean_sex in ("male", "m"):
                            sex_match = (ath_sex in ("m", "male"))
                        elif clean_sex in ("female", "f"):
                            sex_match = (ath_sex in ("f", "female"))
                    
                    if grade_match and sex_match:
                        qualified_athletes.append(ath)
            else:
                qualified_athletes = all_participants

            options = ["-- Clear Assignment --"]
            for ath in qualified_athletes:
                sid, ename, cname, class_n, class_no, gen, id_no, gr = ath
                cname_part = f" ({cname})" if cname and cname != "--" else ""
                id_no_val = id_no if id_no else ""
                options.append(f"{sid} | {id_no_val} | {ename}{cname_part} | {class_n} ({class_no})")

            cursor_l.execute("SELECT l.id, l.heat_no, l.lane_no, p.id_no, p.class_name, p.class_no, p.student_id, p.english_name, p.chinese_name, p.gender, p.house_code, p.grade FROM " + self.l_table + " l LEFT JOIN participants p ON l.student_id = p.student_id WHERE l.event_no = ? ORDER BY l.heat_no ASC, l.lane_no ASC", (p_id,))
            lane_rows = cursor_l.fetchall()
            
            heats_dict = {}
            for lr in lane_rows:
                h_no = lr[1] or 1
                if h_no not in heats_dict:
                    heats_dict[h_no] = {}
                lane_no = lr[2] or 1
                heats_dict[h_no][lane_no] = lr

            for h_no in sorted(heats_dict.keys()):
                heats_dict[h_no] = sorted(heats_dict[h_no].values(), key=lambda x: x[2] or 1)

            headers = ["No. of heats order", "Lane", "ID.No", "Class", "No.", "Student ID", "English Name", "Chinese Name", "Sex", "House", "Grade", "Straight Finals"]
            for col_idx, h in enumerate(headers):
                lbl = tk.Label(grid_container, text=h, font=("Arial", 9, "bold"), bg="#f2f2f2", fg="#2c3e50", relief="groove", borderwidth=1, padx=8, pady=6)
                lbl.grid(row=0, column=col_idx, sticky="nsew")

            row_counter = 1
            all_heats_list = sorted(heats_dict.keys())
            
            def update_db_value(lane_db_id, col_name, new_val, curr_row_idx):
                if lane_db_id is None: return
                pop.active_cell = (curr_row_idx, col_name)
                
                conn = get_connection()
                cursor = conn.cursor()
                try:
                    if col_name == "lane":
                        try:
                            lane_no = int(new_val)
                        except ValueError:
                            return
                        cursor.execute("UPDATE " + self.l_table + " SET lane_no=? WHERE id=?", (lane_no, lane_db_id))
                    elif col_name in ("id_no", "student_id", "english_name"):
                        if not new_val or new_val == "-- Clear Assignment --":
                            cursor.execute("UPDATE " + self.l_table + " SET student_id=NULL WHERE id=?", (lane_db_id,))
                        else:
                            if " | " in new_val:
                                found_sid = new_val.split(" | ")[0].strip()
                            else:
                                found_sid = None
                                m = re.match(r"^(\d[A-Za-z])\s*(\d+)$", new_val)
                                if m:
                                    class_part = m.group(1).upper()
                                    no_part = str(int(m.group(2)))
                                    cursor.execute("SELECT student_id FROM participants WHERE UPPER(TRIM(class_name))=UPPER(TRIM(?)) AND CAST(class_no AS INTEGER)=CAST(? AS INTEGER)", (class_part, no_part))
                                    res = cursor.fetchone()
                                    if res:
                                        found_sid = res[0]
                                
                                if not found_sid:
                                    cursor.execute("SELECT student_id FROM participants WHERE TRIM(student_id)=TRIM(?) OR TRIM(id_no)=TRIM(?) OR TRIM(english_name)=TRIM(?)", (new_val, new_val, new_val))
                                    res = cursor.fetchone()
                                    if res:
                                        found_sid = res[0]
                                        
                                if not found_sid:
                                    messagebox.showerror("Not Found", f"No athlete found with Student ID, ID.No, Name or Class/No: '{new_val}'", parent=pop)
                                    conn.close()
                                    return
                            
                            cursor.execute("SELECT event_code FROM " + self.p_table + " WHERE event_no=?", (p_id,))
                            ev_code = cursor.fetchone()[0]
                            cursor.execute("SELECT event_no FROM " + self.p_table + " WHERE event_code=?", (ev_code,))
                            same_events = [r[0] for r in cursor.fetchall()]
                            
                            placeholders = ",".join(["?"] * len(same_events))
                            cursor.execute("SELECT l.event_no, l.heat_no, l.lane_no FROM " + self.l_table + " l WHERE l.event_no IN (" + placeholders + ") AND TRIM(l.student_id)=TRIM(?) AND l.id != ?", same_events + [found_sid, lane_db_id])
                            dup = cursor.fetchone()
                            if dup:
                                messagebox.showerror("Duplicate Prohibited", f"Athlete already assigned to Event #{dup[0]:03d} (Heat {dup[1]}, Lane {dup[2]}).", parent=pop)
                                conn.close()
                                return
                            
                            cursor.execute("UPDATE " + self.l_table + " SET student_id=? WHERE id=?", (found_sid, lane_db_id))
                    conn.commit()
                except Exception as e:
                    print("Update failed:", e)
                finally:
                    conn.close()
                    load_lane_assignments()

            def focus_cell(r_idx, col_name):
                target = widgets_grid.get((r_idx, col_name))
                if target:
                    target.focus_set()
                    if isinstance(target, tk.Entry):
                        target.select_range(0, tk.END)

            for h_no in all_heats_list:
                for r in heats_dict[h_no]:
                    lane_db_id = r[0]
                    lane_val = r[2] if r[2] is not None else ""
                    id_no_val = r[3] if r[3] else ""
                    class_val = r[4] if r[4] else ""
                    no_val = r[5] if r[5] else ""
                    sid_val = r[6] if r[6] else ""
                    ename_val = r[7] if r[7] else ""
                    cname_val = r[8] if r[8] else ""
                    sex_val = r[9] if r[9] else ""
                    house_val = r[10] if r[10] else ""
                    grade_val = r[11] if r[11] else ""

                    lbl_ho = tk.Label(grid_container, text=heat_order_txt, font=("Arial", 9), relief="groove", borderwidth=1, bg="#ffffff", padx=8, pady=5)
                    lbl_ho.grid(row=row_counter, column=0, sticky="nsew")

                    lane_ent = tk.Entry(grid_container, font=("Arial", 9), width=8, justify="center", bd=1, relief="solid")
                    lane_ent.insert(0, str(lane_val))
                    lane_ent.grid(row=row_counter, column=1, padx=2, pady=2, sticky="nsew")
                    widgets_grid[(row_counter, "lane")] = lane_ent

                    id_combo = ttk.Combobox(grid_container, values=options, font=("Arial", 9), width=10, state="normal")
                    id_combo.set(str(id_no_val))
                    id_combo.grid(row=row_counter, column=2, padx=2, pady=2, sticky="nsew")
                    widgets_grid[(row_counter, "id_no")] = id_combo

                    lbl_cl = tk.Label(grid_container, text=class_val, font=("Arial", 9), relief="groove", borderwidth=1, bg="#ffffff", padx=8, pady=5)
                    lbl_cl.grid(row=row_counter, column=3, sticky="nsew")

                    lbl_no = tk.Label(grid_container, text=no_val, font=("Arial", 9), relief="groove", borderwidth=1, bg="#ffffff", padx=8, pady=5)
                    lbl_no.grid(row=row_counter, column=4, sticky="nsew")

                    sid_combo = ttk.Combobox(grid_container, values=options, font=("Arial", 9), width=12, state="normal")
                    sid_combo.set(str(sid_val))
                    sid_combo.grid(row=row_counter, column=5, padx=2, pady=2, sticky="nsew")
                    widgets_grid[(row_counter, "student_id")] = sid_combo

                    ename_combo = ttk.Combobox(grid_container, values=options, font=("Arial", 9), width=18, state="normal")
                    ename_combo.set(str(ename_val))
                    ename_combo.grid(row=row_counter, column=6, padx=2, pady=2, sticky="nsew")
                    widgets_grid[(row_counter, "english_name")] = ename_combo

                    lbl_cn = tk.Label(grid_container, text=cname_val, font=("Arial", 9), relief="groove", borderwidth=1, bg="#ffffff", padx=8, pady=5)
                    lbl_cn.grid(row=row_counter, column=7, sticky="nsew")

                    lbl_sex = tk.Label(grid_container, text=sex_val, font=("Arial", 9), relief="groove", borderwidth=1, bg="#ffffff", padx=8, pady=5)
                    lbl_sex.grid(row=row_counter, column=8, sticky="nsew")

                    lbl_hs = tk.Label(grid_container, text=house_val, font=("Arial", 9), relief="groove", borderwidth=1, bg="#ffffff", padx=8, pady=5)
                    lbl_hs.grid(row=row_counter, column=9, sticky="nsew")

                    lbl_gr = tk.Label(grid_container, text=grade_val, font=("Arial", 9), relief="groove", borderwidth=1, bg="#ffffff", padx=8, pady=5)
                    lbl_gr.grid(row=row_counter, column=10, sticky="nsew")

                    lbl_sf = tk.Label(grid_container, text=is_final_txt, font=("Arial", 9), relief="groove", borderwidth=1, bg="#ffffff", padx=8, pady=5)
                    lbl_sf.grid(row=row_counter, column=11, sticky="nsew")

                    r_idx = row_counter 

                    lane_ent.bind("<Return>", lambda e, rid=lane_db_id, ent=lane_ent, r=r_idx: [update_db_value(rid, "lane", ent.get(), r), focus_cell(r+1, "lane")])
                    lane_ent.bind("<FocusOut>", lambda e, rid=lane_db_id, ent=lane_ent, r=r_idx: update_db_value(rid, "lane", ent.get(), r))
                    
                    id_combo.bind("<Return>", lambda e, rid=lane_db_id, combo=id_combo, r=r_idx: [update_db_value(rid, "id_no", combo.get(), r), focus_cell(r+1, "id_no")])
                    id_combo.bind("<<ComboboxSelected>>", lambda e, rid=lane_db_id, combo=id_combo, r=r_idx: update_db_value(rid, "id_no", combo.get(), r))
                    id_combo.bind("<FocusOut>", lambda e, rid=lane_db_id, combo=id_combo, r=r_idx: update_db_value(rid, "id_no", combo.get(), r))

                    sid_combo.bind("<Return>", lambda e, rid=lane_db_id, combo=sid_combo, r=r_idx: [update_db_value(rid, "student_id", combo.get(), r), focus_cell(r+1, "student_id")])
                    sid_combo.bind("<<ComboboxSelected>>", lambda e, rid=lane_db_id, combo=sid_combo, r=r_idx: update_db_value(rid, "student_id", combo.get(), r))
                    sid_combo.bind("<FocusOut>", lambda e, rid=lane_db_id, combo=sid_combo, r=r_idx: update_db_value(rid, "student_id", combo.get(), r))

                    ename_combo.bind("<Return>", lambda e, rid=lane_db_id, combo=ename_combo, r=r_idx: [update_db_value(rid, "english_name", combo.get(), r), focus_cell(r+1, "english_name")])
                    ename_combo.bind("<<ComboboxSelected>>", lambda e, rid=lane_db_id, combo=ename_combo, r=r_idx: update_db_value(rid, "english_name", combo.get(), r))
                    ename_combo.bind("<FocusOut>", lambda e, rid=lane_db_id, combo=ename_combo, r=r_idx: update_db_value(rid, "english_name", combo.get(), r))

                    cols_nav = ["lane", "id_no", "student_id", "english_name"]
                    
                    def make_nav_handler(row_offset, col_offset, curr_col_name, curr_row_idx):
                        def handler(evt):
                            curr_col_pos = cols_nav.index(curr_col_name)
                            next_col_pos = curr_col_pos + col_offset
                            next_row = curr_row_idx + row_offset
                            
                            next_col_name = curr_col_name
                            if 0 <= next_col_pos < len(cols_nav):
                                next_col_name = cols_nav[next_col_pos]
                                
                            pop.active_cell = (next_row, next_col_name)
                            focus_cell(next_row, next_col_name)
                            return "break"
                        return handler

                    lane_ent.bind("<Up>", make_nav_handler(-1, 0, "lane", r_idx))
                    lane_ent.bind("<Down>", make_nav_handler(1, 0, "lane", r_idx))
                    lane_ent.bind("<Right>", make_nav_handler(0, 1, "lane", r_idx))
                    lane_ent.bind("<Tab>", make_nav_handler(0, 1, "lane", r_idx))
                    
                    id_combo.bind("<Up>", make_nav_handler(-1, 0, "id_no", r_idx))
                    id_combo.bind("<Down>", make_nav_handler(1, 0, "id_no", r_idx))
                    id_combo.bind("<Left>", make_nav_handler(0, -1, "id_no", r_idx))
                    id_combo.bind("<Shift-Tab>", make_nav_handler(0, -1, "id_no", r_idx))
                    id_combo.bind("<Right>", make_nav_handler(0, 1, "id_no", r_idx))
                    id_combo.bind("<Tab>", make_nav_handler(0, 1, "id_no", r_idx))

                    sid_combo.bind("<Up>", make_nav_handler(-1, 0, "student_id", r_idx))
                    sid_combo.bind("<Down>", make_nav_handler(1, 0, "student_id", r_idx))
                    sid_combo.bind("<Left>", make_nav_handler(0, -1, "student_id", r_idx))
                    sid_combo.bind("<Shift-Tab>", make_nav_handler(0, -1, "student_id", r_idx))
                    sid_combo.bind("<Right>", make_nav_handler(0, 1, "student_id", r_idx))
                    sid_combo.bind("<Tab>", make_nav_handler(0, 1, "student_id", r_idx))

                    ename_combo.bind("<Up>", make_nav_handler(-1, 0, "english_name", r_idx))
                    ename_combo.bind("<Down>", make_nav_handler(1, 0, "english_name", r_idx))
                    ename_combo.bind("<Left>", make_nav_handler(0, -1, "english_name", r_idx))
                    ename_combo.bind("<Shift-Tab>", make_nav_handler(0, -1, "english_name", r_idx))

                    row_counter += 1

            conn_l.close()
            
            if hasattr(pop, "active_cell"):
                focus_cell(pop.active_cell[0], pop.active_cell[1])
                
            canvas.configure(scrollregion=canvas.bbox("all"))

        prog_tree.bind("<<TreeviewSelect>>", load_lane_assignments)
        refresh_program_sidebar()

        actions_frm = tk.Frame(pop, bg="#ffffff")
        actions_frm.pack(fill="x", padx=15, pady=10)

        def add_manual_lane_row():
            selected = prog_tree.selection()
            if not selected:
                return
            p_id = prog_tree.item(selected[0], "tags")[0]

            conn_add = get_connection()
            try:
                cursor_add = conn_add.cursor()
                cursor_add.execute("SELECT MAX(heat_no), MAX(lane_no) FROM " + self.l_table + " WHERE event_no=?", (p_id,))
                max_r = cursor_add.fetchone()
                nxt_heat = max_r[0] if max_r and max_r[0] else 1
                nxt_lane = (max_r[1] + 1) if max_r and max_r[1] else 1
                if nxt_lane > 10:
                    nxt_lane = 1
                    nxt_heat += 1

                cursor_add.execute("INSERT INTO " + self.l_table + " (event_no, heat_no, lane_no, student_id) VALUES (?, ?, ?, NULL)", (p_id, nxt_heat, nxt_lane))
                conn_add.commit()
            finally:
                conn_add.close()

            load_lane_assignments()

        def remove_manual_lane_row():
            selected = prog_tree.selection()
            if not selected:
                return
            p_id = prog_tree.item(selected[0], "tags")[0]
            
            if messagebox.askyesno("Confirm Delete", "Remove the last lane registration entry for this event?", parent=pop):
                conn_del = get_connection()
                try:
                    cursor_del = conn_del.cursor()
                    cursor_del.execute("DELETE FROM " + self.l_table + " WHERE id = (SELECT MAX(id) FROM " + self.l_table + " WHERE event_no = ?)", (p_id,))
                    conn_del.commit()
                finally:
                    conn_del.close()
                load_lane_assignments()

        def print_individual_event():
            selected = prog_tree.selection()
            if not selected:
                messagebox.showwarning("Selection Required", "Please select an event from the Scheduled Program first.", parent=pop)
                return
            ev_no_str = prog_tree.item(selected[0], "values")[0]
            ev_code_str = prog_tree.item(selected[0], "values")[2]
            selected_event_str = f"{ev_no_str} | {ev_code_str}"
            self._render_lane_and_record_sheets(self.day_type, selected_event_str, pop)

        def print_all_events():
            self._render_master_lane_distribution(self.day_type, pop)

        tk.Button(actions_frm, text="➕ Append New Lane Row", bg="#27ae60", fg="white", font=("Arial", 9, "bold"), command=add_manual_lane_row).pack(side="left", padx=5)
        tk.Button(actions_frm, text="❌ Remove Last Lane Row", bg="#e74c3c", fg="white", font=("Arial", 9, "bold"), command=remove_manual_lane_row).pack(side="left", padx=5)
        tk.Button(actions_frm, text="🖨️ By Individual Event", bg="#3498db", fg="white", font=("Arial", 9, "bold"), command=print_individual_event).pack(side="left", padx=5)
        tk.Button(actions_frm, text="🖨️ All Events by Event No. order", bg="#8e44ad", fg="white", font=("Arial", 9, "bold"), command=print_all_events).pack(side="left", padx=5)

    def open_print_menu(self):
        pop = tk.Toplevel(self)
        pop.title("1.2.3 Lane Distribution Print Menu")
        pop.geometry("480x400")
        pop.configure(bg="#ffffff")
        pop.grab_set()

        tk.Label(pop, text="1.2.3 Print Distribution & Record Sheets Menu", font=("Arial", 11, "bold"), bg="#2980b9", fg="white", pady=8).pack(fill="x")
        f = tk.Frame(pop, bg="#ffffff", padx=20, pady=20)
        f.pack(fill="both", expand=True)

        def print_distribution_report(filter_type="ALL"):
            open_print_preview_dialog(
                document_name=f"{self.day_type} Day Lane Distribution ({filter_type.capitalize()} Events)",
                p_table=self.p_table,
                day_type=self.day_type
            )

        tk.Button(f, text="🏃‍♂️ Print All Track Events Distributions", bg="#10ac84", fg="white", font=("Arial", 9, "bold"), height=2, command=lambda: print_distribution_report("TRACK"), cursor="hand2").pack(fill="x", pady=4)
        tk.Button(f, text="☄️ Print All Field Events Distributions", bg="#ff9f43", fg="white", font=("Arial", 9, "bold"), height=2, command=lambda: print_distribution_report("FIELD"), cursor="hand2").pack(fill="x", pady=4)
        tk.Button(f, text="📄 Print Full Meet Lane Distributions", bg="#54a0ff", fg="white", font=("Arial", 9, "bold"), height=2, command=lambda: print_distribution_report("ALL"), cursor="hand2").pack(fill="x", pady=4)
        tk.Button(f, text="❌ Close", bg="#7f8c8d", fg="white", font=("Arial", 9, "bold"), height=1, command=pop.destroy, cursor="hand2").pack(fill="x", pady=(15, 0))

    def _render_lane_and_record_sheets(self, day_program_str, selected_event_str, parent_window):
        is_heats = "Heats" in day_program_str
        p_table = self.p_table
        l_table = self.l_table
        day_type_name = "HEATS" if is_heats else "FINALS"

        conn = get_connection()
        cur = conn.cursor()

        cur.execute("PRAGMA table_info(events)")
        e_cols = {c[1].lower(): c[1] for c in cur.fetchall()}
        std_col = "standard_score" if "standard_score" in e_cols else ("standard_time" if "standard_time" in e_cols else "NULL")
        rec_col = "record_holder" if "record_holder" in e_cols else ("record_time" if "record_time" in e_cols else "NULL")

        cur.execute("SELECT setting_key, setting_value FROM system_settings WHERE setting_key IN ('heats_day', 'finals_day')")
        d_map = dict(cur.fetchall())
        meet_date = d_map.get("heats_day" if is_heats else "finals_day", "2026-10-29")

        q_ev = f"""
            SELECT p.event_no, p.event_code, COALESCE(e.event_name, p.event_code),
                   p.total_heats, e.grade, e.event_sex,
                   CASE WHEN UPPER(e.event_type) = 'F' OR UPPER(e.track_field) = 'F' THEN 'Field' ELSE 'Track' END,
                   COALESCE({std_col}, '--'), COALESCE({rec_col}, '--'),
                   COALESCE(p.event_time, '09:00')
            FROM {p_table} p
            LEFT JOIN events e ON p.event_code = e.event_code
        """
        params_ev = []

        if selected_event_str and not selected_event_str.startswith("All"):
            ev_code_clean = selected_event_str.split("|")[0].replace("Event #", "").strip()
            if ev_code_clean.isdigit():
                q_ev += " WHERE p.event_no = ?"
                params_ev.append(int(ev_code_clean))
            else:
                q_ev += " WHERE p.event_code = ?"
                params_ev.append(ev_code_clean)

        q_ev += " ORDER BY p.event_no ASC"
        cur.execute(q_ev, params_ev)
        scheduled_events = cur.fetchall()

        if not scheduled_events:
            conn.close()
            messagebox.showinfo("No Events", "No scheduled events found.", parent=parent_window)
            return

        heat_pages = []

        for ev in scheduled_events:
            ev_no = ev[0]
            ev_code = ev[1]
            ev_name = ev[2]
            tot_heats = ev[3] or 1
            grade = ev[4] or "--"
            sex = ev[5] or "--"
            ev_type = ev[6] or "Track"
            std_val = str(ev[7])
            rec_val = str(ev[8])
            ev_time = str(ev[9] or "09:00")

            cur.execute(f"""
                SELECT l.heat_no, l.lane_no, pt.class_name, pt.class_no, pt.house_code,
                       pt.english_name, pt.chinese_name, pt.id_no
                FROM {l_table} l
                LEFT JOIN participants pt ON l.student_id = pt.student_id
                WHERE l.event_no = ?
                ORDER BY l.heat_no ASC, l.lane_no ASC
            """, (ev_no,))
            lane_rows = cur.fetchall()

            if not lane_rows:
                lane_rows = [(1, lane_idx, "", "", "", "", "", "") for lane_idx in range(1, 11)]

            heats_dict = {}
            for lr in lane_rows:
                h_no = lr[0] or 1
                if h_no not in heats_dict:
                    heats_dict[h_no] = {}
                lane_no = lr[1] or 1
                heats_dict[h_no][lane_no] = lr

            for h_no in sorted(heats_dict.keys()):
                padded_rows = []
                for lane_idx in range(1, 11):
                    if lane_idx in heats_dict[h_no]:
                        padded_rows.append(heats_dict[h_no][lane_idx])
                    else:
                        padded_rows.append((h_no, lane_idx, "", "", "", "", "", ""))
                heats_dict[h_no] = padded_rows

            for h_no in sorted(heats_dict.keys()):
                entries = heats_dict[h_no]
                rows_for_table = []
                for entry in entries:
                    lane_no = str(entry[1] if entry[1] is not None else "--")
                    c_name = entry[2] or "--"
                    c_no = str(entry[3] if entry[3] is not None else "--")
                    house = entry[4] or "--"
                    eng_name = entry[5] or ""
                    chi_name = entry[6] or ""
                    full_name = f"{eng_name} {chi_name}".strip() or "--"
                    id_no = entry[7] or "--"

                    rows_for_table.append([
                        lane_no, c_name, c_no, house, full_name, id_no,
                        "", "", ""
                    ])

                meta_dict = {
                    "event_number": f"{ev_no}",
                    "event_time": ev_time,
                    "event_type": ev_type,
                    "event_code": ev_code,
                    "event_name": ev_name,
                    "grade": grade,
                    "sex": sex,
                    "heat_final": "Heat" if is_heats else "Final",
                    "heat_number": f"{h_no} of {tot_heats}",
                    "record_time": rec_val,
                    "standard_time": std_val,
                    "meet_type": day_type_name,
                    "meet_date": meet_date,
                    "total_participants": len(entries)
                }

                heat_pages.append({
                    "meta": meta_dict,
                    "rows": rows_for_table
                })

        conn.close()

        if not heat_pages:
            messagebox.showinfo("No Data", "No athlete allocations found for this printout.", parent=parent_window)
            return

        doc_title = f"{day_type_name} - Lane Distribution & Record Sheet"
        UniversalPrintDialog(
            parent_window,
            title=doc_title,
            doc_type="EVENT_RECORD_SHEET",
            event_pages=heat_pages
        )

    def _render_master_lane_distribution(self, day_program_str, parent_window):
        is_heats = "Heats" in day_program_str
        p_table = self.p_table
        l_table = self.l_table
        day_type_name = "HEATS" if is_heats else "FINALS"

        conn = get_connection()
        cur = conn.cursor()

        cur.execute(f"""
            SELECT p.event_no, COALESCE(p.event_time, '09:00'), COALESCE(e.event_name, p.event_code),
                   CASE WHEN UPPER(e.event_type) = 'F' OR UPPER(e.track_field) = 'F' THEN 'Field' ELSE 'Track' END,
                   COALESCE(e.event_sex, 'Mixed'), COALESCE(e.grade, 'Open'),
                   CASE WHEN p.is_final = 1 THEN 'Final' ELSE 'Heat' END,
                   p.total_heats, p.event_code
            FROM {p_table} p
            LEFT JOIN events e ON p.event_code = e.event_code
            ORDER BY p.event_no ASC
        """)
        programs = cur.fetchall()

        if not programs:
            conn.close()
            messagebox.showinfo("No Program", "No events scheduled.", parent=parent_window)
            return

        max_lanes = 10
        for p_row in programs:
            ev_no = p_row[0]
            cur.execute(f"SELECT MAX(lane_no) FROM {l_table} WHERE event_no = ?", (ev_no,))
            lane_res = cur.fetchone()
            if lane_res and lane_res[0] and lane_res[0] > max_lanes:
                max_lanes = lane_res[0]

        master_events_data = []

        for p_row in programs:
            ev_no = p_row[0]
            ev_time = p_row[1]
            ev_name = p_row[2]
            ev_tf = p_row[3]
            ev_sex = p_row[4]
            ev_grade = p_row[5]
            ev_status = p_row[6]
            tot_heats = p_row[7] or 1

            cur.execute(f"""
                SELECT l.heat_no, l.lane_no, pt.english_name, pt.chinese_name, pt.id_no,
                       pt.class_name, pt.class_no, pt.house_code
                FROM {l_table} l
                LEFT JOIN participants pt ON l.student_id = pt.student_id
                WHERE l.event_no = ?
                ORDER BY l.heat_no ASC, l.lane_no ASC
            """, (ev_no,))
            lane_records = cur.fetchall()

            heats_matrix = {}
            for lr in lane_records:
                h_idx = lr[0] or 1
                lane_idx = lr[1] or 1
                if h_idx not in heats_matrix:
                    heats_matrix[h_idx] = {}

                eng_name = lr[2] or ""
                chi_name = lr[3] or ""
                full_name = f"{eng_name} {chi_name}".strip() or ""
                id_no = lr[4] or ""
                c_name = lr[5] or ""
                c_no = str(lr[6] if lr[6] is not None else "")
                house = lr[7] or ""

                athlete_card = {
                    "name": full_name,
                    "id_no": id_no,
                    "class_info": f"{c_name}({c_no}) {house}".strip() if (c_name or c_no or house) else ""
                }
                heats_matrix[h_idx][lane_idx] = athlete_card

            grid_rows = []
            if heats_matrix:
                for h_num in sorted(heats_matrix.keys()):
                    row_cells = [str(h_num)]
                    for l_num in range(1, max_lanes + 1):
                        cell_data = heats_matrix[h_num].get(l_num, None)
                        row_cells.append(cell_data)
                    grid_rows.append(row_cells)
            else:
                row_cells = ["1"] + [None] * max_lanes
                grid_rows.append(row_cells)

            master_events_data.append({
                "header": f"Event No. ({ev_no})  Time : {ev_time}  {ev_name}  {ev_tf}  {ev_sex} {ev_grade}  {ev_status} Event",
                "rows": grid_rows
            })

        conn.close()

        UniversalPrintDialog(
            parent_window,
            title=f"{day_type_name} - Master Participant List for All Events",
            doc_type="MASTER_LANE_DISTRIBUTED",
            event_pages=master_events_data
        )


def save_lane_distribution(event_id, heat_assignments, db_path="sportsday.db"):
    """
    Saves generated heat/lane distributions to the database.
    heat_assignments should be a list of dicts:
    [{'heat_no': 1, 'lane_no': 1, 'athlete_id': 123}, ...]
    """
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    try:
        cursor.execute("DELETE FROM lane_distribution WHERE event_id = ?", (event_id,))
        for assign in heat_assignments:
            cursor.execute("""
                INSERT INTO lane_distribution (event_id, heat_no, lane_no, athlete_id)
                VALUES (?, ?, ?, ?)
            """, (event_id, assign['heat_no'], assign['lane_no'], assign['athlete_id']))
        conn.commit()
        print(f"Successfully saved {len(heat_assignments)} distributions for Event ID {event_id}.")
    except sqlite3.Error as e:
        conn.rollback()
        print(f"Database error while saving lane distribution: {e}")
    finally:
        conn.close()
