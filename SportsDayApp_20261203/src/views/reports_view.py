import tkinter as tk
from tkinter import messagebox, ttk
from src.models.report_model import query_dynamic_report, export_report_to_csv
from src.database.connection import get_connection

class ReportsFrame(tk.Frame):
    """Module: Admin dynamic report dashboard to filter competitor demographics & biological constants."""
    def __init__(self, parent):
        super().__init__(parent, bg="#ffffff", padx=20, pady=20)
        tk.Label(self, text="📊 Dynamic Report Generator & Exporter", font=("Arial", 14, "bold"), bg="#ffffff", fg="#2c3e50").pack(anchor="w", pady=(0, 15))

        filter_panel = tk.LabelFrame(self, text=" Dynamic Factor Configurations ", bg="#ffffff", font=("Arial", 10, "bold"), padx=15, pady=10)
        filter_panel.pack(fill="x", pady=(0, 15))

        for i in range(4): filter_panel.grid_columnconfigure(i, weight=1)

        tk.Label(filter_panel, text="House Filter:", bg="#ffffff", font=("Arial", 9)).grid(row=0, column=0, sticky="w")
        self.dept_select = ttk.Combobox(filter_panel, state="readonly")
        self.dept_select.grid(row=1, column=0, padx=5, pady=5, sticky="ew")

        tk.Label(filter_panel, text="Gender Filter:", bg="#ffffff", font=("Arial", 9)).grid(row=0, column=1, sticky="w")
        self.gender_var = tk.StringVar(value="All")
        self.gender_select = ttk.Combobox(filter_panel, textvariable=self.gender_var, state="readonly")
        self.gender_select['values'] = ("All", "Male", "Female")
        self.gender_select.grid(row=1, column=1, padx=5, pady=5, sticky="ew")

        tk.Label(filter_panel, text="Grade Filter:", bg="#ffffff", font=("Arial", 9)).grid(row=0, column=2, sticky="w")
        self.house_var = tk.StringVar(value="All")
        self.house_select = ttk.Combobox(filter_panel, textvariable=self.house_var, state="readonly")
        self.house_select.grid(row=1, column=2, padx=5, pady=5, sticky="ew")

        tk.Label(filter_panel, text="Group Results By:", bg="#ffffff", font=("Arial", 9, "bold"), fg="#2980b9").grid(row=0, column=3, sticky="w")
        self.group_var = tk.StringVar(value="None (Individual List)")
        self.group_select = ttk.Combobox(filter_panel, textvariable=self.group_var, state="readonly")
        self.group_select['values'] = ("None (Individual List)", "House Code", "Grade", "Gender")
        self.group_select.grid(row=1, column=3, padx=5, pady=5, sticky="ew")

        self.tree = ttk.Treeview(self, show="headings", height=10)
        self.tree.pack(fill="both", expand=True)

        btn_frame = tk.Frame(self, bg="#ffffff")
        btn_frame.pack(fill="x", pady=(15, 0))
        tk.Button(btn_frame, text="🔍 Generate Custom Table", bg="#2980b9", fg="white", font=("Arial", 10, "bold"), command=self.run_report, padx=15, pady=6, cursor="hand2").pack(side="left", padx=5)
        tk.Button(btn_frame, text="💾 Export to CSV (Desktop)", bg="#27ae60", fg="white", font=("Arial", 10, "bold"), command=self.export_csv, padx=15, pady=6, cursor="hand2").pack(side="left", padx=5)

        self.current_headers, self.current_rows = [], []
        self.on_show()

    def on_show(self):
        conn = get_connection()
        cursor = conn.cursor()
        
        # Pull Houses
        cursor.execute("SELECT house_code FROM houses ORDER BY house_code ASC")
        depts = ["All"] + [row[0] for row in cursor.fetchall()]
        self.dept_select["values"] = depts
        self.dept_select.set("All")
        
        # Pull dynamic Grade Divisions
        cursor.execute("SELECT grade_name FROM grades ORDER BY grade_name ASC")
        g_divisions = ["All"] + [row[0] for row in cursor.fetchall()]
        self.house_select["values"] = g_divisions
        self.house_select.set("All")
        
        conn.close()
        self.run_report()

    def run_report(self):
        house_filter, gender, grade, group = self.dept_select.get(), self.gender_var.get(), self.house_select.get(), self.group_var.get()
        self.current_headers, self.current_rows = query_dynamic_report(house_filter, gender, grade, group)

        self.tree["columns"] = self.current_headers
        for c in self.current_headers:
            self.tree.heading(c, text=c, anchor="center")
            self.tree.column(c, anchor="center", width=110)

        for item in self.tree.get_children(): self.tree.delete(item)
        for r in self.current_rows:
            display_row = tuple(("--" if val is None else val) for val in r)
            self.tree.insert("", "end", values=display_row)

    def export_csv(self):
        if not self.current_rows: return
        success, filepath = export_report_to_csv(self.current_headers, self.current_rows)
        if success:
            messagebox.showinfo("Export Successful", f"Saved to Desktop:\n{filepath}")
        else:
            messagebox.showerror("Export Failed", filepath)
