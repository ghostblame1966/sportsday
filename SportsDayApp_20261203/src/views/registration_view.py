"""
Athlete Registration Hub Module
Path: src/views/registration_view.py
Sports Day Game Management System
This version corrects the data mapping for Student ID and ID No.
"""

import csv
import os
import sqlite3
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from src.database.connection import get_connection

class RegistrationFrame(tk.Frame):
    def __init__(self, parent):
        super().__init__(parent, bg="#ffffff", padx=20, pady=20)
        
        # Header and Controls (No changes in this section)
        tk.Label(self, text="📋 Athletes & Competitors Registration Hub", font=("Arial", 14, "bold"), bg="#ffffff", fg="#2c3e50").pack(anchor="w", pady=(0, 15))
        controls_frame = tk.LabelFrame(self, text=" Roster Management Actions ", bg="#ffffff", font=("Arial", 10, "bold"), fg="#2c3e50", padx=15, pady=15)
        controls_frame.pack(fill="x", pady=(0, 15))
        tk.Button(controls_frame, text="👤 Add / Edit Athlete Records", bg="#2980b9", fg="white", font=("Arial", 10, "bold"), command=self.open_athletes_editor_popup, padx=12, pady=8, cursor="hand2").pack(side="left", padx=3)
        tk.Button(controls_frame, text="⚡ Bulk Assign Grade", bg="#9b59b6", fg="white", font=("Arial", 10, "bold"), command=self.open_bulk_assign_grade_tool, padx=12, pady=8, cursor="hand2").pack(side="left", padx=3)
        tk.Button(controls_frame, text="📂 Upload Bulk CSV File", bg="#2ecc71", fg="white", font=("Arial", 10, "bold"), command=self.bulk_import, padx=12, pady=8, cursor="hand2").pack(side="left", padx=3)
        tk.Button(controls_frame, text="📄 Download CSV Template", bg="#7f8c8d", fg="white", font=("Arial", 10, "bold"), command=self.generate_template, padx=12, pady=8, cursor="hand2").pack(side="left", padx=3)
        tk.Button(controls_frame, text="⚙️ Manage Grade Divisions", bg="#7f8c8d", fg="white", font=("Arial", 10, "bold"), command=self.manage_grades, padx=12, pady=8, cursor="hand2").pack(side="left", padx=3)

        # Search Frame (No changes in this section)
        search_frame = tk.LabelFrame(self, text=" 🔍 Search & Filter Athlete Records ", bg="#ffffff", font=("Arial", 10, "bold"), fg="#2c3e50", padx=15, pady=10)
        search_frame.pack(fill="x", pady=(0, 15))
        tk.Label(search_frame, text="Query Text:", font=("Arial", 9, "bold"), bg="#ffffff").pack(side="left", padx=(5, 5))
        self.search_entry = tk.Entry(search_frame, font=("Arial", 10), width=35)
        self.search_entry.pack(side="left", padx=5)
        self.search_entry.bind("<Return>", lambda event: self.load_grid_data())
        tk.Button(search_frame, text="🔍 Search", bg="#2980b9", fg="white", font=("Arial", 9, "bold"), command=self.load_grid_data, cursor="hand2").pack(side="left", padx=5)
        tk.Button(search_frame, text="🔄 Reset List", bg="#7f8c8d", fg="white", font=("Arial", 9, "bold"), command=self.reset_search, cursor="hand2").pack(side="left", padx=5)

        # Main Workspace and Grids
        workspace = tk.Frame(self, bg="#ffffff")
        workspace.pack(fill="both", expand=True)
        workspace.grid_rowconfigure(0, weight=1)
        workspace.grid_columnconfigure(0, weight=2)
        workspace.grid_columnconfigure(2, weight=1)
        
        self.tree = ttk.Treeview(workspace, columns=("record_no", "student_id", "id_no", "eng_name", "class", "house", "grade", "level"), show="headings", selectmode="browse")
        self.tree.heading("record_no", text="Record No")
        self.tree.heading("student_id", text="Student ID")
        self.tree.heading("id_no", text="ID No")
        self.tree.heading("eng_name", text="English Name")
        self.tree.heading("class", text="Class")
        self.tree.heading("house", text="House")
        self.tree.heading("grade", text="Grade")
        self.tree.heading("level", text="Level")
        for col in ("record_no", "student_id", "id_no", "class", "house", "grade", "level"):
             self.tree.column(col, width=80, anchor="center")
        self.tree.column("eng_name", width=150, anchor="w")
        
        scroll_y = ttk.Scrollbar(workspace, orient="vertical", command=self.tree.yview)
        scroll_x = ttk.Scrollbar(workspace, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=scroll_y.set, xscrollcommand=scroll_x.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        scroll_y.grid(row=0, column=0, sticky="nse", rowspan=2)
        scroll_x.grid(row=1, column=0, sticky="ews")
        
        self.tree.bind("<<TreeviewSelect>>", self.reveal_bio_details)
        
        # Bio Card (No changes in this section)
        self.bio_card = tk.LabelFrame(workspace, text=" 🧬 Biological Info Profile ", bg="#f8f9fa", font=("Arial", 10, "bold"), fg="#2980b9", padx=15, pady=15)
        self.bio_card.grid(row=0, column=2, sticky="nsew", padx=(15, 0))
        self.bio_labels = {}
        fields = [
            ("Student ID:", "student_id"), ("ID No:", "id_no"), ("English Name:", "eng_name"),
            ("Chinese Name:", "chi_name"), ("Gender:", "gender"), ("Class / No:", "class_details"),
            ("Birthday:", "birthday"), ("Height:", "height"), ("Weight:", "weight"),
            ("House:", "house"), ("Grade:", "grade"), ("Level:", "level")
        ]
        font_bold = ("Arial", 9, "bold")
        for idx, (label, key) in enumerate(fields):
            tk.Label(self.bio_card, text=label, font=font_bold, bg="#f8f9fa", fg="#7f8c8d").grid(row=idx, column=0, sticky="w", pady=3)
            val_label = tk.Label(self.bio_card, text="--", font=("Arial", 9), bg="#f8f9fa", fg="#2c3e50")
            val_label.grid(row=idx, column=1, sticky="w", padx=10, pady=3)
            self.bio_labels[key] = val_label
        self.on_show()

    def get_grades(self):
        try:
            conn_gr = get_connection()
            cursor_gr = conn_gr.cursor()
            cursor_gr.execute("SELECT grade_name FROM grades ORDER BY grade_name ASC")
            res = [r[0] for r in cursor_gr.fetchall()]
            conn_gr.close()
            return res
        except Exception:
            return ["A", "B", "C", "D"]

    def manage_grades(self):
        pop = tk.Toplevel(self)
        pop.title("Manage Grade Divisions")
        pop.geometry("400x450")
        pop.configure(bg="#ffffff")
        pop.grab_set()

        tk.Label(pop, text="⚙️ Configure Grade Divisions", font=("Arial", 11, "bold"), bg="#2c3e50", fg="white", pady=8).pack(fill="x")
        f = tk.Frame(pop, bg="#ffffff", padx=15, pady=10)
        f.pack(fill="both", expand=True)

        input_frame = tk.Frame(f, bg="#ffffff")
        input_frame.pack(fill="x", pady=(0, 10))
        entry_grade = tk.Entry(input_frame, font=("Arial", 10))
        entry_grade.pack(side="left", fill="x", expand=True, padx=(0, 5))

        def add_grade():
            val = entry_grade.get().strip()
            if not val:
                return
            try:
                conn_g = get_connection()
                cursor_g = conn_g.cursor()
                cursor_g.execute("INSERT OR IGNORE INTO grades (grade_code, grade_name) VALUES (?, ?)", (val, val))
                conn_g.commit()
                conn_g.close()
                entry_grade.delete(0, tk.END)
                refresh_grades_list()
            except sqlite3.IntegrityError:
                messagebox.showerror("Error", "Grade already exists.", parent=pop)

        tk.Button(input_frame, text="➕ Add Grade", bg="#2980b9", fg="white", font=("Arial", 9, "bold"), command=add_grade, cursor="hand2").pack(side="right")

        list_grades = tk.Listbox(f, font=("Arial", 10), height=12)
        list_grades.pack(fill="both", expand=True, pady=(0, 10))

        def refresh_grades_list():
            list_grades.delete(0, tk.END)
            conn_g = get_connection()
            cursor_g = conn_g.cursor()
            cursor_g.execute("SELECT grade_name FROM grades ORDER BY grade_name ASC")
            for row in cursor_g.fetchall():
                list_grades.insert(tk.END, row[0])
            conn_g.close()

        def delete_grade():
            sel = list_grades.curselection()
            if not sel:
                return
            val = list_grades.get(sel[0])
            if messagebox.askyesno("Confirm Delete", f"Delete grade division '{val}'? Events or athletes currently utilizing this division will remain linked.", parent=pop):
                conn_g = get_connection()
                cursor_g = conn_g.cursor()
                cursor_g.execute("DELETE FROM grades WHERE grade_name=?", (val,))
                conn_g.commit()
                conn_g.close()
                refresh_grades_list()

        tk.Button(f, text="❌ Delete Selected Grade", bg="#e74c3c", fg="white", font=("Arial", 9, "bold"), command=delete_grade, cursor="hand2").pack(fill="x")
        refresh_grades_list()

    def on_show(self):
        self.load_grid_data()

    def reset_search(self):
        self.search_entry.delete(0, tk.END)
        self.load_grid_data()

    def load_grid_data(self):
        for item in self.tree.get_children():
            self.tree.delete(item)
        
        search_query = self.search_entry.get().strip()
        conn = get_connection()
        try:
            cursor = conn.cursor()
            query = "SELECT record_no, student_id, id_no, english_name, class_name, house_code, grade, level FROM participants"
            params = []
            if search_query:
                val = f"%{search_query}%"
                query += " WHERE student_id LIKE ? OR id_no LIKE ? OR english_name LIKE ? OR chinese_name LIKE ? OR class_name LIKE ?"
                params.extend([val, val, val, val, val])
            query += " ORDER BY record_no DESC"
            cursor.execute(query, params)
            
            for row in cursor.fetchall():
                self.tree.insert("", "end", values=tuple(("--" if val is None else val) for val in row))
        finally:
            if conn:
                conn.close()

    def reveal_bio_details(self, event):
        selected = self.tree.selection()
        if not selected: return
        
        record_no = self.tree.item(selected[0])["values"][0]
        
        conn = get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT student_id, id_no, english_name, chinese_name, gender, 
                       class_name, class_no, birthday, height, weight, house_code, grade, level 
                FROM participants WHERE record_no = ?
            """, (record_no,))
            row = cursor.fetchone()
            
            if row:
                self.bio_labels["student_id"].config(text=row[0] if row[0] else "--")
                self.bio_labels["id_no"].config(text=row[1] if row[1] else "--")
                self.bio_labels["eng_name"].config(text=row[2] if row[2] else "--")
                self.bio_labels["chi_name"].config(text=row[3] if row[3] else "--")
                self.bio_labels["gender"].config(text=row[4] if row[4] else "--")
                class_txt = f"{row[5]} ({row[6]})" if row[5] and row[6] else (row[5] or "--")
                self.bio_labels["class_details"].config(text=class_txt)
                self.bio_labels["birthday"].config(text=row[7] if row[7] else "--")
                self.bio_labels["height"].config(text=f"{row[8]} m" if row[8] is not None else "--")
                self.bio_labels["weight"].config(text=f"{row[9]} kg" if row[9] is not None else "--")
                self.bio_labels["house"].config(text=row[10] if row[10] else "--")
                self.bio_labels["grade"].config(text=row[11] if row[11] else "--")
                self.bio_labels["level"].config(text=row[12] if row[12] else "--")
        finally:
            if conn:
                conn.close()

    def open_athletes_editor_popup(self):
        pop = tk.Toplevel(self)
        pop.title("👤 Athlete Records Registry Editor")
        pop.geometry("1200x700")
        pop.configure(bg="#ffffff")
        pop.grab_set()
        
        tk.Label(pop, text="👤 Athlete Records Database Console", font=("Arial", 12, "bold"), bg="#2c3e50", fg="white", pady=10).pack(fill="x")
        search_frm = tk.LabelFrame(pop, text=" Search & Action Filters ", bg="#ffffff", padx=10, pady=5)
        search_frm.pack(fill="x", padx=15, pady=5)
        tk.Label(search_frm, text="Filter Text:", bg="#ffffff", font=("Arial", 9, "bold")).pack(side="left", padx=5)
        p_search_entry = tk.Entry(search_frm, font=("Arial", 10), width=25)
        p_search_entry.pack(side="left", padx=5)
        
        def run_popup_search():
            for item in p_tree.get_children(): p_tree.delete(item)
            q = p_search_entry.get().strip()
            conn = get_connection()
            try:
                cursor = conn.cursor()
                query = "SELECT record_no, student_id, id_no, english_name, chinese_name, gender, class_name, class_no, birthday, height, weight, house_code, grade, level FROM participants"
                params = []
                if q:
                    val = f"%{q}%"
                    query += " WHERE student_id LIKE ? OR id_no LIKE ? OR english_name LIKE ? OR chinese_name LIKE ? OR class_name LIKE ?"
                    params = [val, val, val, val, val]
                query += " ORDER BY record_no DESC"
                cursor.execute(query, params)
                for row in cursor.fetchall():
                    p_tree.insert("", "end", values=tuple(("" if val is None else val) for val in row))
            finally:
                if conn: conn.close()
        
        p_search_entry.bind("<Return>", lambda e: run_popup_search())
        tk.Button(search_frm, text="🔍 Filter", bg="#2980b9", fg="white", font=("Arial", 9, "bold"), command=run_popup_search).pack(side="left", padx=5)
        tk.Button(search_frm, text="➕ Create New Athlete Row", bg="#2ecc71", fg="white", font=("Arial", 9, "bold"), command=lambda: create_default_athlete(pop, run_popup_search)).pack(side="right", padx=5)
        tk.Button(search_frm, text="❌ Delete Selected Rows", bg="#e74c3c", fg="white", font=("Arial", 9, "bold"), command=lambda: delete_selected_athletes(p_tree, run_popup_search)).pack(side="right", padx=5)
        
        grid_frm = tk.Frame(pop, bg="#ffffff")
        grid_frm.pack(fill="both", expand=True, padx=15, pady=5)
        grid_frm.grid_rowconfigure(0, weight=1)
        grid_frm.grid_columnconfigure(0, weight=1)
        
        p_columns = ("record_no", "student_id", "id_no", "eng_name", "chi_name", "gender", "class", "class_no", "birthday", "height", "weight", "house", "grade", "level")
        p_tree = ttk.Treeview(grid_frm, columns=p_columns, show="headings", selectmode="extended")
        
        headings = {"record_no": "Rec No", "student_id": "Student ID", "id_no": "ID No", "eng_name": "English Name", "chi_name": "Chinese Name", "gender": "Gender", "class": "Class", "class_no": "No.", "birthday": "Birthday", "height": "Height(m)", "weight": "Weight(kg)", "house": "House", "grade": "Grade", "level": "Level"}
        for col, text in headings.items():
            p_tree.heading(col, text=text)
            p_tree.column(col, width=80, anchor="center")
        p_tree.column("eng_name", width=140, anchor="w")
        
        p_scroll_y = ttk.Scrollbar(grid_frm, orient="vertical", command=p_tree.yview)
        p_scroll_x = ttk.Scrollbar(grid_frm, orient="horizontal", command=p_tree.xview)
        p_tree.configure(yscrollcommand=p_scroll_y.set, xscrollcommand=p_scroll_x.set)
        p_tree.grid(row=0, column=0, sticky="nsew")
        p_scroll_y.grid(row=0, column=1, sticky="ns")
        p_scroll_x.grid(row=1, column=0, sticky="ew")
        
        editor_card = tk.LabelFrame(pop, text=" Record Editor Panel ", bg="#ffffff", padx=10, pady=10)
        editor_card.pack(fill="x", padx=15, pady=10)
        inputs_frame = tk.Frame(editor_card, bg="#ffffff")
        inputs_frame.pack(fill="x")
        
        edit_fields = {}
        fields_cfg = [
            ("Student ID *", "student_id"), ("ID No", "id_no"), ("English Name", "english_name"),
            ("Chinese Name", "chinese_name"), ("Gender", "gender"), ("Class", "class_name"), 
            ("Class No.", "class_no"), ("Birthday", "birthday"), ("Height", "height"),
            ("Weight", "weight"), ("House Code", "house_code"), ("Grade", "grade"), ("Level", "level")
        ]
        
        for i, (label_txt, col_key) in enumerate(fields_cfg):
            row_idx, col_idx = divmod(i, 7)
            tk.Label(inputs_frame, text=label_txt, bg="#ffffff", font=("Arial", 8, "bold")).grid(row=row_idx * 2, column=col_idx, sticky="w", padx=3, pady=(2, 0))
            if col_key in ["gender", "house_code", "grade"]:
                widget = ttk.Combobox(inputs_frame, state="readonly", width=12)
                # Pull options from database
                if col_key == "gender": widget["values"] = ("M", "F", "X")
                elif col_key == "house_code":
                    try:
                        conn_h = get_connection()
                        cursor_h = conn_h.cursor()
                        cursor_h.execute("SELECT house_code FROM houses ORDER BY house_code ASC")
                        widget["values"] = [row[0] for row in cursor_h.fetchall()]
                        conn_h.close()
                    except Exception:
                        widget["values"] = ("RED", "BLUE", "GREEN", "YELLOW")
                elif col_key == "grade": widget["values"] = self.get_grades()
            else:
                widget = tk.Entry(inputs_frame, font=("Arial", 9), width=15)
            widget.grid(row=row_idx*2+1, column=col_idx, sticky="ew", padx=3, pady=(0,5))
            edit_fields[col_key] = widget
            
        action_btn = tk.Button(editor_card, text="💾 Save Selected Changes", bg="#27ae60", fg="white", font=("Arial", 10, "bold"), cursor="hand2")
        action_btn.pack(fill="x", pady=(10, 0))
        
        def on_popup_grid_selection_change(event):
            selected = p_tree.selection()
            if not selected: return
            
            if len(selected) == 1:
                editor_card.config(text=" Record Editor Panel (Single Edit Mode) ")
                vals = p_tree.item(selected[0])["values"]
                
                data_map = {
                    "record_no": vals[0], "student_id": vals[1], "id_no": vals[2],
                    "english_name": vals[3], "chinese_name": vals[4], "gender": vals[5],
                    "class_name": vals[6], "class_no": vals[7], "birthday": vals[8],
                    "height": vals[9], "weight": vals[10], "house_code": vals[11],
                    "grade": vals[12], "level": vals[13]
                }
                
                for key, widget in edit_fields.items():
                    if isinstance(widget, ttk.Combobox):
                        widget.set(data_map.get(key, ""))
                    else:
                        widget.delete(0, tk.END)
                        val = data_map.get(key, "")
                        if val and val != "None": widget.insert(0, val)
                
                action_btn.config(command=lambda: commit_single_athlete_changes(data_map["record_no"], edit_fields, run_popup_search, pop))
            else:
                editor_card.config(text=f" Record Editor Panel ({len(selected)} Records Selected - Batch Edit Mode) ")
                for key, widget in edit_fields.items():
                    if isinstance(widget, ttk.Combobox):
                        widget.set("")
                    else:
                        widget.delete(0, tk.END)
                # Parse record_nos for batch commit
                record_nos = [p_tree.item(item)["values"][0] for item in selected]
                action_btn.config(command=lambda: commit_batch_athlete_changes(record_nos, edit_fields, run_popup_search, pop))
        
        p_tree.bind("<<TreeviewSelect>>", on_popup_grid_selection_change)
        run_popup_search()
        pop.protocol("WM_DELETE_WINDOW", lambda: (self.load_grid_data(), pop.destroy()))

    def bulk_import(self):
        file_path = filedialog.askopenfilename(
            filetypes=[("CSV Files", "*.csv")]
        )
        if not file_path:
            return
            
        try:
            conn = get_connection()
            cursor = conn.cursor()
            
            imported_count = 0
            duplicate_count = 0
            
            with open(file_path, "r", encoding="utf-8-sig") as f:
                reader = csv.reader(f)
                headers = next(reader, None) # Skip headers
                
                for row in reader:
                    if not row:
                        continue
                        
                    student_id = row[0].strip() if len(row) > 0 else ""
                    id_no = row[1].strip() if len(row) > 1 else ""
                    
                    # FALLBACK RULE: If Student_ID is empty but ID_No is present, use ID_No!
                    if not student_id and id_no:
                        student_id = id_no
                        
                    if not student_id:
                        continue
                    eng_name = row[2].strip() if len(row) > 2 else ""
                    chi_name = row[3].strip() if len(row) > 3 else ""
                    gender = row[4].strip() if len(row) > 4 else "M"
                    class_name = row[5].strip() if len(row) > 5 else ""
                    class_no = row[6].strip() if len(row) > 6 else ""
                    birthday = row[7].strip() if len(row) > 7 else ""
                    
                    try:
                        height = float(row[8].strip()) if len(row) > 8 and row[8].strip() else None
                    except ValueError:
                        height = None
                        
                    try:
                        weight = float(row[9].strip()) if len(row) > 9 and row[9].strip() else None
                    except ValueError:
                        weight = None
                        
                    house_code = row[10].strip() if len(row) > 10 else ""
                    grade = row[11].strip() if len(row) > 11 else ""
                    level = row[12].strip() if len(row) > 12 else ""
                    
                    try:
                        cursor.execute("""
                            INSERT INTO participants (student_id, id_no, english_name, chinese_name, gender, class_name, class_no, birthday, height, weight, house_code, grade, level)
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """, (student_id, id_no, eng_name, chi_name, gender, class_name, class_no, birthday, height, weight, house_code, grade, level))
                        imported_count += 1
                    except sqlite3.IntegrityError:
                        duplicate_count += 1
                        
            conn.commit()
            conn.close()
            self.load_grid_data()
            
            msg = f"Bulk Import Completed Successfully!\n\n• New records imported: {imported_count}"
            if duplicate_count > 0:
                msg += f"\n• Skipped duplicate Student IDs: {duplicate_count}"
            messagebox.showinfo("Import Complete", msg)
        except Exception as e:
            messagebox.showerror("Error", f"Failed to complete bulk import.\nError: {e}")

    def generate_template(self):
        save_path = filedialog.asksaveasfilename(
            defaultextension=".csv",
            filetypes=[("CSV File", "*.csv")],
            initialfile="athletes_registration_template.csv"
        )
        if not save_path:
            return
            
        headers = ["Student_ID", "ID_No", "English_Name", "Chinese_Name", "Gender", "Class", "Class_No", "Birthday", "Height_m", "Weight_kg", "House_Code", "Grade", "Level"]
        try:
            with open(save_path, "w", newline="", encoding="utf-8-sig") as f:
                writer = csv.writer(f)
                writer.writerow(headers)
                writer.writerow(["S12345", "Y123456(7)", "Chan Tai Man", "陳大文", "M", "5A", "12", "2010-05-12", "1.72", "62.5", "RED", "A", "Junior"])
            messagebox.showinfo("Template Generated", f"CSV template successfully saved to:\n{save_path}")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to generate template.\nError: {e}")

    def open_bulk_assign_grade_tool(self):
        pop = tk.Toplevel(self)
        pop.title("⚡ Bulk Assign Grade Division")
        pop.geometry("400x250")
        pop.configure(bg="#ffffff")
        pop.grab_set()
        
        tk.Label(pop, text="⚡ Bulk Assign Grade to Students", font=("Arial", 11, "bold"), bg="#9b59b6", fg="white", pady=10).pack(fill="x")
        body = tk.Frame(pop, bg="#ffffff", padx=20, pady=20)
        body.pack(fill="both", expand=True)
        
        tk.Label(body, text="Select Target Class:", bg="#ffffff", font=("Arial", 9, "bold")).pack(anchor="w")
        
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT DISTINCT class_name FROM participants WHERE class_name IS NOT NULL AND TRIM(class_name) != '' ORDER BY class_name ASC")
        classes = ["All Classes"] + [row[0] for row in cursor.fetchall()]
        conn.close()
        
        class_combo = ttk.Combobox(body, values=classes, state="readonly")
        class_combo.pack(fill="x", pady=5)
        class_combo.set("All Classes")
        
        tk.Label(body, text="Assign Grade Division:", bg="#ffffff", font=("Arial", 9, "bold")).pack(anchor="w", pady=(10, 0))
        grades_list = self.get_grades()
        grade_combo = ttk.Combobox(body, values=grades_list, state="readonly")
        grade_combo.pack(fill="x", pady=5)
        if grades_list:
            grade_combo.set(grades_list[0])
        
        def do_bulk_assign():
            target_class = class_combo.get()
            target_grade = grade_combo.get()
            
            conn_save = get_connection()
            cursor_save = conn_save.cursor()
            try:
                if target_class == "All Classes":
                    cursor_save.execute("UPDATE participants SET grade = ?", (target_grade,))
                else:
                    cursor_save.execute("UPDATE participants SET grade = ? WHERE class_name = ?", (target_grade, target_class))
                conn_save.commit()
                self.load_grid_data()
                messagebox.showinfo("Success", f"Grade division '{target_grade}' has been assigned to students successfully!", parent=pop)
                pop.destroy()
            except Exception as e:
                messagebox.showerror("Error", f"Failed to bulk assign grade.\nError: {e}", parent=pop)
            finally:
                conn_save.close()
                
        tk.Button(body, text="⚡ Run Bulk Assign Division", bg="#9b59b6", fg="white", font=("Arial", 10, "bold"), command=do_bulk_assign, cursor="hand2", pady=5).pack(fill="x", pady=(15, 0))

def create_default_athlete(parent_window, refresh_callback):
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT COALESCE(MAX(record_no), 0) FROM participants")
        next_id = cursor.fetchone()[0] + 1
        temp_student_id = f"NEW_{next_id:04d}"
        
        cursor.execute("""
            INSERT INTO participants (student_id, english_name, class_name, gender, grade)
            VALUES (?, 'New Athlete', '1A', 'M', 'A')
        """, (temp_student_id,))
        conn.commit()
        refresh_callback()
        messagebox.showinfo("Record Created", f"Created new blank record with Student ID: {temp_student_id}.\nPlease select it from the list to edit its details.")
    except Exception as e:
        messagebox.showerror("Error", f"Failed to create new record.\nError: {e}")
    finally:
        conn.close()

def delete_selected_athletes(tree, refresh_callback):
    selected_items = tree.selection()
    if not selected_items:
        messagebox.showwarning("Selection Missing", "Please select one or more athlete records to delete.")
        return
        
    if messagebox.askyesno("Confirm Delete", f"Are you sure you want to delete {len(selected_items)} selected athlete record(s)?"):
        conn = get_connection()
        try:
            cursor = conn.cursor()
            for item in selected_items:
                record_no = tree.item(item)["values"][0]
                cursor.execute("DELETE FROM participants WHERE record_no = ?", (record_no,))
            conn.commit()
            refresh_callback()
            messagebox.showinfo("Success", "Selected athlete records successfully deleted!")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to delete records.\nError: {e}")
        finally:
            conn.close()

def commit_single_athlete_changes(record_no, edit_fields, refresh_callback, parent_window):
    data = {}
    for col, widget in edit_fields.items():
        data[col] = widget.get().strip()
        
    if not data["student_id"]:
        messagebox.showerror("Error", "Student ID is a required mandatory field.")
        return
        
    try:
        height = float(data["height"]) if data["height"] else None
    except ValueError:
        height = None
    try:
        weight = float(data["weight"]) if data["weight"] else None
    except ValueError:
        weight = None
        
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("""
            UPDATE participants 
            SET student_id=?, id_no=?, english_name=?, chinese_name=?, gender=?, 
                class_name=?, class_no=?, birthday=?, height=?, weight=?, 
                house_code=?, grade=?, level=?
            WHERE record_no=?
        """, (
            data["student_id"], data["id_no"], data["english_name"], data["chinese_name"], data["gender"],
            data["class_name"], data["class_no"], data["birthday"], height, weight,
            data["house_code"], data["grade"], data["level"], record_no
        ))
        conn.commit()
        refresh_callback()
        messagebox.showinfo("Success", "Athlete record successfully updated and saved!")
    except sqlite3.IntegrityError:
        messagebox.showerror("Duplicate Student ID", "Error: This Student ID already exists in the database. It must be unique.")
    except Exception as e:
        messagebox.showerror("Error", f"Failed to save changes.\nError: {e}")
    finally:
        conn.close()

def commit_batch_athlete_changes(record_nos, edit_fields, refresh_callback, parent_window):
    # Retrieve only non-empty fields to update
    updates = {}
    for col, widget in edit_fields.items():
        val = widget.get().strip()
        if val:
            updates[col] = val
            
    if not updates:
        messagebox.showwarning("No Fields Provided", "Please configure at least one field value to apply bulk changes.")
        return
        
    if messagebox.askyesno("Confirm Batch Update", f"Apply batch changes to {len(record_nos)} selected athlete records?"):
        conn = get_connection()
        try:
            cursor = conn.cursor()
            for record_no in record_nos:
                for col, val in updates.items():
                    if col == "height" or col == "weight":
                        try:
                            val = float(val)
                        except ValueError:
                            val = None
                    cursor.execute(f"UPDATE participants SET {col} = ? WHERE record_no = ?", (val, record_no))
            conn.commit()
            refresh_callback()
            messagebox.showinfo("Success", f"Batch updates successfully applied to {len(record_nos)} records!")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to apply batch updates.\nError: {e}")
        finally:
            conn.close()
