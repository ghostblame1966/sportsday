import sqlite3
import tkinter as tk
from tkinter import messagebox, ttk


# --- DATABASE LAYER ---
def init_database():
    """Creates a local SQLite file and sets up tables if they do not exist."""
    conn = sqlite3.connect("sportsday.db")
    cursor = conn.cursor()
    
    # Create the standings/points table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS department_standings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            department TEXT UNIQUE NOT NULL,
            gold_medals INTEGER DEFAULT 0,
            silver_medals INTEGER DEFAULT 0,
            bronze_medals INTEGER DEFAULT 0,
            total_points INTEGER DEFAULT 0
        )
    """)
    
    # Populate initial dummy data if table is brand new
    cursor.execute("SELECT COUNT(*) FROM department_standings")
    if cursor.fetchone()[0] == 0:
        departments = [
            ("Computer Science", 3, 1, 2, 13), # 3pt Gold, 2pt Silver, 1pt Bronze
            ("Mechanical Engineering", 1, 3, 1, 10),
            ("Business Administration", 2, 0, 3, 9),
            ("Electrical Engineering", 0, 2, 2, 6)
        ]
        cursor.executemany("""
            INSERT INTO department_standings (department, gold_medals, silver_medals, bronze_medals, total_points)
            VALUES (?, ?, ?, ?, ?)
        """, departments)
        conn.commit()
    conn.close()


# --- DESKTOP GUI LAYER ---
class SportsdayApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("College Sportsday Manager - Local Console")
        self.geometry("750x450")
        
        # Configure Grid
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)
        
        # Title Header Banner
        header = tk.Label(
            self, 
            text="🏆 COLLEGE SPORTSDAY MANAGEMENT SYSTEM (OFFLINE)", 
            font=("Arial", 16, "bold"), 
            bg="#2c3e50", 
            fg="white", 
            pady=15
        )
        header.grid(row=0, column=0, sticky="nsew")
        
        # Main Layout Frame
        self.main_frame = tk.Frame(self, padx=20, pady=20)
        self.main_frame.grid(row=1, column=0, sticky="nsew")
        
        # Draw Table View
        self.setup_table_ui()
        self.refresh_table_data()
        
        # Draw Action Button panel at the bottom
        self.setup_control_panel()

    def setup_table_ui(self):
        """Builds a beautiful datagrid table using Treeview."""
        columns = ("dept", "gold", "silver", "bronze", "points")
        self.tree = ttk.Treeview(self.main_frame, columns=columns, show="headings", height=8)
        
        self.tree.heading("dept", text="College Department")
        self.tree.heading("gold", text="🥇 Gold Medals")
        self.tree.heading("silver", text="🥈 Silver Medals")
        self.tree.heading("bronze", text="🥉 Bronze Medals")
        self.tree.heading("points", text="Total Score Points")
        
        # Center column alignments
        for col in columns:
            self.tree.column(col, anchor="center")
            
        self.tree.pack(fill="both", expand=True)

    def refresh_table_data(self):
        """Queries the local SQLite file and redraws the grid rows."""
        # Clear existing rows
        for item in self.tree.get_children():
            self.tree.delete(item)
            
        # Read from database
        conn = sqlite3.connect("sportsday.db")
        cursor = conn.cursor()
        cursor.execute("SELECT department, gold_medals, silver_medals, bronze_medals, total_points FROM department_standings ORDER BY total_points DESC")
        rows = cursor.fetchall()
        
        for row in rows:
            self.tree.insert("", "end", values=row)
        conn.close()

    def setup_control_panel(self):
        """Creates buttons to add scores dynamically."""
        panel = tk.Frame(self.main_frame, pady=15)
        panel.pack(fill="x")
        
        btn_add_gold = tk.Button(
            panel, 
            text="+ Award Gold (3 pts)", 
            command=lambda: self.award_medal("gold_medals", 3),
            bg="#f1c40f", 
            fg="black", 
            padx=10, 
            pady=5,
            font=("Arial", 10, "bold")
        )
        btn_add_gold.pack(side="left", padx=5)

        btn_add_silver = tk.Button(
            panel, 
            text="+ Award Silver (2 pts)", 
            command=lambda: self.award_medal("silver_medals", 2),
            bg="#bdc3c7", 
            fg="black", 
            padx=10, 
            pady=5,
            font=("Arial", 10, "bold")
        )
        btn_add_silver.pack(side="left", padx=5)

        btn_refresh = tk.Button(
            panel, 
            text="🔄 Refresh Grid", 
            command=self.refresh_table_data,
            padx=10, 
            pady=5
        )
        btn_refresh.pack(side="right", padx=5)

    def award_medal(self, medal_column, points_value):
        """Adds a medal and updates the total points of the selected department."""
        selected_item = self.tree.selection()
        if not selected_item:
            messagebox.showwarning("Selection Missing", "Please click on a department in the table first!")
            return
            
        dept_name = self.tree.item(selected_item[0])["values"][0]
        
        conn = sqlite3.connect("sportsday.db")
        cursor = conn.cursor()
        # Update specific medal tally and total points securely
        cursor.execute(f"""
            UPDATE department_standings 
            SET {medal_column} = {medal_column} + 1,
                total_points = total_points + ?
            WHERE department = ?
        """, (points_value, dept_name))
        conn.commit()
        conn.close()
        
        # Instantly update dashboard UI
        self.refresh_table_data()
        messagebox.showinfo("Success", f"Awarded medal to {dept_name} successfully!")


# --- APP STARTUP ---
if __name__ == "__main__":
    init_database()
    app = SportsdayApp()
    app.mainloop()
