"""
Events Management Module
Path: src/views/event_view.py
Sports Day Game Management System
"""

import csv
import os
import sqlite3
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk

from src.database.connection import get_connection
from src.views.scheduling.print_preview import UniversalPrintDialog, open_print_preview_dialog
from src.views.scheduling_view import EventSchedulingWindow


def migrate_events_table():
    conn = get_connection()
    cursor = conn.cursor()
    try:
        # Check if events table exists and inspect its columns
        cursor.execute("PRAGMA table_info(events)")
        cols = [r[1].lower() for r in cursor.fetchall()]
        
        # If events table has old columns (like event_id) and lacks event_code, recreate it cleanly
        if "event_id" in cols or "event_code" not in cols:
            cursor.execute("DROP TABLE IF EXISTS events")
            cursor.execute("""
                CREATE TABLE events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    event_code TEXT UNIQUE,
                    event_name TEXT,
                    event_type TEXT,
                    grade TEXT,
                    event_sex TEXT,
                    track_field TEXT,
                    set_lane INTEGER DEFAULT 1,
                    class_score INTEGER DEFAULT 1,
                    house_score INTEGER DEFAULT 1,
                    self_score INTEGER DEFAULT 1,
                    record_athlete TEXT,
                    record_house TEXT,
                    record_year TEXT,
                    record_holder TEXT,
                    standard_score TEXT
                )
            """)
            conn.commit()
            print("Successfully migrated events table schema from old init_db structure!")
            return
            
        columns_to_add = {
            "track_field": "TEXT DEFAULT 'T'",
            "set_lane": "INTEGER DEFAULT 1",
            "class_score": "INTEGER DEFAULT 1",
            "house_score": "INTEGER DEFAULT 1",
            "self_score": "INTEGER DEFAULT 1"
        }
        for col, col_def in columns_to_add.items():
            if col not in cols:
                cursor.execute(f"ALTER TABLE events ADD COLUMN {col} {col_def}")
        conn.commit()
    except Exception as e:
        print("Events column migration notice:", e)
    finally:
        conn.close()


class EventFrame(tk.Frame):
    """Admin management of sports events, Print Menu, and Scheduling triggers."""

    def __init__(self, parent):
        super().__init__(parent, bg="#ffffff", padx=20, pady=20)
        migrate_events_table()

        # Header Controls
        header_frame = tk.Frame(self, bg="#ffffff")
        header_frame.pack(fill="x", pady=(0, 15))
        tk.Label(header_frame, text="🏅 Events Management Console", font=("Arial", 14, "bold"), bg="#ffffff", fg="#2c3e50").pack(side="left")

        # Action Buttons
        tk.Button(header_frame, text="🖨️ Print Menu", bg="#e67e22", fg="white", font=("Arial", 9, "bold"), command=self.open_print_menu_popup, cursor="hand2").pack(side="right", padx=5)
        tk.Button(header_frame, text="📅 Event Scheduling", bg="#9b59b6", fg="white", font=("Arial", 9, "bold"), command=self.open_event_scheduling_menu, cursor="hand2").pack(side="right", padx=5)

        tk.Button(header_frame, text="📄 Download Events Template", bg="#54a0ff", fg="white", font=("Arial", 9, "bold"), command=self.download_events_template, cursor="hand2").pack(side="right", padx=5)
        tk.Button(header_frame, text="📂 Bulk Import Events (CSV)", bg="#2ecc71", fg="white", font=("Arial", 9, "bold"), command=self.bulk_import_events, cursor="hand2").pack(side="right", padx=5)

        controls_frame = tk.LabelFrame(self, text=" Events Database Console ", bg="#ffffff", font=("Arial", 10, "bold"), fg="#2c3e50", padx=15, pady=15)
        controls_frame.pack(fill="x", pady=(0, 15))

        tk.Button(controls_frame, text="✏️ Edit Events", bg="#2980b9", fg="white", font=("Arial", 10, "bold"), command=self.open_events_editor_popup, padx=15, pady=8, cursor="hand2").pack(side="left", padx=5)
        tk.Button(controls_frame, text="🖨️ Open Print Menu", bg="#e67e22", fg="white", font=("Arial", 10, "bold"), command=self.open_print_menu_popup, padx=15, pady=8, cursor="hand2").pack(side="left", padx=5)

        # View-only grid showing Event parameters
        columns = ("id", "name", "code", "grade", "sex", "tf", "lane", "class_sc", "house_sc", "self_sc")
        self.tree = ttk.Treeview(self, columns=columns, show="headings", height=10, selectmode="browse")

        self.tree.heading("id", text="ID")
        self.tree.heading("name", text="Event Name")
        self.tree.heading("code", text="Code")
        self.tree.heading("grade", text="Grade")
        self.tree.heading("sex", text="Sex Limit")
        self.tree.heading("tf", text="T/F")
        self.tree.heading("lane", text="Set Lane")
        self.tree.heading("class_sc", text="Class Sc")
        self.tree.heading("house_sc", text="House Sc")
        self.tree.heading("self_sc", text="Self Sc")

        for col in columns:
            self.tree.column(col, anchor="center", width=95)
        self.tree.column("name", width=160)

        scroll_y = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview)
        scroll_x = ttk.Scrollbar(self, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=scroll_y.set, xscrollcommand=scroll_x.set)

        self.tree.pack(fill="both", expand=True)
        scroll_y.pack(side="right", fill="y")
        scroll_x.pack(side="bottom", fill="x")

        self.on_show()

    def on_show(self):
        self.load_events_grid()

    def load_events_grid(self):
        for item in self.tree.get_children():
            self.tree.delete(item)
        conn = get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute("SELECT id, event_name, event_code, grade, event_sex, track_field, set_lane, class_score, house_score, self_score FROM events ORDER BY id ASC")
            for row in cursor.fetchall():
                display_row = (
                    row[0],
                    row[1] or "--",
                    row[2] or "--",
                    row[3] or "--",
                    row[4] or "--",
                    "Track" if str(row[5]).upper() == "T" else "Field",
                    "Yes" if row[6] == 1 else "No",
                    "Enabled" if row[7] == 1 else "Disabled",
                    "Enabled" if row[8] == 1 else "Disabled",
                    "Enabled" if row[9] == 1 else "Disabled"
                )
                self.tree.insert("", "end", values=display_row)
        finally:
            conn.close()

    def open_event_scheduling_menu(self):
        """Displays selection interface for Heats Day and Finals Day scheduling."""
        pop = tk.Toplevel(self)
        pop.title("📅 Event Scheduling Control Menu")
        pop.geometry("380x250")
        pop.configure(bg="#ffffff")
        pop.resizable(False, False)
        pop.grab_set()

        tk.Label(pop, text="📅 Event Scheduling Control Menu", font=("Arial", 11, "bold"), bg="#2c3e50", fg="white", pady=10).pack(fill="x")
        f = tk.Frame(pop, bg="#ffffff", padx=20, pady=25)
        f.pack(fill="both", expand=True)

        tk.Label(f, text="Please select a scheduling operations category:", font=("Arial", 9), bg="#ffffff", fg="#7f8c8d").pack(pady=(0, 15))

        tk.Button(
            f, text="🔥 Heats Day Processing Menu", bg="#e67e22", fg="white",
            font=("Arial", 10, "bold"), height=2, command=lambda: [pop.destroy(), EventSchedulingWindow(self, day_type="Heats")], cursor="hand2"
        ).pack(fill="x", pady=5)

        tk.Button(
            f, text="🏁 Finals Day Processing Menu", bg="#27ae60", fg="white",
            font=("Arial", 10, "bold"), height=2, command=lambda: [pop.destroy(), EventSchedulingWindow(self, day_type="Finals")], cursor="hand2"
        ).pack(fill="x", pady=5)

    # =========================================================================
    # --- PRINT MENU MODULE ---
    # =========================================================================
    def open_print_menu_popup(self):
        """Opens the comprehensive Print Menu dialog."""
        pop = tk.Toplevel(self)
        pop.title("🖨️ Events Management Print Menu")
        pop.geometry("720x640")
        pop.configure(bg="#f8f9fa")
        pop.grab_set()

        # Header Title
        tk.Label(pop, text="🖨️ Events Management Print System", font=("Arial", 13, "bold"), bg="#2c3e50", fg="white", pady=10).pack(fill="x")

        nb = ttk.Notebook(pop)
        nb.pack(fill="both", expand=True, padx=15, pady=10)

        # ---------------------------------------------------------------------
        # TAB 1: Print Form (for fill in)
        # ---------------------------------------------------------------------
        tab_fillin = tk.Frame(nb, bg="#ffffff", padx=15, pady=15)
        nb.add(tab_fillin, text="📝  Print Form (For Fill In)") 

        # Section 1.1: Event Participant Entry Form
        f1_card = tk.LabelFrame(tab_fillin, text=" 📋 Event Participant Entry Form (8 Blank Slots for Event Codes) ", bg="#ffffff", font=("Arial", 9, "bold"), fg="#2c3e50", padx=12, pady=10)
        f1_card.pack(fill="x", pady=(0, 15))

        entry_mode_var = tk.StringVar(value="class")

        r_f1 = tk.Frame(f1_card, bg="#ffffff")
        r_f1.pack(fill="x", pady=4)
        tk.Radiobutton(r_f1, text="By Individual Class", variable=entry_mode_var, value="class", bg="#ffffff", font=("Arial", 9, "bold")).pack(side="left")
        tk.Radiobutton(r_f1, text="By Level", variable=entry_mode_var, value="level", bg="#ffffff", font=("Arial", 9, "bold")).pack(side="left", padx=15)
        tk.Radiobutton(r_f1, text="By House", variable=entry_mode_var, value="house", bg="#ffffff", font=("Arial", 9, "bold")).pack(side="left")

        pick_frame = tk.Frame(f1_card, bg="#ffffff")
        pick_frame.pack(fill="x", pady=6)
        tk.Label(pick_frame, text="Select Target Category:", font=("Arial", 9), bg="#ffffff").pack(side="left")
        combo_entry_target = ttk.Combobox(pick_frame, state="readonly", width=25)
        combo_entry_target.pack(side="left", padx=10)

        # Populate categories
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT DISTINCT class_name FROM participants WHERE class_name IS NOT NULL AND TRIM(class_name) != '' ORDER BY class_name ASC")
        all_classes = [r[0] for r in cursor.fetchall()]

        cursor.execute("SELECT DISTINCT level FROM participants WHERE level IS NOT NULL AND TRIM(level) != '' ORDER BY level ASC")
        all_levels = [r[0] for r in cursor.fetchall()]
        if not all_levels:
            all_levels = ["S1", "S2", "S3", "S4", "S5", "S6"]

        cursor.execute("SELECT house_code FROM houses ORDER BY house_code ASC")
        all_houses = [r[0] for r in cursor.fetchall()]
        if not all_houses:
            all_houses = ["RR", "BB", "GG", "YY"]
        conn.close()

        def update_entry_target_list(*args):
            mode = entry_mode_var.get()
            if mode == "class":
                combo_entry_target["values"] = all_classes
                if all_classes:
                    combo_entry_target.set(all_classes[0])
            elif mode == "level":
                combo_entry_target["values"] = all_levels
                if all_levels:
                    combo_entry_target.set(all_levels[0])
            else:
                combo_entry_target["values"] = all_houses
                if all_houses:
                    combo_entry_target.set(all_houses[0])

        entry_mode_var.trace_add("write", update_entry_target_list)
        update_entry_target_list()

        def print_participant_entry_form():
            mode = entry_mode_var.get()
            target = combo_entry_target.get().strip()
            if not target:
                messagebox.showwarning("Selection Missing", "Please select a target class, level, or house.", parent=pop)
                return

            conn_p = get_connection()
            cur_p = conn_p.cursor()
            if mode == "class":
                cur_p.execute("""
                    SELECT class_no, english_name, chinese_name, id_no, house_code, grade, gender, class_name
                    FROM participants
                    WHERE class_name = ?
                    ORDER BY CAST(class_no AS INTEGER) ASC, class_no ASC
                """, (target,))
                doc_title = f"Class {target} - Entry Form"
                extra_lbl = f"Class: {target}"
            elif mode == "level":
                cur_p.execute("""
                    SELECT class_no, english_name, chinese_name, id_no, house_code, grade, gender, class_name
                    FROM participants
                    WHERE level = ? OR class_name LIKE ?
                    ORDER BY class_name ASC, CAST(class_no AS INTEGER) ASC
                """, (target, f"{target}%"))
                doc_title = f"Level {target} - Entry Form"
                extra_lbl = f"Level: {target}"
            else:
                cur_p.execute("""
                    SELECT class_no, english_name, chinese_name, id_no, house_code, grade, gender, class_name
                    FROM participants
                    WHERE house_code = ?
                    ORDER BY class_name ASC, CAST(class_no AS INTEGER) ASC
                """, (target,))
                doc_title = f"House {target} - Entry Form"
                extra_lbl = f"House: {target}"

            rows = cur_p.fetchall()
            conn_p.close()

            if not rows:
                messagebox.showinfo("No Athletes Found", f"No athlete records found matching {extra_lbl}.", parent=pop)
                return

            headers = ["No.", "Name of Participant", "ID No.", "House", "Grade", "Sex",
                       "1", "2", "3", "4", "5", "6", "7", "8"]
            report_rows = []
            for r in rows:
                c_no = str(r[0] if r[0] is not None else "--")
                eng_name = r[1] or ""
                chi_name = r[2] or ""
                full_name = f"{eng_name} {chi_name}".strip() or "--"
                id_no = r[3] or "--"
                house = r[4] or "--"
                grade = r[5] or "--"
                sex = "M" if str(r[6]).upper().startswith("M") else ("F" if str(r[6]).upper().startswith("F") else str(r[6] or "--"))

                if mode == "house":
                    c_no = f"{r[7]} {c_no}"

                report_rows.append([
                    c_no, full_name, id_no, house, grade, sex,
                    "", "", "", "", "", "", "", ""
                ])

            info = f"{extra_lbl} | Write down below the event codes you wish to participate"
            UniversalPrintDialog(pop, title=doc_title, headers=headers, rows=report_rows, extra_info=info, doc_type="ENTRY_FORM")

        tk.Button(f1_card, text="🖨️ Generate & Print Entry Form", bg="#27ae60", fg="white", font=("Arial", 9, "bold"),
                  command=print_participant_entry_form, cursor="hand2", pady=5).pack(anchor="w", pady=(5, 0))

        # Section 1.2: Event Record Form (Judges Score Sheet)
        f2_card = tk.LabelFrame(tab_fillin, text=" ⏱️ Event Record Form (Judges Score Sheet per Event - Clean Blank Boxes) ", bg="#ffffff", font=("Arial", 9, "bold"), fg="#2c3e50", padx=12, pady=10)
        f2_card.pack(fill="x")

        f2_row1 = tk.Frame(f2_card, bg="#ffffff")
        f2_row1.pack(fill="x", pady=3)
        tk.Label(f2_row1, text="Day Programme:", font=("Arial", 9), bg="#ffffff").pack(side="left")
        combo_record_day = ttk.Combobox(f2_row1, values=["Heats Day (heats_program)", "Finals Day (finals_program)"], state="readonly", width=26)
        combo_record_day.set("Heats Day (heats_program)")
        combo_record_day.pack(side="left", padx=10)

        f2_row2 = tk.Frame(f2_card, bg="#ffffff")
        f2_row2.pack(fill="x", pady=6)
        tk.Label(f2_row2, text="Select Scheduled Event:", font=("Arial", 9), bg="#ffffff").pack(side="left")
        combo_record_event = ttk.Combobox(f2_row2, state="readonly", width=36)
        combo_record_event.pack(side="left", padx=10)

        def load_record_events(*args):
            p_table = "heats_program" if "Heats" in combo_record_day.get() else "finals_program"
            conn_re = get_connection()
            cur_re = conn_re.cursor()
            cur_re.execute(f"""
                SELECT p.event_no, p.event_code, COALESCE(e.event_name, p.event_code)
                FROM {p_table} p
                LEFT JOIN events e ON p.event_code = e.event_code
                ORDER BY p.event_no ASC
            """)
            ev_items = ["All Scheduled Events"]
            for r in cur_re.fetchall():
                ev_items.append(f"Event #{r[0]:03d} | {r[1]} - {r[2]}")
            conn_re.close()
            combo_record_event["values"] = ev_items
            if ev_items:
                combo_record_event.set(ev_items[0])

        combo_record_day.bind("<<ComboboxSelected>>", load_record_events)
        load_record_events()

        def print_event_record_form():
            self._render_lane_and_record_sheets(
                day_program_str=combo_record_day.get(),
                selected_event_str=combo_record_event.get(),
                parent_window=pop
            )

        tk.Button(f2_card, text="🖨️ Generate & Print Event Record Form", bg="#2980b9", fg="white", font=("Arial", 9, "bold"),
                  command=print_event_record_form, cursor="hand2", pady=5).pack(anchor="w", pady=(5, 0))

        # ---------------------------------------------------------------------
        # TAB 2: Print Event (After Lane Distribution)
        # ---------------------------------------------------------------------
        tab_lanedist = tk.Frame(nb, bg="#ffffff", padx=15, pady=15)
        nb.add(tab_lanedist, text="🏃‍♂️ Print Event (After Lane Distribution)")

        dist_card = tk.LabelFrame(tab_lanedist, text=" Print Allocated Meets by Category & Criteria ", bg="#ffffff", font=("Arial", 9, "bold"), fg="#2c3e50", padx=15, pady=12)
        dist_card.pack(fill="both", expand=True)

        # MOVED 'Select Individual Event' to the very top of Tab 2 per instruction 4
        event_select_row = tk.Frame(dist_card, bg="#ffffff")
        event_select_row.pack(fill="x", pady=6)
        tk.Label(event_select_row, text="Select Individual Event:", font=("Arial", 9, "bold"), bg="#ffffff").pack(side="left")
        combo_dist_event = ttk.Combobox(event_select_row, state="readonly", width=38)
        combo_dist_event.pack(side="left", padx=10)

        d_row1 = tk.Frame(dist_card, bg="#ffffff")
        d_row1.pack(fill="x", pady=8)
        tk.Label(d_row1, text="Select Day Program:", font=("Arial", 9, "bold"), bg="#ffffff").pack(side="left")
        combo_dist_day = ttk.Combobox(d_row1, values=["Heats Day (lane_heats)", "Finals Day (lane_finals)"], state="readonly", width=25)
        combo_dist_day.set("Heats Day (lane_heats)")
        combo_dist_day.pack(side="left", padx=10)

        dist_mode_var = tk.StringVar(value="all_events")

        opts_frm = tk.Frame(dist_card, bg="#ffffff")
        opts_frm.pack(fill="x", pady=10)

        # Removed 'by House', 'by Class', and 'by Level' per instructions
        tk.Radiobutton(opts_frm, text="1. By Individual Event (for all heats) [Single Heat Sheet Layout]", variable=dist_mode_var, value="by_event", bg="#ffffff", font=("Arial", 9, "bold")).grid(row=0, column=0, sticky="w", pady=6)
        tk.Radiobutton(opts_frm, text="2. All Events by Event No. Order [Master List Grid Layout]", variable=dist_mode_var, value="all_events", bg="#ffffff", font=("Arial", 9, "bold")).grid(row=1, column=0, sticky="w", pady=6)

        def update_dist_events(*args):
            p_table = "heats_program" if "Heats" in combo_dist_day.get() else "finals_program"
            conn_df = get_connection()
            cur_df = conn_df.cursor()
            cur_df.execute(f"SELECT DISTINCT p.event_code, COALESCE(e.event_name, p.event_code) FROM {p_table} p LEFT JOIN events e ON p.event_code = e.event_code ORDER BY p.event_code ASC")
            items = [f"{r[0]} | {r[1]}" for r in cur_df.fetchall()]
            combo_dist_event["values"] = items
            if items:
                combo_dist_event.set(items[0])
            conn_df.close()

        combo_dist_day.bind("<<ComboboxSelected>>", update_dist_events)
        update_dist_events()

        def print_event_lane_distribution():
            mode = dist_mode_var.get()
            if mode == "by_event":
                # Option 1: Layout matches LaneDistributed-per event.pdf
                self._render_lane_and_record_sheets(
                    day_program_str=combo_dist_day.get(),
                    selected_event_str=combo_dist_event.get(),
                    parent_window=pop
                )
            else:
                # Option 2: Layout matches LaneDistributed.pdf (Master List)
                self._render_master_lane_distribution(
                    day_program_str=combo_dist_day.get(),
                    parent_window=pop
                )

        tk.Button(dist_card, text="🖨️ Generate & Print Lane Distribution Sheet", bg="#8e44ad", fg="white", font=("Arial", 10, "bold"),
                  command=print_event_lane_distribution, cursor="hand2", pady=8).pack(fill="x", pady=(20, 0))

    # =========================================================================
    # --- RENDERER 1: LaneDistributed-per event.pdf (Single Heat Sheet) ---
    # =========================================================================
    def _render_lane_and_record_sheets(self, day_program_str, selected_event_str, parent_window):
        is_heats = "Heats" in day_program_str
        p_table = "heats_program" if is_heats else "finals_program"
        l_table = "lane_heats" if is_heats else "lane_finals"
        day_type_name = "HEATS" if is_heats else "FINALS"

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

    # =========================================================================
    # --- RENDERER 2: LaneDistributed.pdf (Master List Layout) ---
    # =========================================================================
    def _render_master_lane_distribution(self, day_program_str, parent_window):
        is_heats = "Heats" in day_program_str
        p_table = "heats_program" if is_heats else "finals_program"
        l_table = "lane_heats" if is_heats else "lane_finals"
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

            # Dynamically determine the maximum lane number across all events to be printed
            max_lanes = 8
            for p_row_temp in programs:
                ev_no_temp = p_row_temp[0]
                cur.execute(f"SELECT MAX(lane_no) FROM {l_table} WHERE event_no = ?", (ev_no_temp,))
                lane_res = cur.fetchone()
                if lane_res and lane_res[0] and lane_res[0] > max_lanes:
                    max_lanes = lane_res[0]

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

    # =========================================================================
    # --- EVENTS REGISTRY EDITOR POPUP ---
    # =========================================================================
    def open_events_editor_popup(self):
        pop = tk.Toplevel(self)
        pop.title("✏️ Event Records Registry Editor")
        pop.geometry("1100x700")
        pop.configure(bg="#ffffff")
        pop.grab_set()

        tk.Label(pop, text="✏️ Event Records Management Console", font=("Arial", 12, "bold"), bg="#2c3e50", fg="white", pady=10).pack(fill="x")

        actions_frm = tk.LabelFrame(pop, text=" Search & Action Filters ", bg="#ffffff", padx=10, pady=5)
        actions_frm.pack(fill="x", padx=15, pady=5)

        tk.Label(actions_frm, text="Filter Event Name:", bg="#ffffff", font=("Arial", 9, "bold")).pack(side="left", padx=5)
        p_search = tk.Entry(actions_frm, font=("Arial", 10), width=20)
        p_search.pack(side="left", padx=5)

        def run_popup_search():
            for item in p_tree.get_children():
                p_tree.delete(item)
            q = p_search.get().strip()
            conn = get_connection()
            cursor = conn.cursor()
            if q:
                val = f"%{q}%"
                cursor.execute("""
                    SELECT id, event_name, event_code, grade, event_sex, track_field, set_lane, class_score, house_score, self_score
                    FROM events WHERE event_name LIKE ? OR event_code LIKE ? ORDER BY id ASC
                """, (val, val))
            else:
                cursor.execute("SELECT id, event_name, event_code, grade, event_sex, track_field, set_lane, class_score, house_score, self_score FROM events ORDER BY id ASC")

            for row in cursor.fetchall():
                display_row = (
                    row[0],
                    row[1] or "--",
                    row[2] or "--",
                    row[3] or "--",
                    row[4] or "--",
                    "Track" if str(row[5]).upper() == "T" else "Field",
                    "Yes" if row[6] == 1 else "No",
                    "Enabled" if row[7] == 1 else "Disabled",
                    "Enabled" if row[8] == 1 else "Disabled",
                    "Enabled" if row[9] == 1 else "Disabled"
                )
                p_tree.insert("", "end", values=display_row)
            conn.close()

        tk.Button(actions_frm, text="🔍 Filter", bg="#2980b9", fg="white", font=("Arial", 9, "bold"), command=run_popup_search).pack(side="left", padx=5)
        tk.Button(actions_frm, text="➕ Create New Event Row", bg="#2ecc71", fg="white", font=("Arial", 9, "bold"), command=lambda: create_default_event(pop, run_popup_search)).pack(side="right", padx=5)
        tk.Button(actions_frm, text="❌ Delete Selected Rows", bg="#e74c3c", fg="white", font=("Arial", 9, "bold"), command=lambda: delete_selected_events(p_tree, run_popup_search)).pack(side="right", padx=5)

        grid_frm = tk.Frame(pop, bg="#ffffff")
        grid_frm.pack(fill="both", expand=True, padx=15, pady=5)
        grid_frm.grid_rowconfigure(0, weight=1)
        grid_frm.grid_columnconfigure(0, weight=1)

        p_cols = ("id", "name", "code", "grade", "sex", "tf", "lane", "class_sc", "house_sc", "self_sc")
        p_tree = ttk.Treeview(grid_frm, columns=p_cols, show="headings", selectmode="extended")
        p_tree.heading("id", text="ID")
        p_tree.heading("name", text="Event Name")
        p_tree.heading("code", text="Code")
        p_tree.heading("grade", text="Grade")
        p_tree.heading("sex", text="Sex Limit")
        p_tree.heading("tf", text="T/F")
        p_tree.heading("lane", text="Set Lane")
        p_tree.heading("class_sc", text="Class Sc")
        p_tree.heading("house_sc", text="House Sc")
        p_tree.heading("self_sc", text="Self Sc")

        for col in p_cols:
            p_tree.column(col, width=95, anchor="center")
        p_tree.column("name", width=150, anchor="w")

        p_scroll_y = ttk.Scrollbar(grid_frm, orient="vertical", command=p_tree.yview)
        p_scroll_x = ttk.Scrollbar(grid_frm, orient="horizontal", command=p_tree.xview)
        p_tree.configure(yscrollcommand=p_scroll_y.set, xscrollcommand=p_scroll_x.set)
        p_tree.grid(row=0, column=0, sticky="nsew")
        p_scroll_y.grid(row=0, column=1, sticky="ns")
        p_scroll_x.grid(row=1, column=0, sticky="ew")

        editor_card = tk.LabelFrame(pop, text=" Event Editor Panel ", bg="#ffffff", padx=10, pady=10)
        editor_card.pack(fill="x", padx=15, pady=10)

        inputs_frm = tk.Frame(editor_card, bg="#ffffff")
        inputs_frm.pack(fill="x")

        edit_fields = {}

        def get_grades():
            conn_gr = get_connection()
            cursor_gr = conn_gr.cursor()
            cursor_gr.execute("SELECT grade_name FROM grades ORDER BY grade_name ASC")
            res = [r[0] for r in cursor_gr.fetchall()]
            conn_gr.close()
            return res

        fields_cfg = [
            ("Event Name *", "event_name", "entry"),
            ("Event Code *", "event_code", "entry"),
            ("Grade Division", "grade", "combo_grade"),
            ("Sex Limit", "event_sex", "combo_sex"),
            ("Category T/F", "track_field", "combo_tf")
        ]

        for i, (lbl_txt, col_key, w_type) in enumerate(fields_cfg):
            row_idx = i // 3
            col_idx = (i % 3) * 2
            lbl = tk.Label(inputs_frm, text=lbl_txt, bg="#ffffff", font=("Arial", 8, "bold"))
            lbl.grid(row=row_idx * 2, column=col_idx, sticky="w", padx=4, pady=(2, 0))
            if w_type == "entry":
                widget = tk.Entry(inputs_frm, font=("Arial", 9), width=24)
            elif w_type == "combo_grade":
                widget = ttk.Combobox(inputs_frm, values=[""] + get_grades(), state="readonly", width=22)
            elif w_type == "combo_sex":
                widget = ttk.Combobox(inputs_frm, values=("Male", "Female", "Mixed"), state="readonly", width=22)
            elif w_type == "combo_tf":
                widget = ttk.Combobox(inputs_frm, values=("T", "F"), state="readonly", width=22)
            widget.grid(row=row_idx * 2 + 1, column=col_idx, sticky="ew", padx=4, pady=(0, 5))
            edit_fields[col_key] = widget

        c_frm = tk.Frame(inputs_frm, bg="#ffffff")
        c_frm.grid(row=4, column=0, columnspan=6, sticky="w", pady=5)

        lane_var = tk.BooleanVar()
        cl_var = tk.BooleanVar()
        hs_var = tk.BooleanVar()
        sf_var = tk.BooleanVar()

        tk.Checkbutton(c_frm, text="Set Lane", variable=lane_var, bg="#ffffff", font=("Arial", 8, "bold")).grid(row=0, column=0, padx=8)
        tk.Checkbutton(c_frm, text="Class Score", variable=cl_var, bg="#ffffff", font=("Arial", 8, "bold")).grid(row=0, column=1, padx=8)
        tk.Checkbutton(c_frm, text="House Score", variable=hs_var, bg="#ffffff", font=("Arial", 8, "bold")).grid(row=0, column=2, padx=8)
        tk.Checkbutton(c_frm, text="Individual Score", variable=sf_var, bg="#ffffff", font=("Arial", 8, "bold")).grid(row=0, column=3, padx=8)

        edit_fields["_bools"] = (lane_var, cl_var, hs_var, sf_var)

        action_btn = tk.Button(editor_card, text="💾 Save Selected Changes", bg="#27ae60", fg="white", font=("Arial", 10, "bold"), cursor="hand2")
        action_btn.pack(fill="x", pady=(10, 0))

        def on_selection_changed(event):
            selected = p_tree.selection()
            if not selected:
                editor_card.configure(text=" Event Editor Panel (Select an event to edit) ")
                for widget in edit_fields.values():
                    if isinstance(widget, tuple):
                        for b in widget:
                            b.set(False)
                    elif isinstance(widget, ttk.Combobox):
                        widget.set("")
                        widget.configure(state="readonly")
                    else:
                        widget.delete(0, tk.END)
                        widget.configure(state="normal")
                action_btn.configure(text="💾 Save Selected Changes", command=None, bg="#7f8c8d")
                return

            if len(selected) == 1:
                editor_card.configure(text=" Event Editor Panel (Single Edit Mode) ")
                vals = p_tree.item(selected[0])["values"]
                for widget in edit_fields.values():
                    if isinstance(widget, tuple):
                        continue
                    if isinstance(widget, ttk.Combobox):
                        widget.configure(state="readonly")
                    else:
                        widget.configure(state="normal")
                        widget.delete(0, tk.END)

                event_id = vals[0]
                conn_edit = get_connection()
                cursor_edit = conn_edit.cursor()
                cursor_edit.execute("SELECT event_name, event_code, grade, event_sex, track_field, set_lane, class_score, house_score, self_score FROM events WHERE id=?", (event_id,))
                db_vals = cursor_edit.fetchone()
                conn_edit.close()

                if db_vals:
                    edit_fields["event_name"].insert(0, db_vals[0] or "")
                    edit_fields["event_code"].insert(0, db_vals[1] or "")
                    edit_fields["grade"].set(db_vals[2] or "")
                    edit_fields["event_sex"].set(db_vals[3] or "Mixed")
                    edit_fields["track_field"].set(db_vals[4] or "T")
                    lane_var.set(db_vals[5] == 1)
                    cl_var.set(db_vals[6] == 1)
                    hs_var.set(db_vals[7] == 1)
                    sf_var.set(db_vals[8] == 1)

                action_btn.configure(
                    text="💾 Save Selected Event Changes",
                    command=lambda: commit_single_event_changes(event_id, edit_fields, run_popup_search, pop),
                    bg="#27ae60"
                )
            else:
                editor_card.configure(text=f" Event Editor Panel (Batch Edit Mode - {len(selected)} highlighted events) ")
                for k, widget in edit_fields.items():
                    if k in ("_bools", "grade", "event_sex", "track_field"):
                        if isinstance(widget, ttk.Combobox):
                            widget.configure(state="readonly")
                            widget.set("")
                    else:
                        if not isinstance(widget, tuple):
                            widget.delete(0, tk.END)
                            widget.configure(state="disabled")

                for b in (lane_var, cl_var, hs_var, sf_var):
                    b.set(False)
                event_ids = [p_tree.item(item)["values"][0] for item in selected]
                action_btn.configure(
                    text=f"⚡ Apply Batch Update to {len(selected)} Selected Events",
                    command=lambda: commit_batch_events_changes(event_ids, edit_fields, run_popup_search, pop),
                    bg="#9b59b6"
                )

        p_tree.bind("<<TreeviewSelect>>", on_selection_changed)
        run_popup_search()

        def sync_and_close():
            self.load_events_grid()
            pop.destroy()

        pop.protocol("WM_DELETE_WINDOW", sync_and_close)

    def download_events_template(self):
        default_filename = "sports_events_template.csv"
        filepath = filedialog.asksaveasfilename(title="Save Events CSV Template", initialfile=default_filename, defaultextension=".csv", filetypes=[("CSV Files", "*.csv"), ("All Files", "*.*")])
        if not filepath:
            return
        try:
            headers = ["Event Name", "Event Code", "Grade Division", "Event Sex Limit", "Track/Field(T or F)", "Set Lane(1 or 0)", "Class Score(1 or 0)", "House Score(1 or 0)", "Self Score(1 or 0)"]
            samples = [
                ["100m Sprint", "TR-100", "A-Grade", "Male", "T", "1", "1", "1", "1"],
                ["High Jump", "FL-HJ", "B-Grade", "Female", "F", "0", "1", "1", "1"]
            ]
            with open(filepath, mode="w", newline="", encoding="utf-8-sig") as file:
                writer = csv.writer(file)
                writer.writerow(headers)
                writer.writerows(samples)
            messagebox.showinfo("Success", f"CSV Events Template downloaded:\n{filepath}")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to download.\nError: {e}")

    def bulk_import_events(self):
        filepath = filedialog.askopenfilename(title="Open Events CSV File", filetypes=[("CSV Files", "*.csv"), ("All Files", "*.*")])
        if not filepath:
            return
        try:
            conn = get_connection()
            cursor = conn.cursor()
            success, errors = 0, []
            cursor.execute("SELECT grade_name FROM grades")
            valid_grades = {row[0] for row in cursor.fetchall()}
            with open(filepath, mode="r", encoding="utf-8-sig") as file:
                reader = csv.reader(file)
                headers = next(reader, None)
                for idx, row in enumerate(reader, start=2):
                    if not row or len(row) < 4:
                        errors.append(f"Row {idx}: Incomplete data columns.")
                        continue
                    while len(row) < 9:
                        row.append("")
                    name = row[0].strip()
                    code = row[1].strip()
                    grade = row[2].strip()
                    sex = row[3].strip()
                    tf = row[4].strip().upper() or "T"
                    lane = 1 if row[5].strip().lower() in ("1", "yes", "true") else 0
                    cl = 0 if row[6].strip().lower() in ("0", "no", "false") else 1
                    hs = 0 if row[7].strip().lower() in ("0", "no", "false") else 1
                    sf = 0 if row[8].strip().lower() in ("0", "no", "false") else 1

                    if not name or not code or not grade or not sex:
                        errors.append(f"Row {idx}: Missing name/code/grade/sex values.")
                        continue
                    if grade not in valid_grades:
                        cursor.execute("INSERT OR IGNORE INTO grades (grade_name) VALUES (?)", (grade,))
                        valid_grades.add(grade)
                    try:
                        cursor.execute("""
                            INSERT INTO events (event_name, event_code, grade, event_sex, track_field, set_lane, class_score, house_score, self_score)
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """, (name, code, grade, sex, tf, lane, cl, hs, sf))
                        success += 1
                    except sqlite3.IntegrityError:
                        errors.append(f"Row {idx}: Event Code '{code}' already exists.")

            conn.commit()
            conn.close()
            self.load_events_grid()
            report = f"Events Bulk Import Complete!\n\nSuccessfully Imported: {success} events."
            if errors:
                report += f"\nSkipped Rows: {len(errors)}\n\nFirst Errors:\n" + "\n".join(errors[:3])
                messagebox.showwarning("Finished with Alerts", report)
            else:
                messagebox.showinfo("Success", report)
        except Exception as e:
            messagebox.showerror("Error", f"Failed to parse CSV.\nError: {e}")


# --- Helper Functions for Event Registry ---
def create_default_event(parent_window, refresh_callback):
    conn = get_connection()
    cursor = conn.cursor()
    import random
    rand_code = f"EV-{random.randint(1000, 9999)}"
    try:
        cursor.execute("INSERT INTO events (event_name, event_code, grade, event_sex, track_field, set_lane, class_score, house_score, self_score) VALUES (?, ?, ?, ?, ?, 1, 1, 1, 1)",
                       ("New Event", rand_code, "Open", "Mixed", "T"))
        conn.commit()
        refresh_callback()
    except sqlite3.IntegrityError:
        rand_code_alt = f"EV-{random.randint(10000, 99999)}"
        cursor.execute("INSERT INTO events (event_name, event_code, grade, event_sex, track_field, set_lane, class_score, house_score, self_score) VALUES (?, ?, ?, ?, ?, 1, 1, 1, 1)",
                       ("New Event", rand_code_alt, "Open", "Mixed", "T"))
        conn.commit()
        refresh_callback()
    finally:
        conn.close()


def delete_selected_events(tree, refresh_callback):
    selected = tree.selection()
    if not selected:
        messagebox.showwarning("Selection Missing", "Please select at least one row from the list first.")
        return
    if messagebox.askyesno("Confirm Deletion", f"Permanently delete the {len(selected)} selected event profiles?"):
        conn = get_connection()
        cursor = conn.cursor()
        for item in selected:
            e_id = tree.item(item)["values"][0]
            cursor.execute("DELETE FROM events WHERE id = ?", (e_id,))
        conn.commit()
        conn.close()
        refresh_callback()
        messagebox.showinfo("Success", f"Deleted {len(selected)} event profiles successfully.")


def commit_single_event_changes(event_id, edit_fields, refresh_callback, parent_window):
    name = edit_fields["event_name"].get().strip()
    code = edit_fields["event_code"].get().strip()
    grade = edit_fields["grade"].get()
    sex = edit_fields["event_sex"].get()
    tf = edit_fields["track_field"].get()
    lane_var, cl_var, hs_var, sf_var = edit_fields["_bools"]
    lane = 1 if lane_var.get() else 0
    cl = 1 if cl_var.get() else 0
    hs = 1 if hs_var.get() else 0
    sf = 1 if sf_var.get() else 0

    if not name or not code:
        messagebox.showerror("Error", "Event Name and Code are compulsory fields.", parent=parent_window)
        return

    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("""
            UPDATE events
            SET event_name=?, event_code=?, grade=?, event_sex=?, track_field=?, set_lane=?, class_score=?, house_score=?, self_score=?
            WHERE id = ?
        """, (name, code, grade, sex, tf, lane, cl, hs, sf, event_id))
        conn.commit()
        refresh_callback()
        messagebox.showinfo("Success", "Event updated successfully!", parent=parent_window)
    except sqlite3.IntegrityError:
        messagebox.showerror("Error", "Event Code already exists in database.", parent=parent_window)
    finally:
        conn.close()


def commit_batch_events_changes(event_ids, edit_fields, refresh_callback, parent_window):
    grade = edit_fields["grade"].get() or None
    sex = edit_fields["event_sex"].get() or None
    tf = edit_fields["track_field"].get() or None
    lane_var, cl_var, hs_var, sf_var = edit_fields["_bools"]

    conn = get_connection()
    cursor = conn.cursor()
    try:
        if grade:
            cursor.execute(f"UPDATE events SET grade=? WHERE id IN ({','.join(['?']*len(event_ids))})", [grade] + event_ids)
        if sex:
            cursor.execute(f"UPDATE events SET event_sex=? WHERE id IN ({','.join(['?']*len(event_ids))})", [sex] + event_ids)
        if tf:
            cursor.execute(f"UPDATE events SET track_field=? WHERE id IN ({','.join(['?']*len(event_ids))})", [tf] + event_ids)
        if lane_var.get():
            cursor.execute(f"UPDATE events SET set_lane=1 WHERE id IN ({','.join(['?']*len(event_ids))})", event_ids)
        if cl_var.get():
            cursor.execute(f"UPDATE events SET class_score=1 WHERE id IN ({','.join(['?']*len(event_ids))})", event_ids)
        if hs_var.get():
            cursor.execute(f"UPDATE events SET house_score=1 WHERE id IN ({','.join(['?']*len(event_ids))})", event_ids)
        if sf_var.get():
            cursor.execute(f"UPDATE events SET self_score=1 WHERE id IN ({','.join(['?']*len(event_ids))})", event_ids)

        conn.commit()
        refresh_callback()
        messagebox.showinfo("Success", f"Successfully updated {len(event_ids)} event profiles!", parent=parent_window)
    except Exception as e:
        messagebox.showerror("Error", f"Batch update failed.\nError: {e}", parent=parent_window)
    finally:
        conn.close()
