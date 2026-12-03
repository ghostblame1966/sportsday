import tkinter as tk
from tkinter import messagebox, ttk
from src.models.match_model import get_events_list, add_points_to_athlete_and_house
from src.database.connection import get_connection

class ScorerInputFrame(tk.Frame):
    """UI module: Allows referees to log competition outcomes and add medals and points instantly."""
    def __init__(self, parent):
        super().__init__(parent, bg="#ffffff", padx=20, pady=20)
        
        tk.Label(
            self, text="✍️ Referee Quick Score Terminal", 
            font=("Arial", 14, "bold"), bg="#ffffff", fg="#2c3e50"
        ).pack(anchor="w", pady=(0, 15))
        
        workspace = tk.Frame(self, bg="#ffffff")
        workspace.pack(fill="both", expand=True)
        workspace.grid_columnconfigure(0, weight=1)
        workspace.grid_columnconfigure(1, weight=1)
        
        left_panel = tk.LabelFrame(workspace, text=" Step 1: Select Event & Athlete ", bg="#ffffff", font=("Arial", 10, "bold"), padx=15, pady=15)
        left_panel.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        
        tk.Label(left_panel, text="Choose Event:", bg="#ffffff", font=("Arial", 9, "bold")).pack(anchor="w", pady=2)
        self.event_combobox = ttk.Combobox(left_panel, state="readonly", font=("Arial", 9))
        self.event_combobox.pack(fill="x", pady=(0, 10))
        
        tk.Label(left_panel, text="Search Athlete (ID or Name):", bg="#ffffff", font=("Arial", 9, "bold")).pack(anchor="w", pady=2)
        self.athlete_search = tk.Entry(left_panel, font=("Arial", 10))
        self.athlete_search.pack(fill="x", pady=(0, 5))
        self.athlete_search.bind("<KeyRelease>", lambda e: self.search_athletes())
        
        self.athletes_listbox = tk.Listbox(left_panel, font=("Arial", 9), height=8)
        self.athletes_listbox.pack(fill="both", expand=True, pady=5)
        
        right_panel = tk.LabelFrame(workspace, text=" Step 2: Log Results ", bg="#ffffff", font=("Arial", 10, "bold"), padx=15, pady=15)
        right_panel.grid(row=0, column=1, sticky="nsew", padx=(10, 0))
        
        tk.Label(right_panel, text="Earned Score Points:", bg="#ffffff", font=("Arial", 9, "bold")).pack(anchor="w", pady=5)
        self.points_entry = tk.Entry(right_panel, font=("Arial", 12), justify="center", width=15)
        self.points_entry.pack(anchor="w", pady=(0, 15))
        self.points_entry.insert(0, "5")
        
        tk.Label(right_panel, text="Medal Earned (Optional):", bg="#ffffff", font=("Arial", 9, "bold")).pack(anchor="w", pady=5)
        self.medal_combobox = ttk.Combobox(right_panel, values=("None", "Gold", "Silver", "Bronze"), state="readonly", font=("Arial", 9))
        self.medal_combobox.set("None")
        self.medal_combobox.pack(fill="x", pady=(0, 20))
        
        tk.Button(
            right_panel, text="💾 Commit Score to Database", bg="#27ae60", fg="white", 
            font=("Arial", 10, "bold"), command=self.submit_score, padx=20, pady=10, cursor="hand2"
        ).pack(fill="x")
        
        self.on_show()
        
    def on_show(self):
        events = get_events_list()
        event_options = [f"{e[0]} | {e[1]} ({e[2]})" for e in events]
        self.event_combobox["values"] = event_options
        if event_options:
            self.event_combobox.set(event_options[0])
        self.search_athletes()
        
    def search_athletes(self):
        self.athletes_listbox.delete(0, tk.END)
        query = self.athlete_search.get().strip()
        
        conn = get_connection()
        cursor = conn.cursor()
        if query:
            val = f"%{query}%"
            cursor.execute("""
                SELECT record_no, student_id, english_name, house_code 
                FROM participants 
                WHERE student_id LIKE ? OR english_name LIKE ? OR chinese_name LIKE ?
                LIMIT 30
            """, (val, val, val))
        else:
            cursor.execute("SELECT record_no, student_id, english_name, house_code FROM participants LIMIT 30")
            
        self.athlete_records = cursor.fetchall()
        conn.close()
        
        for idx, row in enumerate(self.athlete_records):
            display_text = f"{row[1]} | {row[2] or 'No Name'} [{row[3] or 'No House'}]"
            self.athletes_listbox.insert(tk.END, display_text)
            
    def submit_score(self):
        selected_indices = self.athletes_listbox.curselection()
        if not selected_indices:
            messagebox.showwarning("Incomplete Form", "Please choose an athlete from the list first.")
            return
        
        athlete_idx = selected_indices[0]
        record_no = self.athlete_records[athlete_idx][0]
        athlete_id = self.athlete_records[athlete_idx][1]
        
        points_str = self.points_entry.get().strip()
        if not points_str:
            messagebox.showerror("Error", "Please input points earned.")
            return
            
        try:
            points = int(points_str)
        except ValueError:
            messagebox.showerror("Error", "Points must be a valid integer.")
            return
            
        medal = self.medal_combobox.get()
        medal_val = None if medal == "None" else medal
        
        success = add_points_to_athlete_and_house(record_no, points, medal_val)
        if success:
            messagebox.showinfo("Success", f"Recorded {points} pts and {medal} medal to Student ID: {athlete_id}!")
            self.points_entry.delete(0, tk.END)
            self.points_entry.insert(0, "5")
            self.medal_combobox.set("None")
            self.athlete_search.delete(0, tk.END)
            self.search_athletes()
            self.master.master.update_banner()
        else:
            messagebox.showerror("Database Error", "Failed to commit points.")
