import tkinter as tk
from tkinter import messagebox, ttk
import re
import sqlite3
from src.database.connection import get_connection

def migrate_events_table_for_records():
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("PRAGMA table_info(events)")
        cols = [r[1].lower() for r in cursor.fetchall()]
        columns_to_add = {
            "record_athlete": "TEXT DEFAULT NULL",
            "record_house": "TEXT DEFAULT NULL",
            "record_year": "TEXT DEFAULT NULL",
            "record_holder": "TEXT DEFAULT NULL",
            "standard_score": "TEXT DEFAULT NULL"
        }
        for col, col_def in columns_to_add.items():
            if col not in cols:
                cursor.execute(f"ALTER TABLE events ADD COLUMN {col} {col_def}")
        conn.commit()
    except Exception as e:
        print("Events records column migration notice:", e)
    finally:
        conn.close()


def is_field_event(evt_type, evt_name, evt_code):
    evt_type = str(evt_type or "").strip().upper()
    evt_name = str(evt_name or "").strip().lower()
    evt_code = str(evt_code or "").strip().lower()
    
    if "FIELD" in evt_type or evt_type.startswith("F"):
        return True
        
    field_terms = [
        "jump", "throw", "put", "javelin", "discus", "shot put", "vault",
        "跳高", "跳遠", "三級跳", "鉛球", "鐵餅", "標槍", "撐竿跳", "田賽"
    ]
    if any(term in evt_name for term in field_terms):
        return True
        
    code_clean = re.sub(r'[^a-z]', '', evt_code)
    if any(code_clean.startswith(prefix) for prefix in ["fl", "hj", "lj", "tj", "sp", "dt", "jt", "pv"]):
        return True
        
    return False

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

class RecordHoldersStandardsFrame(tk.Frame):
    def __init__(self, parent):
        super().__init__(parent, bg="#ffffff", padx=20, pady=20)
        migrate_events_table_for_records()

        tk.Label(self, text="🏅 Master Event Record Holders, Standards & Position Settings Console", font=("Arial", 14, "bold"), bg="#ffffff", fg="#2c3e50").pack(anchor="w", pady=(0, 15))

        notebook = ttk.Notebook(self)
        notebook.pack(fill="both", expand=True)

        tab1 = tk.Frame(notebook, bg="#ffffff")
        notebook.add(tab1, text=" Records & Standards ")

        workspace = tk.Frame(tab1, bg="#ffffff")
        workspace.pack(fill="both", expand=True)

        grid_frm = tk.LabelFrame(workspace, text=" Event Records & Standards List (Double-click any cell below to Edit directly) ", font=("Arial", 10, "bold"), bg="#ffffff", fg="#2c3e50", padx=10, pady=10)
        grid_frm.pack(fill="both", expand=True)

        self.columns = ("code", "name", "type", "grade", "sex", "holder", "house", "year", "best_rec", "standard")
        self.tree = ttk.Treeview(grid_frm, columns=self.columns, show="headings", selectmode="browse", height=15)

        headers = {
            "code": "Event Code", "name": "Event Name", "type": "Track/Field", "grade": "Grade", "sex": "Sex Limit",
            "holder": "Holder", "house": "House Code", "year": "Record Year",
            "best_rec": "Best Record", "standard": "Standard"
        }
        for col, txt in headers.items():
            self.tree.heading(col, text=txt, anchor="center")
            self.tree.column(col, anchor="center", width=120)
        self.tree.column("name", width=180, anchor="w")

        scroll_y = ttk.Scrollbar(grid_frm, orient="vertical", command=self.tree.yview)
        scroll_x = ttk.Scrollbar(grid_frm, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=scroll_y.set, xscrollcommand=scroll_x.set)
        self.tree.pack(fill="both", expand=True)
        scroll_y.pack(side="right", fill="y")
        scroll_x.pack(side="bottom", fill="x")

        self.tree.bind("<Double-1>", self.on_double_click_inline)

        # Tab 1 control frame for adding/deleting events directly
        tab1_ctrl = tk.Frame(tab1, bg="#ffffff")
        tab1_ctrl.pack(fill="x", padx=15, pady=5)
        tk.Button(tab1_ctrl, text="➕ Add Record & Standards Row", bg="#2ecc71", fg="white", font=("Arial", 9, "bold"), padx=10, pady=5, command=self.add_record_standard, cursor="hand2").pack(side="left", padx=5)
        tk.Button(tab1_ctrl, text="❌ Delete Selected Record Row", bg="#e74c3c", fg="white", font=("Arial", 9, "bold"), padx=10, pady=5, command=self.delete_record_row, cursor="hand2").pack(side="left", padx=5)

        tab2 = tk.Frame(notebook, bg="#ffffff")
        notebook.add(tab2, text=" Position Scores & Lane Settings ")

        tk.Label(tab2, text="💡 Double-click any cell (Lane Priority / Position Score) to edit. Add or delete lanes below.", font=("Arial", 8, "italic"), bg="#ffffff", fg="#7f8c8d").pack(anchor="w", padx=15, pady=(10, 5))

        settings_frm = tk.LabelFrame(tab2, text=" Position Scores & Lane Priority List ", font=("Arial", 10, "bold"), bg="#ffffff", fg="#2c3e50", padx=10, pady=10)
        settings_frm.pack(fill="both", expand=True, padx=15, pady=5)

        self.settings_columns = ("pos", "lane", "score")
        self.settings_tree = ttk.Treeview(settings_frm, columns=self.settings_columns, show="headings", selectmode="browse", height=12)
        self.settings_tree.heading("pos", text="Position")
        self.settings_tree.heading("lane", text="Lane Priority")
        self.settings_tree.heading("score", text="Position Score")
        for c in ("pos", "lane", "score"):
            self.settings_tree.column(c, anchor="center", width=200)

        settings_scroll_y = ttk.Scrollbar(settings_frm, orient="vertical", command=self.settings_tree.yview)
        self.settings_tree.configure(yscrollcommand=settings_scroll_y.set)
        self.settings_tree.pack(fill="both", expand=True, side="left")
        settings_scroll_y.pack(side="right", fill="y")

        self.settings_tree.bind("<Double-1>", self.on_double_click_settings)

        ctrl_frame = tk.Frame(tab2, bg="#ffffff")
        ctrl_frame.pack(fill="x", padx=15, pady=10)

        tk.Button(ctrl_frame, text="➕ Add Lane Row", bg="#2ecc71", fg="white", font=("Arial", 9, "bold"), padx=10, pady=5, command=self.add_lane_row, cursor="hand2").pack(side="left", padx=5)
        tk.Button(ctrl_frame, text="❌ Delete Selected Lane Row", bg="#e74c3c", fg="white", font=("Arial", 9, "bold"), command=self.delete_lane_row, cursor="hand2").pack(side="left", padx=5)

        self.load_grid_data()
        self.load_settings_data()

    def on_show(self):
        self.load_grid_data()
        self.load_settings_data()

    def load_grid_data(self):
        for item in self.tree.get_children():
            self.tree.delete(item)
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("PRAGMA table_info(events)")
        cols = [r[1].lower() for r in cursor.fetchall()]
        std_col = "standard_score" if "standard_score" in cols else ("standard_time" if "standard_time" in cols else "NULL")
        try:
            query = f"SELECT event_code, event_name, grade, event_sex, COALESCE(record_athlete, ''), COALESCE(record_house, ''), COALESCE(record_year, ''), COALESCE(record_holder, ''), COALESCE({std_col}, ''), event_type FROM events ORDER BY event_code ASC"
            cursor.execute(query)
            for r in cursor.fetchall():
                is_track = not is_field_event(r[9], r[1], r[0])
                formatted_best = format_record_value(r[7], is_track)
                formatted_std = format_record_value(r[8], is_track)
                display_row = (r[0], r[1], r[9] or "Track", r[2], r[3], r[4] or "--", r[5] or "--", r[6] or "--", formatted_best, formatted_std)
                self.tree.insert("", "end", values=display_row, tags=(r[0],))
        except Exception as e:
            print("Failed to load events records:", e)
        finally:
            conn.close()

    def load_settings_data(self):
        for item in self.settings_tree.get_children():
            self.settings_tree.delete(item)
        conn = get_connection()
        cursor = conn.cursor()
        try:
            cursor.execute("SELECT position, lane_priority, position_score FROM position_lane_settings ORDER BY position ASC")
            for r in cursor.fetchall():
                self.settings_tree.insert("", "end", values=(r[0], r[1] if r[1] is not None else "--", r[2]), tags=(r[0],))
        except Exception as e:
            print("Failed to load position settings:", e)
        finally:
            conn.close()

    def on_double_click_inline(self, event=None):
        region = self.tree.identify_region(event.x, event.y)
        if region != "cell": return
        column = self.tree.identify_column(event.x)
        column_index = int(column.replace("#", "")) - 1
        item_id = self.tree.identify_row(event.y)
        if not item_id: return
        event_code = self.tree.item(item_id, "tags")[0]
        if column_index not in range(10): return
        bbox = self.tree.bbox(item_id, column)
        if not bbox: return
        x, y, w, h = bbox
        current_val = self.tree.item(item_id, "values")[column_index]
        if current_val == "--": current_val = ""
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
            cursor.execute("SELECT event_type, event_name, event_code FROM events WHERE event_code=?", (event_code,))
            ev_meta = cursor.fetchone()
            is_track = True
            if ev_meta:
                is_track = not is_field_event(ev_meta[0], ev_meta[1], ev_meta[2])
            cursor.execute("PRAGMA table_info(events)")
            cols = [r[1].lower() for r in cursor.fetchall()]
            std_col = "standard_score" if "standard_score" in cols else "standard_time"
            try:
                if column_index == 0:
                    cursor.execute("UPDATE events SET event_code=? WHERE event_code=?", (new_val or None, event_code))
                elif column_index == 1:
                    cursor.execute("UPDATE events SET event_name=? WHERE event_code=?", (new_val or None, event_code))
                elif column_index == 2:
                    cursor.execute("UPDATE events SET event_type=? WHERE event_code=?", (new_val or None, event_code))
                elif column_index == 3:
                    cursor.execute("UPDATE events SET grade=? WHERE event_code=?", (new_val or None, event_code))
                elif column_index == 4:
                    cursor.execute("UPDATE events SET event_sex=? WHERE event_code=?", (new_val or None, event_code))
                elif column_index == 5:
                    cursor.execute("UPDATE events SET record_athlete=? WHERE event_code=?", (new_val or None, event_code))
                elif column_index == 6:
                    cursor.execute("UPDATE events SET record_house=? WHERE event_code=?", (new_val.upper() or None, event_code))
                elif column_index == 7:
                    cursor.execute("UPDATE events SET record_year=? WHERE event_code=?", (new_val or None, event_code))
                elif column_index == 8:
                    formatted_val = format_record_value(new_val, is_track) if new_val else None
                    cursor.execute("UPDATE events SET record_holder=? WHERE event_code=?", (formatted_val, event_code))
                elif column_index == 9:
                    formatted_val = format_record_value(new_val, is_track) if new_val else None
                    cursor.execute(f"UPDATE events SET {std_col}=? WHERE event_code=?", (formatted_val, event_code))
                conn.commit()
            except Exception as e:
                print("Failed to save inline edit:", e)
            finally:
                conn.close()
                self.load_grid_data()
        entry.bind("<Return>", save_inline_edit)
        entry.bind("<FocusOut>", lambda e: entry.destroy())

    def on_double_click_settings(self, event=None):
        region = self.settings_tree.identify_region(event.x, event.y)
        if region != "cell": return
        column = self.settings_tree.identify_column(event.x)
        column_index = int(column.replace("#", "")) - 1
        item_id = self.settings_tree.identify_row(event.y)
        if not item_id: return
        pos_id = self.settings_tree.item(item_id, "tags")[0]
        if column_index not in (1, 2): return
        bbox = self.settings_tree.bbox(item_id, column)
        if not bbox: return
        x, y, w, h = bbox
        current_val = self.settings_tree.item(item_id, "values")[column_index]
        if current_val == "--": current_val = ""
        entry = tk.Entry(self.settings_tree)
        entry.insert(0, str(current_val))
        entry.select_range(0, tk.END)
        entry.focus_set()
        entry.place(x=x, y=y, width=w, height=h)
        def save_settings_edit(event_obj=None):
            new_val = entry.get().strip()
            entry.destroy()
            db_col = "lane_priority" if column_index == 1 else "position_score"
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
            try:
                cursor.execute(f"UPDATE position_lane_settings SET {db_col}=? WHERE position=?", (db_val, pos_id))
                conn.commit()
            except Exception as e:
                print("Failed to save lane settings edit:", e)
            finally:
                conn.close()
                self.load_settings_data()
        entry.bind("<Return>", save_settings_edit)
        entry.bind("<FocusOut>", lambda e: entry.destroy())

    def add_lane_row(self):
        conn = get_connection()
        cursor = conn.cursor()
        try:
            cursor.execute("SELECT MAX(position) FROM position_lane_settings")
            max_pos = cursor.fetchone()[0]
            next_pos = (max_pos + 1) if max_pos else 1
            cursor.execute("INSERT INTO position_lane_settings (position, lane_priority, position_score) VALUES (?, NULL, 0)", (next_pos,))
            conn.commit()
        except Exception as e:
            print("Failed to add lane row:", e)
        finally:
            conn.close()
            self.load_settings_data()

    def delete_lane_row(self):
        selected = self.settings_tree.selection()
        if not selected: return
        pos_id = self.settings_tree.item(selected[0], "tags")[0]
        if messagebox.askyesno("Confirm Delete", f"Are you sure you want to delete Position {pos_id}?", parent=self):
            conn = get_connection()
            cursor = conn.cursor()
            try:
                cursor.execute("DELETE FROM position_lane_settings WHERE position=?", (pos_id,))
                conn.commit()
            except Exception as e:
                print("Failed to delete lane row:", e)
            finally:
                conn.close()
                self.load_settings_data()

    def add_record_standard(self):
        conn = get_connection()
        cursor = conn.cursor()
        import random
        rand_code = f"NEW-EV-{random.randint(1000, 9999)}"
        try:
            cursor.execute("INSERT INTO events (event_code, event_name, event_type, grade, event_sex) VALUES (?, 'New Event', 'Track', 'Grade A', 'Mixed')", (rand_code,))
            conn.commit()
        except Exception as e:
            print("Failed to add default record row:", e)
        finally:
            conn.close()
            self.load_grid_data()

    def delete_record_row(self):
        selected = self.tree.selection()
        if not selected: return
        event_code = self.tree.item(selected[0], "tags")[0]
        if messagebox.askyesno("Confirm Delete", f"Are you sure you want to delete Event Code '{event_code}'?", parent=self):
            conn = get_connection()
            cursor = conn.cursor()
            try:
                cursor.execute("DELETE FROM events WHERE event_code=?", (event_code,))
                conn.commit()
            except Exception as e:
                print("Failed to delete record row:", e)
            finally:
                conn.close()
                self.load_grid_data()
