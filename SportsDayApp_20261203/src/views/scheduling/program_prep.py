"""
Prepare Heats / Finals Program Schedule Module
Path: src/views/scheduling/program_prep.py
This version restores the full class definition to fix the TypeError.
"""

import datetime
import tkinter as tk
from tkinter import messagebox, ttk
from src.database.connection import get_connection
from src.views.scheduling.print_preview import open_print_preview_dialog

class ProgramScheduleDialog(tk.Toplevel):
    def __init__(self, parent, day_type="Heats", p_table="heats_program"):
        super().__init__(parent)
        self.day_type = day_type
        self.p_table = p_table

        self.title(f"Prepare {self.day_type} Day Program Schedule")
        self.geometry("1260x720")
        self.configure(bg="#f8f9fa")
        self.grab_set()

        self.p_cols = {}
        self._ensure_database_columns()

        self.events_list = []
        self.load_event_codes()

        # Fetch system settings dynamically from School Information Setup
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT setting_key, setting_value FROM system_settings")
        settings = dict(cursor.fetchall())
        conn.close()

        school_name = settings.get("school_name", "CHRISTIAN ALLIANCE CHENG WING GEE COLLEGE")
        comp_title = settings.get("comp_title", "52th Sports Day")
        school_year = settings.get("school_year", "2026-2027")
        heats_day = settings.get("heats_day", "2026-10-29")
        finals_day = settings.get("finals_day", "2026-10-30")
        
        display_date = heats_day if self.day_type == "Heats" else finals_day

        # --- Top Header Section (Dynamically Loaded) ---
        header_frm = tk.Frame(self, bg="#ffffff", bd=1, relief="groove", pady=10)
        header_frm.pack(fill="x", padx=15, pady=8)

        tk.Label(
            header_frm, text=school_name,
            font=("Arial", 14, "bold"), bg="#ffffff", fg="#2c3e50"
        ).pack()
        tk.Label(
            header_frm, text=f"{comp_title} ({school_year})",
            font=("Arial", 16, "bold"), bg="#ffffff", fg="#1a252f"
        ).pack(pady=2)
        tk.Label(
            header_frm, text=f"{self.day_type} Day Programme Schedule",
            font=("Arial", 12, "bold"), bg="#ffffff", fg="#34495e"
        ).pack()

        date_badge = tk.Label(
            header_frm, text=display_date,
            font=("Arial", 10, "bold"), bg="#2c3e50", fg="#ffffff",
            padx=14, pady=2, bd=0
        )
        date_badge.pack(pady=3)

        # --- Main Spreadsheet Container ---
        grid_frame = tk.Frame(self, bg="#ffffff", bd=1, relief="groove")
        grid_frame.pack(fill="both", expand=True, padx=15, pady=5)

        columns = ("event_no", "time", "code", "name", "is_final", "part_sc", "std_sc", "break_sc", "bonus", "heats")
        self.p_tree = ttk.Treeview(grid_frame, columns=columns, show="headings", selectmode="browse")

        style = ttk.Style()
        style.theme_use("clam")
        style.configure("Treeview", font=("Arial", 9), rowheight=30, background="#ffffff", fieldbackground="#ffffff")
        style.configure("Treeview.Heading", font=("Arial", 9, "bold"), background="#2c3e50", foreground="#ffffff", relief="flat")
        style.map("Treeview", background=[("selected", "#3498db")], foreground=[("selected", "#ffffff")])

        # Headings Setup
        self.p_tree.heading("event_no", text="Event No.")
        self.p_tree.heading("time", text="Time")
        self.p_tree.heading("code", text="Event Code")
        self.p_tree.heading("name", text="Event Name")
        self.p_tree.heading("is_final", text="Straight Finals")
        self.p_tree.heading("part_sc", text="Participation Score")
        self.p_tree.heading("std_sc", text="Award Standard Time Score")
        self.p_tree.heading("break_sc", text="Award Record Time Score")
        self.p_tree.heading("bonus", text="Extra Bonus")
        self.p_tree.heading("heats", text="Total Heats")

        # Column Layout & Widths
        self.p_tree.column("event_no", width=75, anchor="center")
        self.p_tree.column("time", width=85, anchor="center")
        self.p_tree.column("code", width=110, anchor="center")
        self.p_tree.column("name", width=220, anchor="w")
        self.p_tree.column("is_final", width=95, anchor="center")
        self.p_tree.column("part_sc", width=125, anchor="center")
        self.p_tree.column("std_sc", width=155, anchor="center")
        self.p_tree.column("break_sc", width=145, anchor="center")
        self.p_tree.column("bonus", width=85, anchor="center")
        self.p_tree.column("heats", width=85, anchor="center")

        # Scrollbars
        scroll_y = ttk.Scrollbar(grid_frame, orient="vertical", command=self.p_tree.yview)
        scroll_x = ttk.Scrollbar(grid_frame, orient="horizontal", command=self.p_tree.xview)
        self.p_tree.configure(yscrollcommand=scroll_y.set, xscrollcommand=scroll_x.set)

        self.p_tree.pack(fill="both", expand=True, side="left")
        scroll_y.pack(side="right", fill="y")
        scroll_x.pack(side="bottom", fill="x")

        # Click & Edit events
        self.p_tree.bind("<Button-1>", self.on_single_click)
        self.p_tree.bind("<Double-1>", self.on_cell_double_click)

        # --- Bottom Action Controls ---
        actions_frm = tk.Frame(self, bg="#f8f9fa", padx=15, pady=12)
        actions_frm.pack(fill="x")

        tk.Button(
            actions_frm, text="➕ Add New Item", bg="#27ae60", fg="white",
            font=("Arial", 9, "bold"), cursor="hand2", padx=12, pady=6, bd=0, command=self.add_new_item
        ).pack(side="left", padx=5)

        tk.Button(
            actions_frm, text="❌ Delete Chosen Item", bg="#e74c3c", fg="white",
            font=("Arial", 9, "bold"), cursor="hand2", padx=12, pady=6, bd=0, command=self.delete_item
        ).pack(side="left", padx=5)

        tk.Button(
            actions_frm, text="⚡ Re-Order Event List", bg="#f39c12", fg="white",
            font=("Arial", 9, "bold"), cursor="hand2", padx=12, pady=6, bd=0, command=self.reorder_event_list
        ).pack(side="left", padx=5)

        tk.Button(
            actions_frm, text="🔄 Recount All Heats", bg="#16a085", fg="white",
            font=("Arial", 9, "bold"), cursor="hand2", padx=12, pady=6, bd=0, command=self.recalculate_all_heats_by_code
        ).pack(side="left", padx=5)

        tk.Button(
            actions_frm, text="🖨️ Print Programme", bg="#2980b9", fg="white",
            font=("Arial", 9, "bold"), cursor="hand2", padx=14, pady=6, bd=0,
            command=lambda: open_print_preview_dialog(
                document_name=f"{self.day_type} Day Programme Schedule",
                p_table=self.p_table,
                day_type=self.day_type,
                treeview=self.p_tree
            )
        ).pack(side="right", padx=5)

        self.recalculate_all_heats_by_code()

    def _ensure_database_columns(self):
        try:
            conn = get_connection()
            cursor = conn.cursor()
            cursor.execute(f"PRAGMA table_info({self.p_table})")
            self.p_cols = {col[1].lower(): col[1] for col in cursor.fetchall()}
            
            columns_to_ensure = {
                "isfinal": "INTEGER DEFAULT 0",
                "partbonus": "INTEGER DEFAULT 1",
                "stdbonus": "INTEGER DEFAULT 1",
                "recbonus": "INTEGER DEFAULT 1",
                "totheats": "INTEGER DEFAULT 1"
            }
            for col, col_def in columns_to_ensure.items():
                if col not in self.p_cols:
                    cursor.execute(f"ALTER TABLE {self.p_table} ADD COLUMN {col} {col_def}")
            
            # Ensure no totheats < 1 in DB
            cursor.execute(f"UPDATE {self.p_table} SET totheats=1 WHERE totheats IS NULL OR totheats < 1")
            conn.commit()
            conn.close()
        except Exception as e:
            print("Column sync check failed:", e)

    def load_event_codes(self):
        try:
            conn = get_connection()
            cursor = conn.cursor()
            cursor.execute("SELECT event_code, event_name FROM events ORDER BY event_code ASC")
            self.events_list = [f"{r[0]} | {r[1]}" for r in cursor.fetchall()]
            conn.close()
        except Exception:
            self.events_list = []

    def recalculate_all_heats_by_code(self):
        """Calculates total heats per event_code: minimum 1, auto-increases with multiple items."""
        conn = get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute(f"""
                SELECT event_code, COUNT(*) 
                FROM {self.p_table} 
                WHERE event_code IS NOT NULL AND TRIM(event_code) != '' 
                GROUP BY event_code
            """)
            counts = dict(cursor.fetchall())
            for code, count in counts.items():
                heats_val = max(1, count)
                cursor.execute(f"UPDATE {self.p_table} SET totheats=? WHERE event_code=?", (heats_val, code))

            # Blank or null event codes always default to 1
            cursor.execute(f"UPDATE {self.p_table} SET totheats=1 WHERE event_code IS NULL OR TRIM(event_code) = ''")
            conn.commit()
        finally:
            conn.close()

        self.refresh_program()

    def refresh_program(self):
        for item in self.p_tree.get_children():
            self.p_tree.delete(item)

        conn = get_connection()
        try:
            cursor = conn.cursor()
            name_clause = "COALESCE(NULLIF(p.event_name, ''), NULLIF(e.event_name, ''), p.event_code)" if "event_name" in self.p_cols else "COALESCE(NULLIF(e.event_name, ''), p.event_code)"
            std_clause = "COALESCE(p.cal_standard_score, 1)" if "cal_standard_score" in self.p_cols else "1"

            cursor.execute(f"""
                SELECT p.event_no,
                       COALESCE(p.event_time, '09:00'),
                       COALESCE(p.event_code, ''),
                       {name_clause},
                       COALESCE(p.isfinal, 0),
                       COALESCE(p.partbonus, 1),
                       COALESCE(p.stdbonus, 1),
                       COALESCE(p.recbonus, 1),
                       COALESCE(p.extra_bonus, 1.0),
                       COALESCE(p.totheats, 1)
                FROM {self.p_table} p
                LEFT JOIN events e ON p.event_code = e.event_code
                ORDER BY p.event_no ASC
            """)
            rows = cursor.fetchall()
        finally:
            conn.close()

        for r in rows:
            display_no = f"{int(r[0]):03d}" if str(r[0]).isdigit() else str(r[0])
            is_final_box = "☑" if str(r[4]) in ("1", "Yes") else "☐"
            part_sc_box = "☑" if str(r[5]) in ("1", "Yes") else "☐"
            std_sc_box = "☑" if str(r[6]) in ("1", "Yes") else "☐"
            break_sc_box = "☑" if str(r[7]) in ("1", "Yes") else "☐"

            try:
                bonus_str = f"{float(r[8]):.1f}"
            except (ValueError, TypeError):
                bonus_str = "1.0"

            # Total Heats is default to 1 (lowest value)
            try:
                heats_val = max(1, int(r[9]))
            except (ValueError, TypeError):
                heats_val = 1

            display_values = (
                display_no,
                str(r[1]),
                str(r[2]),
                str(r[3]),
                is_final_box,
                part_sc_box,
                std_sc_box,
                break_sc_box,
                bonus_str,
                str(heats_val)
            )
            self.p_tree.insert("", "end", values=display_values, tags=(r[0],))

    def on_single_click(self, event):
        region = self.p_tree.identify("region", event.x, event.y)
        if region != "cell":
            return

        column_id = self.p_tree.identify_column(event.x)
        col_index = int(column_id.replace("#", "")) - 1
        col_name = self.p_tree["columns"][col_index]

        selected_iid = self.p_tree.identify_row(event.y)
        if not selected_iid:
            return

        db_event_no = self.p_tree.item(selected_iid, "tags")[0]
        current_values = list(self.p_tree.item(selected_iid, "values"))
        current_val = current_values[col_index]

        if col_name in ("is_final", "part_sc", "std_sc", "break_sc"):
            new_val = "☐" if current_val == "☑" else "☑"
            current_values[col_index] = new_val
            self.p_tree.item(selected_iid, values=current_values)

            field_map = {
                "is_final": "isfinal",
                "part_sc": "partbonus",
                "std_sc": "stdbonus",
                "break_sc": "recbonus"
            }
            db_field = field_map[col_name]
            db_value = 1 if new_val == "☑" else 0
            self._save_cell_to_db(db_event_no, db_field, db_value)

    def on_cell_double_click(self, event):
        region = self.p_tree.identify("region", event.x, event.y)
        if region != "cell":
            return

        column_id = self.p_tree.identify_column(event.x)
        col_index = int(column_id.replace("#", "")) - 1
        col_name = self.p_tree["columns"][col_index]

        selected_iid = self.p_tree.focus()
        if not selected_iid:
            return

        db_event_no = self.p_tree.item(selected_iid, "tags")[0]
        current_values = list(self.p_tree.item(selected_iid, "values"))
        current_val = current_values[col_index]
        bbox = self.p_tree.bbox(selected_iid, column_id)
        if not bbox:
            return
        x, y, w, h = bbox

        if col_name in ("event_no", "name", "is_final", "part_sc", "std_sc", "break_sc"):
            return

        # Event Code Dropdown
        if col_name == "code":
            combo = ttk.Combobox(self.p_tree, values=self.events_list, state="readonly")
            combo.place(x=x, y=y, width=max(w, 240), height=h)

            for item in self.events_list:
                if item.startswith(f"{current_val} |"):
                    combo.set(item)
                    break
            combo.focus_set()

            def save_combo(ev=None):
                selected = combo.get()
                if selected:
                    code_val = selected.split(" | ")[0]
                    name_val = selected.split(" | ")[1] if " | " in selected else ""
                    current_values[2] = code_val
                    current_values[3] = name_val
                    self.p_tree.item(selected_iid, values=current_values)
                    self._save_cell_to_db(db_event_no, "event_code", code_val)
                    if "event_name" in self.p_cols:
                        self._save_cell_to_db(db_event_no, "event_name", name_val)
                    # Recalculate total heats for affected codes
                    self.recalculate_all_heats_by_code()
                combo.destroy()

            combo.bind("<<ComboboxSelected>>", save_combo)
            combo.bind("<FocusOut>", lambda e: combo.destroy())
            return

        # Extra Bonus Stepper
        if col_name == "bonus":
            try:
                start_val = float(current_val)
            except ValueError:
                start_val = 1.0

            spin = ttk.Spinbox(self.p_tree, from_=1.0, to=10.0, increment=0.5, format="%.1f", font=("Arial", 9))
            spin.set(start_val)
            spin.place(x=x, y=y, width=w, height=h)
            spin.focus_set()

            def save_spin(ev=None):
                try:
                    b_val = max(1.0, float(spin.get()))
                    current_values[col_index] = f"{b_val:.1f}"
                    self.p_tree.item(selected_iid, values=current_values)
                    self._save_cell_to_db(db_event_no, "extra_bonus", b_val)
                except ValueError:
                    pass
                spin.destroy()

            spin.bind("<Return>", save_spin)
            spin.bind("<FocusOut>", save_spin)
            return

        # Time & Total Heats
        entry = tk.Entry(self.p_tree, font=("Arial", 9), justify="center")
        entry.place(x=x, y=y, width=w, height=h)
        entry.insert(0, str(current_val))
        entry.select_range(0, "end")
        entry.focus_set()

        def save_entry(ev=None):
            raw_input = entry.get().strip()
            entry.destroy()

            if col_name == "time":
                formatted_time = self._parse_and_format_time(raw_input)
                if formatted_time is None:
                    messagebox.showerror("Invalid Time Format", "Please enter a valid time (eg 09:30 or 930).", parent=self)
                    return
                current_values[col_index] = formatted_time
                self.p_tree.item(selected_iid, values=current_values)
                self._save_cell_to_db(db_event_no, "event_time", formatted_time)

            elif col_name == "heats":
                try:
                    # Lowest allowable value is 1
                    h_val = max(1, int(raw_input))
                    current_values[col_index] = str(h_val)
                    self.p_tree.item(selected_iid, values=current_values)
                    ev_code = current_values[2]
                    # Update all event items with the same event code to keep synchronized
                    conn = get_connection()
                    cursor = conn.cursor()
                    if ev_code:
                        cursor.execute(f"UPDATE {self.p_table} SET totheats=? WHERE event_code=?", (h_val, ev_code))
                    else:
                        cursor.execute(f"UPDATE {self.p_table} SET totheats=? WHERE event_no=?", (h_val, db_event_no))
                    conn.commit()
                    conn.close()
                    self.refresh_program()
                except ValueError:
                    messagebox.showerror("Error", "Total Heats must be an integer (minimum 1).", parent=self)

        entry.bind("<Return>", save_entry)
        entry.bind("<FocusOut>", save_entry)

    def _parse_and_format_time(self, raw):
        if not raw:
            return "09:00"
        clean = raw.replace(":", "").replace(".", "").strip()
        if not clean.isdigit():
            return None
        try:
            if len(clean) in (1, 2):
                h, m = int(clean), 0
            elif len(clean) == 3:
                h, m = int(clean[0]), int(clean[1:])
            elif len(clean) == 4:
                h, m = int(clean[:2]), int(clean[2:])
            else:
                return None
            t = datetime.time(h, m)
            return t.strftime("%H:%M")
        except (ValueError, TypeError):
            return None

    def _save_cell_to_db(self, event_no, db_field, value):
        conn = get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute(f"UPDATE {self.p_table} SET {db_field}=? WHERE event_no=?", (value, event_no))
            conn.commit()
        finally:
            conn.close()

    def reorder_event_list(self):
        if not messagebox.askyesno("Confirm Re-Order", "Sort all events by Time and sequentially renumber Event No.?\n\nProceed?", parent=self):
            return

        conn = get_connection()
        try:
            cursor = conn.cursor()
            
            # Disable foreign key checks temporarily during the re-ordering transaction
            cursor.execute("PRAGMA foreign_keys = OFF;")
            
            cursor.execute(f"SELECT event_no, event_time, event_code, isfinal, partbonus, stdbonus, recbonus, extra_bonus, totheats FROM {self.p_table} ORDER BY event_time ASC, event_no ASC")
            sorted_events = cursor.fetchall()

            # Determine matching lane table dynamically
            if "final" in self.p_table.lower():
                l_table = "lane_finals"
            elif "semi" in self.p_table.lower():
                l_table = "lane_semis"
            else:
                l_table = "lane_heats"

            # Shifting existing assignments in l_table to temporary large numbers first to prevent swapping conflicts
            for idx, row in enumerate(sorted_events, start=1):
                old_no = row[0]
                temp_no = old_no + 10000
                cursor.execute(f"UPDATE {l_table} SET event_no=? WHERE event_no=?", (temp_no, old_no))

            # Clear old program schedule rows
            cursor.execute(f"DELETE FROM {self.p_table}")
            
            # Reinsert sorted schedule rows with sequential Event Numbers and restore the renumbered lanes
            for new_no, row in enumerate(sorted_events, start=1):
                old_no = row[0]
                temp_no = old_no + 10000
                
                # Insert sorted schedule row
                cursor.execute(f"INSERT INTO {self.p_table} (event_no, event_time, event_code, isfinal, partbonus, stdbonus, recbonus, extra_bonus, totheats) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                               (new_no, row[1], row[2], row[3], row[4], row[5], row[6], row[7], row[8]))
                
                # Update lane assignments to point to the new sequential event number
                cursor.execute(f"UPDATE {l_table} SET event_no=? WHERE event_no=?", (new_no, temp_no))

            # Turn foreign key checks back on after database integrity is fully restored
            cursor.execute("PRAGMA foreign_keys = ON;")
            conn.commit()
        except Exception as e:
            conn.rollback()
            messagebox.showerror("Error", f"Failed to re-order event list: {e}", parent=self)
        finally:
            conn.close()

        self.recalculate_all_heats_by_code()
        messagebox.showinfo("Re-Order Complete", "All events sorted by Time and Event No. renumbered! All participant assignments successfully preserved and matched!", parent=self)

    def add_new_item(self):
        """Creates a new event item. If same event_code already exists, Total Heats auto-increases."""
        # Check if user has an event selected to pre-fill
        selected_iid = self.p_tree.focus()
        initial_code = ""
        initial_time = "09:00"
        if selected_iid:
            vals = self.p_tree.item(selected_iid, "values")
            initial_time = vals[1]
            initial_code = vals[2]

        # Modal dialog to choose event code and time
        dlg = tk.Toplevel(self)
        dlg.title("➕ Create New Schedule Event Item")
        dlg.geometry("450x260")
        dlg.configure(bg="#ffffff")
        dlg.resizable(False, False)
        dlg.grab_set()

        tk.Label(dlg, text="➕ Add Program Schedule Item", font=("Arial", 11, "bold"), bg="#27ae60", fg="white", pady=8).pack(fill="x")
        frm = tk.Frame(dlg, bg="#ffffff", padx=20, pady=15)
        frm.pack(fill="both", expand=True)

        tk.Label(frm, text="Select Event Code:", bg="#ffffff", font=("Arial", 9, "bold")).pack(anchor="w", pady=(2, 2))
        combo_code = ttk.Combobox(frm, values=self.events_list, state="readonly", font=("Arial", 9))
        combo_code.pack(fill="x", pady=(0, 10))

        # Pre-select matching event code
        if initial_code:
            for item in self.events_list:
                if item.startswith(f"{initial_code} |"):
                    combo_code.set(item)
                    break
        if not combo_code.get() and self.events_list:
            combo_code.set(self.events_list[0])

        tk.Label(frm, text="Scheduled Time (HH:MM):", bg="#ffffff", font=("Arial", 9, "bold")).pack(anchor="w", pady=(2, 2))
        ent_time = tk.Entry(frm, font=("Arial", 9))
        ent_time.insert(0, initial_time)
        ent_time.pack(fill="x", pady=(0, 10))

        lbl_heat_info = tk.Label(frm, text="", bg="#ffffff", font=("Arial", 8, "italic"), fg="#2980b9")
        lbl_heat_info.pack(anchor="w", pady=(0, 10))

        def update_preview(event=None):
            sel = combo_code.get()
            if sel:
                c_val = sel.split(" | ")[0]
                conn = get_connection()
                cursor = conn.cursor()
                cursor.execute(f"SELECT COUNT(*) FROM {self.p_table} WHERE event_code=?", (c_val,))
                cur_count = cursor.fetchone()[0] or 0
                conn.close()
                new_heats = cur_count + 1
                lbl_heat_info.configure(text=f"Current items for this code: {cur_count}  ➔  New Total Heats will be: {new_heats} (Heat #{new_heats})")

        combo_code.bind("<<ComboboxSelected>>", update_preview)
        update_preview()

# Replace the `do_create` function inside `add_new_item` of `ProgramScheduleDialog` in program_prep.py with:
        def do_create():
            sel_event = combo_code.get()
            if not sel_event:
                messagebox.showerror("Error", "Please select an event code.", parent=dlg)
                return

            event_code = sel_event.split(" | ")[0]
            event_name = sel_event.split(" | ")[1] if " | " in sel_event else ""
            time_val = self._parse_and_format_time(ent_time.get()) or "09:00"

            conn = get_connection()
            try:
                cursor = conn.cursor()

                # Fetch target event attributes from master Event Management Console to dictate forwarding data-flow
                cursor.execute("""
                    SELECT COALESCE(set_lane, 1), COALESCE(class_score, 1), COALESCE(house_score, 1), COALESCE(self_score, 1), event_type, event_name
                    FROM events WHERE event_code=?
                """, (event_code,))
                ev_meta = cursor.fetchone()

                if ev_meta:
                    set_lane, class_score, house_score, self_score, event_type, event_name_full = ev_meta
                else:
                    set_lane, class_score, house_score, self_score, event_type, event_name_full = 1, 1, 1, 1, "Track", ""

                # Check if Relay event
                is_relay = "relay" in str(event_type).lower() or "relay" in str(event_name_full).lower() or "4x" in str(event_name_full).lower() or "relay" in str(event_code).lower()
                
                # Fetch relay multiplier from system settings
                cursor.execute("SELECT setting_value FROM system_settings WHERE setting_key='relay_multiplier'")
                relay_mult_row = cursor.fetchone()
                relay_mult = float(relay_mult_row[0]) if (relay_mult_row and relay_mult_row[0]) else 2.0
                
                # Set extra bonus default as 1.0, auto adjust to relay multiplier if it's a Relay event
                extra_bonus_val = relay_mult if is_relay else 1.0

                # Align mapping values (e.g. self_score controls participation bonus, etc.)
                is_final_derived = 1 if set_lane == 0 else 0
                part_score_derived = self_score
                std_score_derived = class_score
                break_score_derived = house_score

                cursor.execute(f"SELECT MAX(event_no) FROM {self.p_table}")
                max_no = cursor.fetchone()[0] or 0
                new_no = max_no + 1

                # Calculate existing items for this event_code
                cursor.execute(f"SELECT COUNT(*) FROM {self.p_table} WHERE event_code=?", (event_code,))
                existing_count = cursor.fetchone()[0] or 0
                new_total_heats = max(1, existing_count + 1)

                name_field_clause = ", event_name" if "event_name" in self.p_cols else ""
                name_val_clause = ", ?" if "event_name" in self.p_cols else ""
                params = [
                    new_no, time_val, event_code, is_final_derived,
                    part_score_derived, std_score_derived, break_score_derived, extra_bonus_val, new_total_heats
                ]
                if "event_name" in self.p_cols:
                    params.append(event_name)

                cursor.execute(f"""
                    INSERT INTO {self.p_table}
                    (event_no, event_time, event_code, isfinal, partbonus, stdbonus, recbonus, extra_bonus, totheats{name_field_clause})
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?{name_val_clause})
                """, params)

                # Auto-increase Total Heats on all event items with the same event code
                cursor.execute(f"UPDATE {self.p_table} SET totheats=? WHERE event_code=?", (new_total_heats, event_code))
                conn.commit()
            finally:
                conn.close()

            dlg.destroy()
            self.refresh_program()

            # Select and scroll to the new item
            children = self.p_tree.get_children()
            if children:
                self.p_tree.selection_set(children[-1])
                self.p_tree.see(children[-1])

        tk.Button(frm, text="➕ Create Event Item", bg="#27ae60", fg="white", font=("Arial", 9, "bold"),
                  command=do_create, cursor="hand2", pady=5).pack(fill="x")

    def delete_item(self):
        selected = self.p_tree.selection()
        if not selected:
            messagebox.showwarning("No Selection", "Please click on an event row to delete.", parent=self)
            return

        db_event_no = self.p_tree.item(selected[0], "tags")[0]
        if messagebox.askyesno("Confirm Delete", f"Permanently remove Event #{db_event_no} from schedule?", parent=self):
            conn = get_connection()
            try:
                cursor = conn.cursor()
                cursor.execute(f"SELECT event_code FROM {self.p_table} WHERE event_no=?", (db_event_no,))
                row_code = cursor.fetchone()
                del_code = row_code[0] if row_code else None

                cursor.execute(f"DELETE FROM {self.p_table} WHERE event_no=?", (db_event_no,))

                # If this event code has remaining items, adjust Total Heats accordingly (minimum 1)
                if del_code:
                    cursor.execute(f"SELECT COUNT(*) FROM {self.p_table} WHERE event_code=?", (del_code,))
                    rem_count = cursor.fetchone()[0] or 0
                    new_heats = max(1, rem_count)
                    cursor.execute(f"UPDATE {self.p_table} SET totheats=? WHERE event_code=?", (new_heats, del_code))

                conn.commit()
            finally:
                conn.close()

            self.refresh_program()
