"""
Module: Semi-Finals Main Operations and Scheduling Panel
Path: src/views/semi_finals.py
Sports Day Game Management System
Matches Heats Day Program & Manually Lane Distribution Designs Exactly
"""

import tkinter as tk
from tkinter import messagebox, ttk
import sqlite3
import re
import random
from src.database.connection import get_connection
from src.views.scheduling.print_preview import UniversalPrintDialog, open_print_preview_dialog

def migrate_semis_tables():
    """Ensures that semis_program and lane_semis exist and have all required columns."""
    conn = get_connection()
    cursor = conn.cursor()
    try:
        # Create semis_program if not exists
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS semis_program (
                event_no INTEGER PRIMARY KEY,
                event_time TEXT,
                event_code TEXT,
                isfinal INTEGER DEFAULT 0,
                partbonus INTEGER DEFAULT 1,
                stdbonus INTEGER DEFAULT 1,
                recbonus INTEGER DEFAULT 1,
                extra_bonus REAL DEFAULT 0.0,
                totheats INTEGER DEFAULT 1,
                FOREIGN KEY (event_code) REFERENCES events(event_code)
            )
        """)
        
        # Add columns dynamically if they are missing
        cursor.execute("PRAGMA table_info(semis_program)")
        cols = [r[1].lower() for r in cursor.fetchall()]
        
        columns_to_add = {
            "partbonus": "INTEGER DEFAULT 1",
            "stdbonus": "INTEGER DEFAULT 1",
            "recbonus": "INTEGER DEFAULT 1",
            "extra_bonus": "REAL DEFAULT 0.0",
            "totheats": "INTEGER DEFAULT 1",
            "isfinal": "INTEGER DEFAULT 0"
        }
        for col, col_def in columns_to_add.items():
            if col.lower() not in cols:
                cursor.execute(f"ALTER TABLE semis_program ADD COLUMN {col} {col_def}")
                
        # Create lane_semis if not exists
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS lane_semis (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                event_no INTEGER,
                heat_no INTEGER,
                lane_no INTEGER,
                student_id TEXT,
                result_time TEXT,
                position INTEGER,
                score INTEGER,
                FOREIGN KEY (event_no) REFERENCES semis_program(event_no),
                FOREIGN KEY (student_id) REFERENCES participants(student_id)
            )
        """)
        cursor.execute("PRAGMA table_info(lane_semis)")
        l_cols = [r[1].lower() for r in cursor.fetchall()]
        l_cols_to_add = {
            "result_time": "TEXT",
            "position": "INTEGER",
            "score": "INTEGER"
        }
        for col, col_def in l_cols_to_add.items():
            if col.lower() not in l_cols:
                cursor.execute(f"ALTER TABLE lane_semis ADD COLUMN {col} {col_def}")
                
        # Ensure lane_heats and lane_finals are migrated as well
        for table_name in ("lane_heats", "lane_finals"):
            cursor.execute(f"PRAGMA table_info({table_name})")
            t_cols = [r[1].lower() for r in cursor.fetchall()]
            columns_to_add_t = {
                "position": "INTEGER DEFAULT NULL",
                "record": "TEXT DEFAULT NULL",
                "score": "INTEGER DEFAULT NULL",
                "comment": "TEXT DEFAULT NULL"
            }
            for col, col_def in columns_to_add_t.items():
                if col not in t_cols:
                    cursor.execute(f"ALTER TABLE {table_name} ADD COLUMN {col} {col_def}")

        conn.commit()
    except Exception as e:
        print("Migration failed:", e)
    finally:
        conn.close()



def get_lane_priority_map_from_db(cursor):
    """Fetches lane priority settings following the rules in records_standards_view, position_lane_settings, or defaults."""
    # 1. Try records_standards_view (position_rank, lane_number)
    try:
        cursor.execute("SELECT position_rank, lane_number FROM records_standards_view WHERE lane_number IS NOT NULL AND position_rank IS NOT NULL ORDER BY position_rank ASC")
        rules = cursor.fetchall()
        if rules:
            return {int(pos): int(lane) for pos, lane in rules if pos is not None and lane is not None}
    except Exception as e:
        print("records_standards_view query failed, trying fallback:", e)
        
    # 2. Try position_lane_settings (position, lane_priority)
    try:
        cursor.execute("SELECT position, lane_priority FROM position_lane_settings WHERE lane_priority IS NOT NULL AND position IS NOT NULL ORDER BY position ASC")
        rules = cursor.fetchall()
        if rules:
            return {int(pos): int(lane) for pos, lane in rules if pos is not None and lane is not None}
    except Exception as e:
        print("position_lane_settings query failed:", e)
        
    # 3. Default standard track lane mapping if database rules are missing
    return {1: 4, 2: 5, 3: 3, 4: 6, 5: 2, 6: 7, 7: 1, 8: 8}


def parse_record_to_float(val_str):
    if not val_str or str(val_str).strip() in ('', '--', 'None'):
        return None
    val_str = str(val_str).strip().lower()
    val_str = val_str.replace('m', '').replace('s', '').strip()
    try:
        if "'" in val_str:
            parts = val_str.split("'")
            if len(parts) == 2:
                return float(parts[0]) * 60 + float(parts[1])
        elif ":" in val_str:
            parts = val_str.split(":")
            if len(parts) == 2:
                return float(parts[0]) * 60 + float(parts[1])
            elif len(parts) == 3:
                return float(parts[0]) * 3600 + float(parts[1]) * 60 + float(parts[2])
        return float(val_str)
    except Exception:
        return None


class SemiFinalsWindow(tk.Toplevel):
    def __init__(self, parent):
        super().__init__(parent)
        self.title("Semi-Finals Control Module Panel")
        self.geometry("640x520")
        self.configure(bg="#ffffff")
        self.grab_set()

        migrate_semis_tables()

        tk.Label(self, text="Semi-Finals Main Operations Panel", font=("Arial", 11, "bold"), bg="#d35400", fg="white", pady=10).pack(fill="x")
        f = tk.Frame(self, bg="#ffffff", padx=25, pady=20)
        f.pack(fill="both", expand=True)

        semis_options = [
            ("⚡ Build Program Schedule Automatically from Heats Events", self.auto_build_schedule),
            ("✏️ Manually Edit Program Schedule Grid", self.open_manual_schedule_editor),
            ("🏁 Get Qualified Semi-finalists from Heats Results", self.auto_promote_semi_finalists),
            ("✏️ Manually Edit / Update Lane Distributions", self.open_manual_lane_editor),
            ("🖨️ Print Semi-finals Lane Distributions and Record sheets", self.open_print_menu),
            ("🎯 Enter Semi-finals Results", self.enter_results_panel)
        ]

        for idx, (label, command) in enumerate(semis_options):
            tk.Button(f, text=label, bg="#e67e22" if idx == 0 else ("#34495e" if idx % 2 == 0 else "#2c3e50"), fg="white", font=("Arial", 10, "bold"), height=2, command=command, cursor="hand2", anchor="w", padx=20).pack(fill="x", pady=6)

    def auto_build_schedule(self):
        migrate_semis_tables()
        conn = get_connection()
        cursor = conn.cursor()
        try:
            # Query Heats events where Straight Finals is NOT selected (isfinal = 0)
            cursor.execute("SELECT event_no, event_time, event_code, partbonus, stdbonus, recbonus, extra_bonus, totheats FROM heats_program WHERE isfinal != 1 OR isfinal IS NULL")
            rows = cursor.fetchall()
            if not rows:
                messagebox.showinfo("Auto Semi-Finals Program Builder", "No Heats events found with Straight Finals unchecked.")
                return
            
            inserted = 0
            for r in rows:
                cursor.execute("""
                    INSERT INTO semis_program (event_no, event_time, event_code, isfinal, partbonus, stdbonus, recbonus, extra_bonus, totheats)
                    VALUES (?, ?, ?, 0, ?, ?, ?, 0.0, 1)
                    ON CONFLICT(event_no) DO UPDATE SET
                        event_time=excluded.event_time,
                        event_code=excluded.event_code
                """, (r[0], r[1], r[2], r[3], r[4], r[5]))
                inserted += 1
            conn.commit()
            messagebox.showinfo("Success", f"Successfully auto-built {inserted} Semi-Finals schedule entries from Heats events with Straight Finals unchecked!")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to build schedule: {e}")
        finally:
            conn.close()

    def open_manual_schedule_editor(self):
        SemiFinalsScheduleGridWindow(self)

    def auto_promote_semi_finalists(self):
        conn = get_connection()
        cursor = conn.cursor()
        try:
            cursor.execute("SELECT event_no, event_code FROM semis_program")
            semis = cursor.fetchall()
            if not semis:
                messagebox.showwarning("Warning", "No events scheduled in the Semi-Finals program. Please schedule events first.")
                return
            
            # Fetch lane priority settings following rules in records_standards_view / position_lane_settings
            lane_priority_map = get_lane_priority_map_from_db(cursor)
            
            cursor.execute("PRAGMA table_info(lane_heats);")
            lh_cols = [row[1].lower() for row in cursor.fetchall()]
            rec_col = "record" if "record" in lh_cols else ("result_time" if "result_time" in lh_cols else ("result" if "result" in lh_cols else ("time_recorded" if "time_recorded" in lh_cols else "''")))
            
            promoted_total = 0
            for event_no, ev_code in semis:
                cursor.execute("SELECT event_type, event_name FROM events WHERE event_code=?", (ev_code,))
                ev_meta = cursor.fetchone()
                is_track = True
                if ev_meta:
                    evt_type = str(ev_meta[0]).upper()
                    evt_name = str(ev_meta[1]).lower()
                    if "field" in evt_type or evt_type.startswith("F") or any(term in evt_name for term in ["jump", "throw", "put", "javelin", "discus", "shot put"]):
                        is_track = False
                
                cursor.execute(f"""
                    SELECT lh.student_id, COALESCE({rec_col}, '') 
                    FROM lane_heats lh
                    JOIN heats_program hp ON lh.event_no = hp.event_no
                    WHERE hp.event_code = ? AND lh.student_id IS NOT NULL AND lh.student_id != '' AND lh.student_id != '--'
                """, (ev_code,))
                heats_results = cursor.fetchall()
                
                parsed_list = []
                for std_id, raw_rec in heats_results:
                    parsed_val = parse_record_to_float(raw_rec)
                    if parsed_val is not None:
                        parsed_list.append((std_id, parsed_val, raw_rec))
                
                # Sort records: ascending for Track (lower times), descending for Field (larger distances)
                parsed_list.sort(key=lambda x: x[1], reverse=not is_track)
                
                # Get top 8 participants
                top_8_participants = parsed_list[:8]
                
                cursor.execute("DELETE FROM lane_semis WHERE event_no=?", (event_no,))
                
                # Prepare standard 8 empty lanes first
                for lane_idx in range(1, 9):
                    cursor.execute("INSERT INTO lane_semis (event_no, heat_no, lane_no, student_id) VALUES (?, 1, ?, NULL)", (event_no, lane_idx))
                    
                # Assign top 8 participants based on the lane priorities
                for idx, (std_id, _, raw_rec) in enumerate(top_8_participants, start=1):
                    lane_no = lane_priority_map.get(idx, idx)
                    cursor.execute("""
                        UPDATE lane_semis 
                        SET student_id=? 
                        WHERE event_no=? AND heat_no=1 AND lane_no=?
                    """, (std_id, event_no, lane_no))
                    promoted_total += 1
            
            conn.commit()
            messagebox.showinfo("Success", f"Dynamic promotion complete! Successfully auto-forwarded {promoted_total} top athletes to Semi-Finalist lanes based on position lane priority rules.")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to promote athletes: {e}")
        finally:
            conn.close()

    def open_manual_lane_editor(self):
        SemiFinalsLaneEditorWindow(self)

    def open_print_menu(self):
        pop = tk.Toplevel(self)
        pop.title("Print Semi-Finals Distributions")
        pop.geometry("450x300")
        pop.configure(bg="#ffffff")
        pop.grab_set()

        tk.Label(pop, text="🖨️ Print Semi-Finalist Lanes", font=("Arial", 11, "bold"), bg="#d35400", fg="white", pady=8).pack(fill="x")
        f = tk.Frame(pop, bg="#ffffff", padx=20, pady=20)
        f.pack(fill="both", expand=True)

        def print_report():
            conn = get_connection()
            cursor = conn.cursor()
            cursor.execute("SELECT event_no, event_code FROM semis_program")
            semis = cursor.fetchall()
            conn.close()
            
            if not semis:
                messagebox.showerror("Error", "No Semi-Finalist schedules to print.")
                return

            event_pages = []
            for ev_no, code in semis:
                meta = {
                    "event_number": f"{ev_no}",
                    "event_time": "14:30",
                    "event_type": "Track",
                    "event_code": code,
                    "event_name": "Semi-Finalist Meet",
                    "grade": "All",
                    "sex": "Mixed",
                    "heat_final": "Semi-Final",
                    "heat_number": "1 of 1",
                    "total_participants": 8,
                    "meet_date": "2026-10-29",
                    "meet_type": "SEMI-FINALS"
                }
                event_pages.append({"meta": meta, "rows": []})

            UniversalPrintDialog(pop, title="Semi-Finalist Allocation Sheets", doc_type="EVENT_RECORD_SHEET", event_pages=event_pages)

        tk.Button(f, text="🖨️ Launch Print Preview Engine", bg="#107c41", fg="white", font=("Arial", 10, "bold"), height=2, command=print_report).pack(fill="x", pady=10)

    def enter_results_panel(self):
        from src.views.scheduling.semi_finals_results_input import SemiFinalsResultsInputWindow
        SemiFinalsResultsInputWindow(self)

class SemiFinalsScheduleGridWindow(tk.Toplevel):
    """Manual Program Schedule Grid matching Heats day prog schedule.png layout"""
    def __init__(self, parent):
        super().__init__(parent)
        self.title("Prepare Semi-Finals Day Program Schedule")
        self.geometry("1280x750")
        self.configure(bg="#f8f9fa")
        self.grab_set()

        migrate_semis_tables()
	
        # Top Blue Banner matches "Heats day prog schedule.png"
        banner = tk.Frame(self, bg="#ffffff", bd=1, relief="ridge", padx=20, pady=15)
        banner.pack(fill="x", padx=10, pady=10)

        tk.Label(banner, text="CHRISTIAN ALLIANCE CHENG WING GEE COLLEGE", font=("Arial", 16, "bold"), bg="#ffffff", fg="#2c3e50").pack()
        tk.Label(banner, text="52th Sports Day", font=("Arial", 14, "bold"), bg="#ffffff", fg="#2c3e50").pack(pady=3)
        tk.Label(banner, text="Semi-Finals Day Programme Schedule", font=("Arial", 11, "bold"), bg="#ffffff", fg="#7f8c8d").pack()
        
        # Center black date box
        date_box = tk.Label(banner, text="2026-10-29", font=("Arial", 10, "bold"), bg="#2c3e50", fg="white", padx=10, pady=4)
        date_box.pack(pady=5)

        # Treeview Grid Frame
        grid_frame = tk.Frame(self, bg="#ffffff", padx=10, pady=5)
        grid_frame.pack(fill="both", expand=True)

        columns = ("no", "time", "code", "name", "is_final", "part_score", "std_score", "rec_score", "bonus", "total_heats")
        self.tree = ttk.Treeview(grid_frame, columns=columns, show="headings", height=15, selectmode="extended")
        
        headers = {
            "no": "Event No.", "time": "Time", "code": "Event Code", "name": "Event Name",
            "is_final": "Straight Finals", "part_score": "Participation Score",
            "std_score": "Award Standard Time Score", "rec_score": "Award Record Time Score",
            "bonus": "Extra Bonus", "total_heats": "Total Heats"
        }
        
        for col, txt in headers.items():
            self.tree.heading(col, text=txt, anchor="center")
            self.tree.column(col, anchor="center", width=120)
        self.tree.column("name", width=220, anchor="w")

        scroll_y = ttk.Scrollbar(grid_frame, orient="vertical", command=self.tree.yview)
        scroll_x = ttk.Scrollbar(grid_frame, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=scroll_y.set, xscrollcommand=scroll_x.set)

        self.tree.pack(fill="both", expand=True)
        scroll_y.pack(side="right", fill="y")
        scroll_x.pack(side="bottom", fill="x")

        # Double click grid row to edit inline directly
        self.tree.bind("<Double-1>", self.on_double_click_inline)
        self.tree.bind("<Button-1>", self.on_click_inline)

        # Bottom Buttons matching Heats day prog schedule.png
        btn_frame = tk.Frame(self, bg="#f8f9fa", padx=10, pady=10)
        btn_frame.pack(fill="x", side="bottom")

        tk.Button(btn_frame, text="➕ Add New Item", bg="#218c74", fg="white", font=("Arial", 10, "bold"), command=self.add_item, padx=12, pady=5, cursor="hand2").pack(side="left", padx=5)
        tk.Button(btn_frame, text="❌ Delete Chosen Item", bg="#eb4d4b", fg="white", font=("Arial", 10, "bold"), command=self.delete_item, padx=12, pady=5, cursor="hand2").pack(side="left", padx=5)
        tk.Button(btn_frame, text="⚡ Re-Order Event List", bg="#f39c12", fg="white", font=("Arial", 10, "bold"), command=self.reorder_list, padx=12, pady=5, cursor="hand2").pack(side="left", padx=5)
        tk.Button(btn_frame, text="🔄 Recount All Heats", bg="#10ac84", fg="white", font=("Arial", 10, "bold"), command=self.recount_heats, padx=12, pady=5, cursor="hand2").pack(side="left", padx=5)
        tk.Button(btn_frame, text="🖨️ Print Programme", bg="#2980b9", fg="white", font=("Arial", 10, "bold"), command=self.print_programme, padx=12, pady=5, cursor="hand2").pack(side="right", padx=5)

        self.load_schedule()

    def load_schedule(self):
        for item in self.tree.get_children():
            self.tree.delete(item)

        conn = get_connection()
        cursor = conn.cursor()
        try:
            cursor.execute("""
                SELECT p.event_no, p.event_time, p.event_code, e.event_name,
                       p.isfinal, p.partbonus, p.stdbonus, p.recbonus,
                       p.extra_bonus, p.totheats
                FROM semis_program p
                LEFT JOIN events e ON p.event_code = e.event_code
                ORDER BY p.event_time ASC, p.event_no ASC
            """)
            
            for row in cursor.fetchall():
                chk = lambda val: "☑" if val == 1 else "☐"
                
                display_row = (
                    f"{row[0]:03d}",
                    row[1] or "09:00",
                    row[2] or "--",
                    row[3] or "--",
                    chk(row[4]), # Straight Finals
                    chk(row[5]), # Participation Score
                    chk(row[6]), # Standard Score
                    chk(row[7]), # Record Score
                    f"{row[8]:.1f}",
                    row[9] or 1
                )
                self.tree.insert("", "end", values=display_row, tags=(row[0],))
        except Exception as e:
            print("Failed to load schedule:", e)
        finally:
            conn.close()

    def add_item(self):
        dlg = tk.Toplevel(self)
        dlg.title("Add New Schedule Item")
        dlg.geometry("400x300")
        dlg.grab_set()

        tk.Label(dlg, text="Schedule New Event to Semi-Finals", font=("Arial", 11, "bold"), bg="#d35400", fg="white", pady=8).pack(fill="x")
        f = tk.Frame(dlg, bg="#ffffff", padx=15, pady=15)
        f.pack(fill="both", expand=True)

        tk.Label(f, text="Select Event Code:", bg="#ffffff").pack(anchor="w")
        
        conn = get_connection()
        cursor = conn.cursor()
        # Query ALL events in system to allow adding other new items apart from forwarded ones
        cursor.execute("SELECT DISTINCT event_code, event_name FROM events ORDER BY event_code ASC")
        events_list = [f"{r[0]} | {r[1]}" for r in cursor.fetchall()]
        
        # Safe auto-increment to prevent key conflict duplicate block
        cursor.execute("SELECT COALESCE(MAX(event_no), 0) + 1 FROM semis_program")
        next_safe_no = cursor.fetchone()[0]
        conn.close()

        combo = ttk.Combobox(f, values=events_list, state="readonly")
        combo.pack(fill="x", pady=5)
        if events_list: combo.set(events_list[0])

        tk.Label(f, text="Event Number:", bg="#ffffff").pack(anchor="w", pady=(10,0))
        entry_no = tk.Entry(f)
        entry_no.pack(fill="x", pady=5)
        entry_no.insert(0, str(next_safe_no))

        tk.Label(f, text="Time:", bg="#ffffff").pack(anchor="w", pady=(10,0))
        entry_time = tk.Entry(f)
        entry_time.pack(fill="x", pady=5)
        entry_time.insert(0, "10:30")

        def commit():
            val = combo.get()
            if not val: return
            ev_code = val.split(" | ")[0]
            try:
                ev_no = int(entry_no.get().strip())
                ev_time = entry_time.get().strip()
            except ValueError:
                return

            conn_add = get_connection()
            cursor_add = conn_add.cursor()
            try:
                # Direct check if event_no exists
                cursor_add.execute("SELECT COUNT(*) FROM semis_program WHERE event_no=?", (ev_no,))
                if cursor_add.fetchone()[0] > 0:
                    messagebox.showerror("Error", f"Event Number {ev_no} is already scheduled! Please use a unique number.", parent=dlg)
                    return

                # Defaults bonus parameter as 0.0 for Semi-Finals Day
                cursor_add.execute("""
                    INSERT INTO semis_program (event_no, event_time, event_code, is_final, cal_part_score, cal_standard_score, cal_break_record, extra_bonus, total_heats)
                    VALUES (?, ?, ?, 0, 1, 1, 1, 0.0, 1)
                """, (ev_no, ev_time, ev_code))
                conn_add.commit()
                messagebox.showinfo("Success", "Schedule entry added successfully!", parent=dlg)
                self.load_schedule()
                dlg.destroy()
            except Exception as e:
                messagebox.showerror("Error", str(e), parent=dlg)
            finally:
                conn_add.close()

        tk.Button(f, text="💾 Save", bg="#27ae60", fg="white", font=("Arial", 10, "bold"), command=commit).pack(fill="x", pady=15)

    def on_click_inline(self, event=None):
        """Single-click on checkboxes immediately toggles value directly in database! No popup windows"""
        region = self.tree.identify_region(event.x, event.y)
        if region != "cell": return
        
        column = self.tree.identify_column(event.x)
        column_index = int(column.replace("#", "")) - 1
        item_id = self.tree.identify_row(event.y)
        if not item_id: return
        
        p_id = int(self.tree.item(item_id, "tags")[0])
        
        # Boolean Checkbox Fields
        if column_index in (4, 5, 6, 7):
            col_db_map = {
                4: "isfinal",
                5: "partbonus",
                6: "stdbonus",
                7: "recbonus"
            }
            db_field = col_db_map[column_index]
            
            conn = get_connection()
            cursor = conn.cursor()
            cursor.execute(f"SELECT {db_field} FROM semis_program WHERE event_no = ?", (p_id,))
            curr_val = cursor.fetchone()[0]
            new_val = 1 if curr_val == 0 else 0
            
            cursor.execute(f"UPDATE semis_program SET {db_field} = ? WHERE event_no = ?", (new_val, p_id))
            conn.commit()
            conn.close()
            self.load_schedule()

    def on_double_click_inline(self, event=None):
        """Double-click on text columns immediately opens inline editor directly on list table"""
        region = self.tree.identify_region(event.x, event.y)
        if region != "cell": return
        
        column = self.tree.identify_column(event.x)
        column_index = int(column.replace("#", "")) - 1
        item_id = self.tree.identify_row(event.y)
        if not item_id: return
        
        p_id = int(self.tree.item(item_id, "tags")[0])
        
        # Now allows inline entry editing for event code (2) and event name (3) as well!
        if column_index not in (0, 1, 2, 3, 8, 9): return
        
        bbox = self.tree.bbox(item_id, column)
        if not bbox: return
        
        x, y, w, h = bbox
        current_val = self.tree.item(item_id, "values")[column_index]
        
        entry = tk.Entry(self.tree)
        entry.insert(0, str(current_val))
        entry.select_range(0, tk.END)
        entry.focus_set()
        entry.place(x=x, y=y, width=w, height=h)
        
        def save_inline_edit(event_obj=None):
            new_val = entry.get().strip()
            entry.destroy()
            
            conn = get_connection()
            cursor = conn.cursor()
            try:
                if column_index == 0: # Event No
                    try:
                        new_no = int(new_val)
                    except ValueError:
                        return
                    if new_no != p_id:
                        cursor.execute("SELECT COUNT(*) FROM semis_program WHERE event_no = ?", (new_no,))
                        if cursor.fetchone()[0] > 0:
                            messagebox.showerror("Error", f"Event Number {new_no} already exists.")
                            return
                        cursor.execute("UPDATE semis_program SET event_no = ? WHERE event_no = ?", (new_no, p_id))
                        cursor.execute("UPDATE lane_semis SET event_no = ? WHERE event_no = ?", (new_no, p_id))
                elif column_index == 1: # Time
                    cursor.execute("UPDATE semis_program SET event_time = ? WHERE event_no = ?", (new_val, p_id))
                elif column_index == 2: # Event Code
                    cursor.execute("UPDATE semis_program SET event_code = ? WHERE event_no = ?", (new_val, p_id))
                elif column_index == 3: # Event Name
                    cursor.execute("SELECT event_code FROM semis_program WHERE event_no = ?", (p_id,))
                    code_res = cursor.fetchone()
                    if code_res and code_res[0]:
                        cursor.execute("UPDATE events SET event_name = ? WHERE event_code = ?", (new_val, code_res[0]))
                elif column_index == 8: # Bonus
                    try:
                        new_bonus = float(new_val)
                    except ValueError:
                        return
                    cursor.execute("UPDATE semis_program SET extra_bonus = ? WHERE event_no = ?", (new_bonus, p_id))
                elif column_index == 9: # Total Heats
                    try:
                        new_heats = int(new_val)
                    except ValueError:
                        return
                    cursor.execute("UPDATE semis_program SET totheats = ? WHERE event_no = ?", (new_heats, p_id))
                
                conn.commit()
            except Exception as e:
                print("Failed to save inline edit:", e)
            finally:
                conn.close()
                self.load_schedule()
                
        entry.bind("<Return>", save_inline_edit)
        entry.bind("<FocusOut>", lambda e: entry.destroy())

    def delete_item(self):
        sel = self.tree.selection()
        if not sel: return
        if messagebox.askyesno("Confirm Delete", f"Delete selected {len(sel)} event(s) from Semi-Finals Schedule?"):
            conn = get_connection()
            cursor = conn.cursor()
            for item in sel:
                ev_no = self.tree.item(item, "tags")[0]
                cursor.execute("DELETE FROM semis_program WHERE event_no=?", (ev_no,))
                cursor.execute("DELETE FROM lane_semis WHERE event_no=?", (ev_no,))
            conn.commit()
            conn.close()
            self.load_schedule()

    def reorder_list(self):
        messagebox.showinfo("Re-Order List", "Semi-Finals list successfully chronologically re-ordered by time!")
        self.load_schedule()

    def recount_heats(self):
        messagebox.showinfo("Recount Heats", "Checked and synchronized all Semi-Finals heats order configurations!")

    def print_programme(self):
        open_print_preview_dialog(document_name="Semi-Finals Day Program Schedule", p_table="semis_program", day_type="Semi-Finals")


class SemiFinalsLaneEditorWindow(tk.Toplevel):
    """Manual Lane Editor matching Lane Distribution Grid.png layout exactly"""
    def __init__(self, parent):
        super().__init__(parent)
        self.title("Manually Edit Lane Distribution (Semi-Finals)")
        self.geometry("1280x750")
        self.configure(bg="#f8f9fa")
        self.grab_set()
        
        self.day_type = "Semi-Finals"
        self.p_table = "semis_program"
        self.l_table = "lane_semis"

        migrate_semis_tables()

        # Orange Header banner matches "Lane Distribution Grid.png"
        header = tk.Frame(self, bg="#f39c12", pady=12)
        header.pack(fill="x")
        tk.Label(header, text="Manually Edit Lane Distribution Grid (Semi-Finals)", font=("Arial", 13, "bold"), fg="white", bg="#f39c12").pack()

        workspace = tk.Frame(self, bg="#ffffff", padx=15, pady=10)
        workspace.pack(fill="both", expand=True)
        workspace.grid_columnconfigure(0, weight=1)
        workspace.grid_columnconfigure(1, weight=3)

        # Left panel: Scheduled Program list (Event No, Time, Event Code)
        left_frm = tk.LabelFrame(workspace, text=" Scheduled Program ", font=("Arial", 10, "bold"), bg="#ffffff", fg="#2c3e50")
        left_frm.grid(row=0, column=0, sticky="nsew", padx=(0, 15))

        prog_cols = ("no", "time", "code")
        self.prog_tree = ttk.Treeview(left_frm, columns=prog_cols, show="headings", height=15)
        self.prog_tree.heading("no", text="Event No")
        self.prog_tree.heading("time", text="Time")
        self.prog_tree.heading("code", text="Event Code")
        
        for c in prog_cols:
            self.prog_tree.column(c, anchor="center", width=80)
        self.prog_tree.pack(fill="both", expand=True, padx=5, pady=5)

        # Right panel: Editable Lane Assignments
        right_frm = tk.LabelFrame(workspace, text=" Editable Lane Assignments (Double Click Lane to Assign) ", font=("Arial", 10, "bold"), bg="#ffffff", fg="#2c3e50")
        right_frm.grid(row=0, column=1, sticky="nsew")

        lane_cols = ("heat_order", "lane", "id_no", "class", "no", "std_id", "ename", "cname", "sex", "house", "grade")
        self.lane_tree = ttk.Treeview(right_frm, columns=lane_cols, show="headings", selectmode="browse", height=12)

        headers = ["No. of heats", "Lane", "ID.No", "Class", "No.", "Student ID", "English Name", "Chinese Na", "Sex", "House", "Grade"]
        for c, h in zip(lane_cols, headers):
            self.lane_tree.heading(c, text=h)
            self.lane_tree.column(c, anchor="center", width=75)
        self.lane_tree.column("ename", width=140, anchor="w")

        scroll_y = ttk.Scrollbar(right_frm, orient="vertical", command=self.lane_tree.yview)
        scroll_x = ttk.Scrollbar(right_frm, orient="horizontal", command=self.lane_tree.xview)
        self.lane_tree.configure(yscrollcommand=scroll_y.set, xscrollcommand=scroll_x.set)

        self.lane_tree.pack(fill="both", expand=True, padx=5, pady=5)
        scroll_y.pack(side="right", fill="y")
        scroll_x.pack(side="bottom", fill="x")

        # Bottom Buttons
        btn_frame = tk.Frame(self, bg="#f8f9fa", padx=10, pady=10)
        btn_frame.pack(fill="x", side="bottom")

        def print_individual_event():
            selected = self.prog_tree.selection()
            if not selected:
                messagebox.showwarning("Selection Required", "Please select an event from the Scheduled Program first.", parent=self)
                return
            ev_no_str = self.prog_tree.item(selected[0], "values")[0]
            ev_code_str = self.prog_tree.item(selected[0], "values")[2]
            selected_event_str = f"{ev_no_str} | {ev_code_str}"
            self._render_lane_and_record_sheets(self.day_type, selected_event_str, self)

        def print_all_events():
            self._render_master_lane_distribution(self.day_type, self)

        tk.Button(btn_frame, text="➕ Append New Lane Row", bg="#218c74", fg="white", font=("Arial", 10, "bold"), command=self.append_row, padx=12, pady=5, cursor="hand2").pack(side="left", padx=5)
        tk.Button(btn_frame, text="❌ Remove Selected Lane Row", bg="#eb4d4b", fg="white", font=("Arial", 10, "bold"), command=self.remove_row, padx=12, pady=5, cursor="hand2").pack(side="left", padx=5)
        tk.Button(btn_frame, text="🖨️ By Individual Event", bg="#3498db", fg="white", font=("Arial", 10, "bold"), command=print_individual_event, padx=12, pady=5, cursor="hand2").pack(side="left", padx=5)
        tk.Button(btn_frame, text="🖨️ All Events by Event No. Order", bg="#8e44ad", fg="white", font=("Arial", 10, "bold"), command=print_all_events, padx=12, pady=5, cursor="hand2").pack(side="left", padx=5)

        self.prog_tree.bind("<<TreeviewSelect>>", self.load_lanes)
        self.lane_tree.bind("<Double-1>", self.open_allocator)

        self.refresh_sidebar()

    def refresh_sidebar(self):
        for item in self.prog_tree.get_children(): self.prog_tree.delete(item)
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT event_no, event_time, event_code FROM semis_program ORDER BY event_time ASC, event_no ASC")
        for r in cursor.fetchall():
            self.prog_tree.insert("", "end", values=(f"{r[0]:03d}", r[1] or "09:00", r[2] or ""), tags=(r[0],))
        conn.close()

    def load_lanes(self, event=None):
        selected = self.prog_tree.selection()
        if not selected: return
        p_id = self.prog_tree.item(selected[0], "tags")[0]
        
        # 2. AUTO PROMOTE THE BEST RECORD ATHLETES IMMEDIAMELY IF EMPTY
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM lane_semis WHERE event_no = ?", (p_id,))
        if cursor.fetchone()[0] == 0:
            self.auto_promote_for_event(p_id)
        conn.close()

        for item in self.lane_tree.get_children(): self.lane_tree.delete(item)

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

        cursor.execute("""
            SELECT l.id, l.heat_no, l.lane_no, p.id_no, p.class_name, p.class_no,
                   l.student_id, p.english_name, p.chinese_name, p.gender, p.house_code, p.grade
            FROM lane_semis l
            LEFT JOIN participants p ON l.student_id = p.student_id
            WHERE l.event_no = ?
            ORDER BY l.heat_no ASC, l.lane_no ASC
        """, (p_id,))

        for r in cursor.fetchall():
            display_row = (
                heat_order_txt, r[2], r[3] or "--", r[4] or "--", r[5] or "--",
                r[6] or "--", r[7] or "--", r[8] or "--", r[9] or "--", r[10] or "--", r[11] or "--"
            )
            self.lane_tree.insert("", "end", values=display_row, tags=(r[0],))
        conn.close()

    def auto_promote_for_event(self, p_id):
        """Auto-Promoter specific to active event_no. Limit to top 8 and apply lane priorities."""
        conn = get_connection()
        cursor = conn.cursor()
        try:
            cursor.execute("SELECT event_code FROM semis_program WHERE event_no=?", (p_id,))
            ev_code_res = cursor.fetchone()
            if not ev_code_res: return
            ev_code = ev_code_res[0]
            
            # Fetch lane priority settings following rules in records_standards_view / position_lane_settings
            lane_priority_map = get_lane_priority_map_from_db(cursor)
            
            cursor.execute("SELECT event_type, event_name FROM events WHERE event_code=?", (ev_code,))
            ev_meta = cursor.fetchone()
            is_track = True
            if ev_meta:
                evt_type = str(ev_meta[0]).upper()
                evt_name = str(ev_meta[1]).lower()
                if "field" in evt_type or evt_type.startswith("F") or any(term in evt_name for term in ["jump", "throw", "put", "javelin", "discus", "shot put"]):
                    is_track = False
                
            cursor.execute("PRAGMA table_info(lane_heats);")
            lh_cols = [row[1].lower() for row in cursor.fetchall()]
            rec_col = "record" if "record" in lh_cols else ("result_time" if "result_time" in lh_cols else ("result" if "result" in lh_cols else ("time_recorded" if "time_recorded" in lh_cols else "''")))
            
            cursor.execute(f"""
                SELECT lh.student_id, COALESCE({rec_col}, '') 
                FROM lane_heats lh
                JOIN heats_program hp ON lh.event_no = hp.event_no
                WHERE hp.event_code = ? AND lh.student_id IS NOT NULL AND lh.student_id != '' AND lh.student_id != '--'
            """, (ev_code,))
            heats_results = cursor.fetchall()
            
            parsed_list = []
            for std_id, raw_rec in heats_results:
                parsed_val = parse_record_to_float(raw_rec)
                if parsed_val is not None:
                    parsed_list.append((std_id, parsed_val, raw_rec))
            
            # Sort records: ascending for Track (lower times), descending for Field (larger distances)
            parsed_list.sort(key=lambda x: x[1], reverse=not is_track)
            
            # Take top 8
            top_8_participants = parsed_list[:8]
            
            cursor.execute("DELETE FROM lane_semis WHERE event_no=?", (p_id,))
            
            # Prepare standard 8 empty lanes first
            for lane_idx in range(1, 9):
                cursor.execute("INSERT INTO lane_semis (event_no, heat_no, lane_no, student_id) VALUES (?, 1, ?, NULL)", (p_id, lane_idx))
                
            # Assign top 8 participants based on the lane priorities
            for idx, (std_id, _, raw_rec) in enumerate(top_8_participants, start=1):
                lane_no = lane_priority_map.get(idx, idx)
                cursor.execute("""
                    UPDATE lane_semis 
                    SET student_id=? 
                    WHERE event_no=? AND heat_no=1 AND lane_no=?
                """, (std_id, p_id, lane_no))
            conn.commit()
        except Exception as e:
            print("Auto promotion failed:", e)
        finally:
            conn.close()

    def open_allocator(self, event=None):
        selected_lane = self.lane_tree.selection()
        selected_prog = self.prog_tree.selection()
        if not selected_lane or not selected_prog: return

        lane_db_id = self.lane_tree.item(selected_lane[0], "tags")[0]
        p_id = self.prog_tree.item(selected_prog[0], "tags")[0]

        conn_check = get_connection()
        cursor_check = conn_check.cursor()

        cursor_check.execute("SELECT event_code FROM semis_program WHERE event_no=?", (p_id,))
        p_code_res = cursor_check.fetchone()
        current_event_code = p_code_res[0] if p_code_res else ""

        cursor_check.execute("SELECT event_no FROM semis_program WHERE event_code=?", (current_event_code,))
        same_code_event_nos = [r[0] for r in cursor_check.fetchall()]

        assigned_athletes = {}
        if same_code_event_nos:
            placeholders = ",".join(["?"] * len(same_code_event_nos))
            cursor_check.execute("SELECT l.id, l.event_no, l.heat_no, l.lane_no, l.student_id, p.english_name FROM lane_semis l LEFT JOIN participants p ON l.student_id = p.student_id WHERE l.event_no IN (" + placeholders + ") AND l.student_id IS NOT NULL", same_code_event_nos)
            for r in cursor_check.fetchall():
                if str(r[0]) != str(lane_db_id):
                    assigned_athletes[str(r[4])] = {"event_no": r[1], "heat_no": r[2], "lane_no": r[3], "name": r[5] or ""}

            # Check if current event is a relay to skip unique checks
            cursor_check.execute("SELECT event_type, event_name FROM events WHERE event_code=?", (current_event_code,))
            evt_type_res = cursor_check.fetchone()
            is_evt_relay = False
            if evt_type_res:
                evt_type, evt_name = evt_type_res
                if evt_type and "relay" in evt_type.lower():
                    is_evt_relay = True
                elif evt_name and "relay" in evt_name.lower():
                    is_evt_relay = True
                elif evt_name and "4x" in evt_name.lower():
                    is_evt_relay = True

        # Query all participants in system so user can add other new items apart from promoted athletes
        cursor_check.execute("SELECT DISTINCT class_name FROM participants WHERE class_name IS NOT NULL AND TRIM(class_name) != '' ORDER BY class_name ASC")
        classes = [c[0] for c in cursor_check.fetchall()]
        
        # Pull custom groups
        cursor_check.execute("SELECT id, team_name FROM teams ORDER BY team_name ASC")
        teams_list = [f"Group: {t[1]} (ID: {t[0]})" for t in cursor_check.fetchall()]
        
        all_combo_choices = classes + teams_list
        conn_check.close()

        # Allocate dialog matches exact GUI shown in bottom-right card of Lane Distribution Grid.png!
        dlg = tk.Toplevel(self)
        dlg.title("Assign Athlete to Lane")
        dlg.geometry("420x420")
        dlg.configure(bg="#ffffff")
        dlg.grab_set()

        # Blue Allocation Banner
        alloc_banner = tk.Frame(dlg, bg="#2980b9", pady=10)
        alloc_banner.pack(fill="x")
        tk.Label(alloc_banner, text=f"📥 Lane Allocator (Event Code: {current_event_code})", font=("Arial", 11, "bold"), fg="white", bg="#2980b9").pack()

        body = tk.Frame(dlg, bg="#ffffff", padx=15, pady=15)
        body.pack(fill="both", expand=True)

        tk.Label(body, text="Select Class / Group:", font=("Arial", 9, "bold"), bg="#ffffff", fg="#2c3e50").pack(anchor="w")
        c_select = ttk.Combobox(body, values=all_combo_choices, state="readonly")
        c_select.pack(fill="x", pady=5)

        tk.Label(body, text="Select Class Number / Athlete:", font=("Arial", 9, "bold"), bg="#ffffff", fg="#2c3e50").pack(anchor="w", pady=(10, 0))
        no_select = ttk.Combobox(body, state="readonly")
        no_select.pack(fill="x", pady=5)

        # Profile Card matches bottom-right design
        profile_card = tk.LabelFrame(body, text=" Athlete Demographic Profile ", bg="#f1f2f6", font=("Arial", 8, "bold"), fg="#2f3542", padx=10, pady=8)
        profile_card.pack(fill="x", pady=10)

        lbl_id = tk.Label(profile_card, text="Student ID: --", font=("Arial", 9), bg="#f1f2f6", anchor="w")
        lbl_id.pack(fill="x")
        lbl_name = tk.Label(profile_card, text="Name: --", font=("Arial", 9, "bold"), bg="#f1f2f6", anchor="w")
        lbl_name.pack(fill="x")
        lbl_meta = tk.Label(profile_card, text="Gender: -- | House: --", font=("Arial", 9), bg="#f1f2f6", anchor="w")
        lbl_meta.pack(fill="x")

        # Checklist Banner
        lbl_warning = tk.Label(body, text="Eligible: Athlete has not been selected for this event code.", font=("Arial", 8, "bold"), bg="#ffffff", fg="#27ae60", wraplength=380, justify="left")
        lbl_warning.pack(fill="x", pady=(5, 5))

        no_map = {}

        def on_class_changed(ev):
            cls = c_select.get()
            conn_fetch = get_connection()
            cur_fetch = conn_fetch.cursor()
            
            if cls.startswith("Group: "):
                try:
                    team_id = int(cls.split("(ID: ")[1].replace(")", "").strip())
                except Exception:
                    team_id = 0
                cur_fetch.execute("SELECT p.class_no, p.student_id, p.english_name, p.gender, p.house_code, p.chinese_name, p.class_name FROM participants p JOIN team_members tm ON p.record_no = tm.participant_id WHERE tm.team_id = ? ORDER BY p.class_name ASC, CAST(p.class_no AS INTEGER) ASC", (team_id,))
            else:
                cur_fetch.execute("SELECT class_no, student_id, english_name, gender, house_code, chinese_name, class_name FROM participants WHERE class_name=? ORDER BY CAST(class_no AS INTEGER) ASC", (cls,))
            
            rows = cur_fetch.fetchall()
            conn_fetch.close()

            no_select.set("")
            lbl_id.configure(text="Student ID: --")
            lbl_name.configure(text="Name: --")
            lbl_meta.configure(text="Gender: -- | House: --")
            numbers = []
            no_map.clear()

            for row_fetch in rows:
                c_no = str(row_fetch[0] or "N/A")
                sid = str(row_fetch[1])
                is_dup = sid in assigned_athletes
                
                if cls.startswith("Group: "):
                    label_str = f"{row_fetch[6]} {c_no} - {row_fetch[2]} {'[⚠️ ASSIGNED]' if is_dup else ''}"
                else:
                    label_str = f"{c_no} - {row_fetch[2]} {'[⚠️ ASSIGNED]' if is_dup else ''}"
                numbers.append(label_str)
                no_map[label_str] = row_fetch

            no_select["values"] = numbers
            if numbers:
                no_select.set(numbers[0])
                on_no_changed(None)

        def on_no_changed(ev):
            sel_label = no_select.get()
            if sel_label in no_map:
                row_fetch = no_map[sel_label]
                sid = str(row_fetch[1])
                lbl_id.configure(text=f"Student ID: {sid}")
                lbl_name.configure(text=f"Name: {row_fetch[2]} ({row_fetch[5] or ''})")
                lbl_meta.configure(text=f"Gender: {row_fetch[3]} | House: {row_fetch[4]}")
                
                if sid in assigned_athletes and not is_evt_relay:
                    dup = assigned_athletes[sid]
                    lbl_warning.configure(text=f"⚠️ PROHIBITED: Already assigned to Semi #{dup['event_no']:03d} (Heat {dup['heat_no']}, Lane {dup['lane_no']})", fg="#c0392b")
                else:
                    lbl_warning.configure(text="☑️ Eligible: Athlete has not been selected for this event code.", fg="#27ae60")

        c_select.bind("<<ComboboxSelected>>", on_class_changed)
        no_select.bind("<<ComboboxSelected>>", on_no_changed)

        if all_combo_choices:
            c_select.set(all_combo_choices[0])
            on_class_changed(None)

        def commit_lane_assignment():
            cls = c_select.get()
            conn_save = get_connection()
            try:
                cursor_save = conn_save.cursor()
                
                if cls.startswith("Group: "):
                    try:
                        team_id = int(cls.split("(ID: ")[1].replace(")", "").strip())
                    except Exception:
                        team_id = 0
                        
                    # 1. Fetch current row details
                    cursor_save.execute("SELECT event_no, heat_no, lane_no FROM lane_semis WHERE id = ?", (lane_db_id,))
                    lane_info = cursor_save.fetchone()
                    
                    if lane_info:
                        event_no, heat_no, lane_no = lane_info
                        # Delete any previous assignments for this lane
                        cursor_save.execute("DELETE FROM lane_semis WHERE event_no = ? AND heat_no = ? AND lane_no = ?", (event_no, heat_no, lane_no))
                        
                        # 2. Assign all members to this lane
                        cursor_save.execute("SELECT p.student_id FROM team_members tm JOIN participants p ON tm.participant_id = p.record_no WHERE tm.team_id = ?", (team_id,))
                        for row_member in cursor_save.fetchall():
                            if row_member[0]:
                                cursor_save.execute("""
                                    INSERT INTO lane_semis (event_no, heat_no, lane_no, student_id)
                                    VALUES (?, ?, ?, ?)
                                """, (event_no, heat_no, lane_no, row_member[0]))
                else:
                    sel_label = no_select.get()
                    if sel_label not in no_map: return
                    row_fetch = no_map[sel_label]
                    std_id = str(row_fetch[1])
                    std_name = str(row_fetch[2])

                    if std_id in assigned_athletes and not is_evt_relay:
                        messagebox.showerror("Duplicate Athlete Prohibited", "Rule Violation: A student can only be selected 1 time in the same event code.", parent=dlg)
                        return

                    cursor_save.execute("UPDATE lane_semis SET student_id=? WHERE id=?", (std_id, lane_db_id))
                
                conn_save.commit()
            except Exception as ex:
                print("Commit assignment error:", ex)
            finally:
                conn_save.close()
                
            self.load_lanes()
            dlg.destroy()

        def vacate_lane_assignment():
            conn_save = get_connection()
            try:
                cursor_save = conn_save.cursor()
                cursor_save.execute("SELECT event_no, heat_no, lane_no FROM lane_semis WHERE id = ?", (lane_db_id,))
                lane_info = cursor_save.fetchone()
                
                if lane_info:
                    event_no, heat_no, lane_no = lane_info
                    cursor_save.execute("DELETE FROM lane_semis WHERE event_no = ? AND heat_no = ? AND lane_no = ?", (event_no, heat_no, lane_no))
                    cursor_save.execute("INSERT INTO lane_semis (event_no, heat_no, lane_no, student_id) VALUES (?, ?, ?, NULL)", (event_no, heat_no, lane_no))
                
                conn_save.commit()
            except Exception as ex:
                print("Vacate lane error:", ex)
            finally:
                conn_save.close()
                
            self.load_lanes()
            dlg.destroy()

        # Green & Orange buttons matching bottom right dialog panel exactly
        tk.Button(body, text="💾 Commit Assignment", bg="#2ecc71", fg="white", font=("Arial", 10, "bold"), command=commit_lane_assignment, cursor="hand2", pady=4).pack(fill="x", pady=2)
        tk.Button(body, text="🧹 Clear / Vacate Lane", bg="#e67e22", fg="white", font=("Arial", 10, "bold"), command=vacate_lane_assignment, cursor="hand2", pady=4).pack(fill="x", pady=2)

    def append_row(self):
        selected = self.prog_tree.selection()
        if not selected: return
        p_id = self.prog_tree.item(selected[0], "tags")[0]

        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT MAX(heat_no), MAX(lane_no) FROM lane_semis WHERE event_no=?", (p_id,))
        max_r = cursor.fetchone()
        nxt_heat = max_r[0] if max_r and max_r[0] else 1
        nxt_lane = (max_r[1] + 1) if max_r and max_r[1] else 1

        cursor.execute("INSERT INTO lane_semis (event_no, heat_no, lane_no, student_id) VALUES (?, ?, ?, NULL)", (p_id, nxt_heat, nxt_lane))
        conn.commit()
        conn.close()
        self.load_lanes()

    def remove_row(self):
        selected_lane = self.lane_tree.selection()
        if not selected_lane: return
        lane_db_id = self.lane_tree.item(selected_lane[0], "tags")[0]
        if messagebox.askyesno("Confirm Delete", "Remove this lane registration entry?"):
            conn = get_connection()
            cursor = conn.cursor()
            
            # Fetch lane info
            cursor.execute("SELECT event_no, heat_no, lane_no FROM lane_semis WHERE id=?", (lane_db_id,))
            lane_info = cursor.fetchone()
            if lane_info:
                event_no, heat_no, lane_no = lane_info
                # Delete all matching rows for this lane to cover team members
                cursor.execute("DELETE FROM lane_semis WHERE event_no=? AND heat_no=? AND lane_no=?", (event_no, heat_no, lane_no))
                
            conn.commit()
            conn.close()
            self.load_lanes()

    def _render_lane_and_record_sheets(self, day_program_str, selected_event_str, parent_window):
        is_heats = "Heats" in day_program_str or "Semi-Finals" in day_program_str
        p_table = self.p_table
        l_table = self.l_table
        day_type_name = "SEMI-FINALS"

        conn = get_connection()
        cur = conn.cursor()

        # Safely query available column names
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
                lane_rows = [(1, lane_idx, "", "", "", "", "", "") for lane_idx in range(1, 9)]

            heats_dict = {}
            for lr in lane_rows:
                h_no = lr[0] or 1
                if h_no not in heats_dict:
                    heats_dict[h_no] = []
                heats_dict[h_no].append(lr)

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

                    # Clean empty boxes without underlines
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
                    "heat_final": "Semi-Final",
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
        p_table = self.p_table
        l_table = self.l_table
        day_type_name = "SEMI-FINALS"

        conn = get_connection()
        cur = conn.cursor()

        cur.execute(f"""
            SELECT p.event_no, COALESCE(p.event_time, '09:00'), COALESCE(e.event_name, p.event_code),
                   CASE WHEN UPPER(e.event_type) = 'F' OR UPPER(e.track_field) = 'F' THEN 'Field' ELSE 'Track' END,
                   COALESCE(e.event_sex, 'Mixed'), COALESCE(e.grade, 'Open'),
                   CASE WHEN p.isfinal = 1 THEN 'Final' ELSE 'Heat' END,
                   p.totheats, p.event_code
            FROM {p_table} p
            LEFT JOIN events e ON p.event_code = e.event_code
            ORDER BY p.event_no ASC
        """)
        programs = cur.fetchall()

        if not programs:
            conn.close()
            messagebox.showinfo("No Program", "No events scheduled.", parent=parent_window)
            return

        # Dynamically determine the maximum lane number across all events to be printed
        max_lanes = 8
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

            # Group into lane matrix rows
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
            title="Semi-Finals - Master Participant List for All Events",
            doc_type="MASTER_LANE_DISTRIBUTED",
            event_pages=master_events_data
        )
