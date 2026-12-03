import sqlite3
import tkinter as tk
from tkinter import messagebox, ttk


# --- 1. DATABASE INITIALIZATION ---
def init_db():
    """Ensures the SQLite database and participants table exist."""
    conn = sqlite3.connect("sportsday.db")
    cursor = conn.cursor()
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
    conn.commit()
    conn.close()


# --- 2. REGISTRATION GUI APPLICATION ---
class RegistrationApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("College Sportsday - Athlete Registration")
        self.geometry("850x600")
        self.configure(bg="#f5f6fa")

        # Configure main window grid
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        # Header Banner
        header = tk.Label(
            self, 
            text="✍️ NEW ATHLETE REGISTRATION CONSOLE", 
            font=("Arial", 16, "bold"), 
            bg="#2c3e50", 
            fg="white", 
            pady=15
        )
        header.grid(row=0, column=0, sticky="nsew")

        # Main Layout Container
        container = tk.Frame(self, bg="#f5f6fa", padx=20, pady=15)
        container.grid(row=1, column=0, sticky="nsew")
        container.grid_columnconfigure(0, weight=1)
        container.grid_rowconfigure(1, weight=1) # Let table frame expand

        # Setup sub-panels
        self.setup_form_panel(container)
        self.setup_list_panel(container)

        # Populate the table with existing data
        self.refresh_student_list()

    def setup_form_panel(self, parent):
        """Creates the registration form inputs."""
        form_frame = tk.LabelFrame(
            parent, 
            text=" Add New Competitor ", 
            font=("Arial", 11, "bold"), 
            bg="#ffffff", 
            padx=15, 
            pady=15,
            fg="#2c3e50"
        )
        form_frame.grid(row=0, column=0, sticky="ew", pady=(0, 15))
        
        # Configure columns inside form frame
        for i in range(4):
            form_frame.grid_columnconfigure(i, weight=1)

        # Field 1: Full Name
        tk.Label(form_frame, text="Full Name *", bg="#ffffff", font=("Arial", 10, "bold")).grid(row=0, column=0, sticky="w", padx=5)
        self.name_entry = tk.Entry(form_frame, font=("Arial", 10))
        self.name_entry.grid(row=1, column=0, padx=5, pady=5, sticky="ew")

        # Field 2: Department Dropdown
        tk.Label(form_frame, text="Department", bg="#ffffff", font=("Arial", 10, "bold")).grid(row=0, column=1, sticky="w", padx=5)
        self.dept_var = tk.StringVar(value="Computer Science")
        self.dept_select = ttk.Combobox(form_frame, textvariable=self.dept_var, state="readonly")
        self.dept_select['values'] = ("Computer Science", "Mechanical Engineering", "Business Administration", "Electrical Engineering")
        self.dept_select.grid(row=1, column=1, padx=5, pady=5, sticky="ew")

        # Field 3: Gender Dropdown
        tk.Label(form_frame, text="Gender", bg="#ffffff", font=("Arial", 10, "bold")).grid(row=0, column=2, sticky="w", padx=5)
        self.gender_var = tk.StringVar(value="Male")
        self.gender_select = ttk.Combobox(form_frame, textvariable=self.gender_var, state="readonly")
        self.gender_select['values'] = ("Male", "Female")
        self.gender_select.grid(row=1, column=2, padx=5, pady=5, sticky="ew")

        # Field 4: House Color Dropdown
        tk.Label(form_frame, text="House Color", bg="#ffffff", font=("Arial", 10, "bold")).grid(row=0, column=3, sticky="w", padx=5)
        self.house_var = tk.StringVar(value="Red")
        self.house_select = ttk.Combobox(form_frame, textvariable=self.house_var, state="readonly")
        self.house_select['values'] = ("Red", "Blue", "Green", "Yellow")
        self.house_select.grid(row=1, column=3, padx=5, pady=5, sticky="ew")

        # Field 5: Academic Year (Row 2)
        tk.Label(form_frame, text="Academic Year", bg="#ffffff", font=("Arial", 10, "bold")).grid(row=2, column=0, sticky="w", padx=5, pady=(10, 0))
        self.year_var = tk.StringVar(value="1")
        self.year_select = ttk.Combobox(form_frame, textvariable=self.year_var, state="readonly")
        self.year_select['values'] = ("1", "2", "3", "4")
        self.year_select.grid(row=3, column=0, padx=5, pady=5, sticky="ew")

        # Submission Button (Row 3 spanning multiple columns)
        btn_submit = tk.Button(
            form_frame, 
            text="💾 Register Competitor", 
            command=self.save_participant,
            bg="#2ecc71", 
            fg="white", 
            font=("Arial", 11, "bold"), 
            padx=20, 
            pady=8,
            cursor="hand2"
        )
        btn_submit.grid(row=3, column=2, columnspan=2, padx=5, pady=5, sticky="ew")

    def setup_list_panel(self, parent):
        """Creates the viewport table at the bottom to view recently added entries."""
        list_frame = tk.LabelFrame(
            parent, 
            text=" Currently Registered Athletes ", 
            font=("Arial", 11, "bold"), 
            bg="#ffffff", 
            padx=10, 
            pady=10,
            fg="#2c3e50"
        )
        list_frame.grid(row=1, column=0, sticky="nsew")
        list_frame.grid_columnconfigure(0, weight=1)
        list_frame.grid_rowconfigure(0, weight=1)

        # Datagrid setup
        columns = ("id", "name", "dept", "gender", "house", "year", "points")
        self.tree = ttk.Treeview(list_frame, columns=columns, show="headings", height=10)
        
        # Grid Headers
        self.tree.heading("id", text="ID")
        self.tree.heading("name", text="Full Name")
        self.tree.heading("dept", text="Department")
        self.tree.heading("gender", text="Gender")
        self.tree.heading("house", text="House")
        self.tree.heading("year", text="Year")
        self.tree.heading("points", text="Points")

        # Column Layout Widths
        self.tree.column("id", width=50, anchor="center")
        self.tree.column("name", width=180, anchor="w")
        self.tree.column("dept", width=180, anchor="center")
        self.tree.column("gender", width=100, anchor="center")
        self.tree.column("house", width=100, anchor="center")
        self.tree.column("year", width=70, anchor="center")
        self.tree.column("points", width=70, anchor="center")

        # Add vertical scrollbar
        scrollbar = ttk.Scrollbar(list_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        
        self.tree.grid(row=0, column=0, sticky="nsew")
        scrollbar.grid(row=0, column=1, sticky="ns")

        # Utility Buttons panel for list management
        action_panel = tk.Frame(list_frame, bg="#ffffff", pady=10)
        action_panel.grid(row=1, column=0, columnspan=2, sticky="ew")

        btn_delete = tk.Button(
            action_panel,
            text="❌ Delete Selected Entry",
            command=self.delete_selected,
            bg="#e74c3c",
            fg="white",
            font=("Arial", 9, "bold"),
            padx=10,
            pady=5
        )
        btn_delete.pack(side="left", padx=5)

    def save_participant(self):
        """Validates inputs and writes a new participant row into SQLite."""
        name = self.name_entry.get().strip()
        dept = self.dept_var.get()
        gender = self.gender_var.get()
        house = self.house_var.get()
        year = int(self.year_var.get())

        # Validation Check
        if not name:
            messagebox.showerror("Validation Error", "Athlete's Name field cannot be left blank!")
            return

        try:
            conn = sqlite3.connect("sportsday.db")
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO participants (name, department, gender, house_color, academic_year, points_earned)
                VALUES (?, ?, ?, ?, ?, 0)
            """, (name, dept, gender, house, year))
            conn.commit()
            conn.close()

            # Success Feedback
            messagebox.showinfo("Success", f"'{name}' successfully registered for Sportsday!")
            
            # Reset form inputs
            self.name_entry.delete(0, tk.END)
            self.dept_var.set("Computer Science")
            self.gender_var.set("Male")
            self.house_var.set("Red")
            self.year_var.set("1")

            # Update Table Viewport
            self.refresh_student_list()

        except Exception as e:
            messagebox.showerror("Database Error", f"Failed to save student details.\nError: {str(e)}")

    def refresh_student_list(self):
        """Reads database records and redraws the datagrid rows."""
        # Clear existing rows
        for item in self.tree.get_children():
            self.tree.delete(item)

        try:
            conn = sqlite3.connect("sportsday.db")
            cursor = conn.cursor()
            cursor.execute("SELECT id, name, department, gender, house_color, academic_year, points_earned FROM participants ORDER BY id DESC")
            rows = cursor.fetchall()
            conn.close()

            for row in rows:
                self.tree.insert("", "end", values=row)
        except Exception as e:
            print("Error reloading list:", e)

    def delete_selected(self):
        """Removes the selected student from the database entirely."""
        selected_item = self.tree.selection()
        if not selected_item:
            messagebox.showwarning("Selection Missing", "Please select an athlete from the list below to delete!")
            return

        student_values = self.tree.item(selected_item[0])["values"]
        student_id = student_values[0]
        student_name = student_values[1]

        # Double check confirmation
        confirm = messagebox.askyesno(
            "Confirm Delete", 
            f"Are you sure you want to completely remove '{student_name}' from the sportsday database?"
        )
        
        if confirm:
            try:
                conn = sqlite3.connect("sportsday.db")
                cursor = conn.cursor()
                cursor.execute("DELETE FROM participants WHERE id = ?", (student_id,))
                conn.commit()
                conn.close()

                messagebox.showinfo("Deleted", f"'{student_name}' was removed successfully.")
                self.refresh_student_list()
            except Exception as e:
                messagebox.showerror("Database Error", f"Could not complete deletion.\nError: {str(e)}")


# --- 3. RUNTIME ---
if __name__ == "__main__":
    init_db()
    app = RegistrationApp()
    app.mainloop()
