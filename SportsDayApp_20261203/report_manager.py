import csv
from datetime import datetime
import os
import sqlite3
import tkinter as tk
from tkinter import filedialog, messagebox, ttk


# --- 1. DATABASE & MOCK DATA INITIALIZATION ---
def init_database_with_factors():
    """Initializes local SQLite DB with detailed student participant factors."""
    conn = sqlite3.connect("sportsday.db")
    cursor = conn.cursor()
    
    # Create a detailed participants table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS participants (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            department TEXT NOT NULL,
            gender TEXT NOT NULL,
            house_color TEXT NOT NULL,
            academic_year INTEGER NOT NULL,
            points_earned INTEGER DEFAULT 0
        )
    """)
    
    # Check if table has data; if not, populate with realistic mock records
    cursor.execute("SELECT COUNT(*) FROM participants")
    if cursor.fetchone()[0] == 0:
        mock_students = [
            ("Alice Smith", "Computer Science", "Female", "Red", 1, 10),
            ("Bob Jones", "Mechanical Engineering", "Male", "Blue", 2, 5),
            ("Charlie Brown", "Business Administration", "Male", "Green", 3, 8),
            ("Diana Prince", "Computer Science", "Female", "Red", 4, 15),
            ("Ethan Hunt", "Electrical Engineering", "Male", "Yellow", 2, 3),
            ("Fiona Gallagher", "Business Administration", "Female", "Blue", 1, 12),
            ("George Clark", "Mechanical Engineering", "Male", "Green", 3, 0),
            ("Hannah Abbott", "Electrical Engineering", "Female", "Yellow", 4, 7),
        ]
        cursor.executemany("""
            INSERT INTO participants (name, department, gender, house_color, academic_year, points_earned)
            VALUES (?, ?, ?, ?, ?, ?)
        """, mock_students)
        conn.commit()
    conn.close()


# --- 2. REPORT MANAGER GUI APPLICATION ---
class ReportManagerApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("College Sportsday - Management Reporting Tool")
        self.geometry("900x600")
        self.configure(bg="#f5f6fa")
        
        # Grid weight configuration
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)
        
        # Header Banner
        header = tk.Label(
            self, 
            text="📊 SPORTSDAY DYNAMIC REPORT GENERATOR", 
            font=("Arial", 16, "bold"), 
            bg="#2c3e50", 
            fg="white", 
            pady=15
        )
        header.grid(row=0, column=0, sticky="nsew")
        
        # Main Work Area
        work_area = tk.Frame(self, bg="#f5f6fa", padx=20, pady=15)
        work_area.grid(row=1, column=0, sticky="nsew")
        work_area.grid_columnconfigure(0, weight=1)
        work_area.grid_rowconfigure(2, weight=1)
        
        # Store current query results in memory for CSV exporting
        self.current_report_data = []
        self.current_headers = []

        # Setup sub-components
        self.setup_filter_panel(work_area)
        self.setup_table_panel(work_area)
        
        # Run initial un-filtered query to show all students
        self.generate_report()

    def setup_filter_panel(self, parent):
        """Creates the dropdown selectors for filtering by candidate factors."""
        filter_frame = tk.LabelFrame(
            parent, 
            text=" Select Candidate Factors (Filters) ", 
            font=("Arial", 11, "bold"), 
            bg="#ffffff", 
            padx=15, 
            pady=10,
            fg="#2c3e50"
        )
        filter_frame.grid(row=0, column=0, sticky="ew", pady=(0, 15))
        
        # Configure columns inside filter frame
        for i in range(4):
            filter_frame.grid_columnconfigure(i, weight=1)

        # Dropdown 1: Department
        tk.Label(filter_frame, text="Department:", bg="#ffffff", font=("Arial", 10)).grid(row=0, column=0, sticky="w")
        self.dept_var = tk.StringVar(value="All")
        self.dept_select = ttk.Combobox(filter_frame, textvariable=self.dept_var, state="readonly")
        self.dept_select['values'] = ("All", "Computer Science", "Mechanical Engineering", "Business Administration", "Electrical Engineering")
        self.dept_select.grid(row=1, column=0, padx=5, pady=5, sticky="ew")

        # Dropdown 2: Gender
        tk.Label(filter_frame, text="Gender:", bg="#ffffff", font=("Arial", 10)).grid(row=0, column=1, sticky="w")
        self.gender_var = tk.StringVar(value="All")
        self.gender_select = ttk.Combobox(filter_frame, textvariable=self.gender_var, state="readonly")
        self.gender_select['values'] = ("All", "Male", "Female")
        self.gender_select.grid(row=1, column=1, padx=5, pady=5, sticky="ew")

        # Dropdown 3: House Color
        tk.Label(filter_frame, text="House Color:", bg="#ffffff", font=("Arial", 10)).grid(row=0, column=2, sticky="w")
        self.house_var = tk.StringVar(value="All")
        self.house_select = ttk.Combobox(filter_frame, textvariable=self.house_var, state="readonly")
        self.house_select['values'] = ("All", "Red", "Blue", "Green", "Yellow")
        self.house_select.grid(row=1, column=2, padx=5, pady=5, sticky="ew")

        # Dropdown 4: Aggregation / Grouping Option
        tk.Label(filter_frame, text="Group Results By:", bg="#ffffff", font=("Arial", 10, "bold"), fg="#2980b9").grid(row=0, column=3, sticky="w")
        self.group_var = tk.StringVar(value="None (Individual List)")
        self.group_select = ttk.Combobox(filter_frame, textvariable=self.group_var, state="readonly")
        self.group_select['values'] = ("None (Individual List)", "Department", "House Color", "Gender")
        self.group_select.grid(row=1, column=3, padx=5, pady=5, sticky="ew")

        # Action Buttons Panel
        btn_frame = tk.Frame(parent, bg="#f5f6fa")
        btn_frame.grid(row=1, column=0, sticky="ew", pady=(0, 10))
        
        btn_generate = tk.Button(
            btn_frame, 
            text="🔍 Generate Report Table", 
            command=self.generate_report,
            bg="#2980b9", 
            fg="white", 
            font=("Arial", 10, "bold"), 
            padx=15, 
            pady=6
        )
        btn_generate.pack(side="left", padx=5)

        btn_export = tk.Button(
            btn_frame, 
            text="💾 Export Report to Desktop (CSV)", 
            command=self.export_to_csv,
            bg="#27ae60", 
            fg="white", 
            font=("Arial", 10, "bold"), 
            padx=15, 
            pady=6
        )
        btn_export.pack(side="left", padx=5)

    def setup_table_panel(self, parent):
        """Builds the table viewport to render dynamic column layouts."""
        table_frame = tk.Frame(parent, bg="#ffffff")
        table_frame.grid(row=2, column=0, sticky="nsew")
        table_frame.grid_columnconfigure(0, weight=1)
        table_frame.grid_rowconfigure(0, weight=1)

        # Setup standard Treeview without fixed headers (dynamic)
        self.tree = ttk.Treeview(table_frame, show="headings", selectmode="browse")
        
        # Add scrollbars
        scrollbar = ttk.Scrollbar(table_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        
        self.tree.grid(row=0, column=0, sticky="nsew")
        scrollbar.grid(row=0, column=1, sticky="ns")

    def generate_report(self):
        """Reads user inputs, constructs a dynamic SQL query, and populates the table."""
        dept = self.dept_var.get()
        gender = self.gender_var.get()
        house = self.house_var.get()
        group_by = self.group_var.get()

        conn = sqlite3.connect("sportsday.db")
        cursor = conn.cursor()

        # Check if we need aggregated summaries or individual breakdowns
        if group_by == "None (Individual List)":
            self.current_headers = ("ID", "Name", "Department", "Gender", "House", "Year", "Points")
            query = """
                SELECT id, name, department, gender, house_color, academic_year, points_earned 
                FROM participants 
                WHERE 1=1
            """
            params = []
            if dept != "All":
                query += " AND department = ?"
                params.append(dept)
            if gender != "All":
                query += " AND gender = ?"
                params.append(gender)
            if house != "All":
                query += " AND house_color = ?"
                params.append(house)
            query += " ORDER BY points_earned DESC"
            
        else:
            # We are grouping/aggregating data
            col_mapping = {
                "Department": ("department", "Department Group"),
                "House Color": ("house_color", "House Group"),
                "Gender": ("gender", "Gender Group")
            }
            db_column, display_header = col_mapping[group_by]
            
            self.current_headers = (display_header, "Total Participants", "Total Score Points", "Average Points")
            query = f"""
                SELECT {db_column}, COUNT(id), SUM(points_earned), ROUND(AVG(points_earned), 1)
                FROM participants
                WHERE 1=1
            """
            params = []
            if dept != "All":
                query += " AND department = ?"
                params.append(dept)
            if gender != "All":
                query += " AND gender = ?"
                params.append(gender)
            if house != "All":
                query += " AND house_color = ?"
                params.append(house)
                
            query += f" GROUP BY {db_column} ORDER BY SUM(points_earned) DESC"

        cursor.execute(query, params)
        self.current_report_data = cursor.fetchall()
        conn.close()

        # Update Treeview headers & data
        self.update_tree_layout()

    def update_tree_layout(self):
        """Cleans table columns and repopulates data safely."""
        # Reset columns
        self.tree["columns"] = self.current_headers
        for col in self.current_headers:
            self.tree.heading(col, text=col, anchor="center")
            self.tree.column(col, anchor="center", width=120)

        # Clear existing rows
        for item in self.tree.get_children():
            self.tree.delete(item)

        # Insert new records
        for row in self.current_report_data:
            self.tree.insert("", "end", values=row)

    def export_to_csv(self):
        """Saves current memory query into a CSV file directly to user's local Desktop."""
        if not self.current_report_data:
            messagebox.showwarning("No Data", "There is no data available to export.")
            return

        try:
            # Locate the system desktop folder safely
            desktop_path = os.path.join(os.path.expanduser("~"), "Desktop")
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"Sportsday_Report_{timestamp}.csv"
            full_path = os.path.join(desktop_path, filename)

            # Write values to a CSV file
            with open(full_path, mode="w", newline="", encoding="utf-8") as file:
                writer = csv.writer(file)
                writer.writerow(self.current_headers)  # Header row
                writer.writerows(self.current_report_data)  # Content rows

            messagebox.showinfo(
                "Export Successful", 
                f"Your customized report was generated successfully!\n\nSaved to Desktop as:\n{filename}"
            )
        except Exception as e:
            messagebox.showerror("Export Failed", f"Could not export CSV file.\nError details: {str(e)}")


# --- 3. RUNTIME ---
if __name__ == "__main__":
    init_database_with_factors()
    app = ReportManagerApp()
    app.mainloop()
