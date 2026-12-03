import tkinter as tk
from tkinter import messagebox, ttk
import sqlite3
from src.database.connection import get_connection

class HouseFrame(tk.Frame):
    def __init__(self, parent):
        super().__init__(parent, bg="#ffffff", padx=20, pady=20)
        tk.Label(self, text="🏢 Manage Sports Houses", font=("Arial", 14, "bold"), bg="#ffffff", fg="#2c3e50").pack(anchor="w", pady=(0, 20))
        
        workspace = tk.Frame(self, bg="#ffffff")
        workspace.pack(fill="both", expand=True)
        workspace.columnconfigure(0, weight=1)

        dept_panel = tk.LabelFrame(workspace, text=" Add New House Grouping ", font=("Arial", 11, "bold"), bg="#ffffff", fg="#2c3e50", padx=15, pady=15)
        dept_panel.grid(row=0, column=0, sticky="nsew")
        dept_panel.columnconfigure(0, weight=1)

        dept_input = tk.Frame(dept_panel, bg="#ffffff")
        dept_input.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        
        tk.Label(dept_input, text="Code (e.g. GG):", bg="#ffffff", font=("Arial", 9, "bold")).pack(side="left")
        self.code_entry = tk.Entry(dept_input, width=8, font=("Arial", 10))
        self.code_entry.pack(side="left", padx=5)

        tk.Label(dept_input, text="House Name:", bg="#ffffff", font=("Arial", 9, "bold")).pack(side="left", padx=(10, 0))
        self.dept_entry = tk.Entry(dept_input, font=("Arial", 10))
        self.dept_entry.pack(side="left", fill="x", expand=True, padx=5)
        
        tk.Button(dept_input, text="➕ Add House", bg="#2980b9", fg="white", font=("Arial", 9, "bold"), command=self.add_house, cursor="hand2").pack(side="right")

        self.dept_tree = ttk.Treeview(dept_panel, columns=("code", "name"), show="headings", height=10)
        self.dept_tree.heading("code", text="House Code")
        self.dept_tree.heading("name", text="House Name")
        self.dept_tree.column("code", width=120, anchor="center")
        self.dept_tree.column("name", width=350)
        self.dept_tree.grid(row=1, column=0, sticky="nsew", pady=(0, 10))
        
        tk.Button(dept_panel, text="❌ Delete Selected House", bg="#e74c3c", fg="white", font=("Arial", 9, "bold"), command=self.delete_house, cursor="hand2").grid(row=2, column=0, sticky="sw")

        self.on_show()
        
    def on_show(self):
        self.load_houses()

    def load_houses(self):
        for item in self.dept_tree.get_children():
            self.dept_tree.delete(item)
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT house_code, house_name FROM houses ORDER BY house_code ASC")
        for row in cursor.fetchall():
            self.dept_tree.insert("", "end", values=row)
        conn.close()

    def add_house(self):
        code = self.code_entry.get().strip().upper()
        name = self.dept_entry.get().strip()
        if not code or not name: 
            messagebox.showerror("Error", "Both House Code and Name are required.")
            return
        try:
            conn = get_connection()
            cursor = conn.cursor()
            cursor.execute("INSERT INTO houses (house_code, house_name) VALUES (?, ?)", (code, name))
            cursor.execute("INSERT OR IGNORE INTO house_standings (house_code) VALUES (?)", (code,))
            conn.commit()
            conn.close()
            
            self.code_entry.delete(0, tk.END)
            self.dept_entry.delete(0, tk.END)
            self.load_houses()
            messagebox.showinfo("Success", f"House '{name}' ({code}) registered!")
        except sqlite3.IntegrityError:
            messagebox.showerror("Error", "House Code or Name already exists.")

    def delete_house(self):
        selected = self.dept_tree.selection()
        if not selected: return
        code = self.dept_tree.item(selected[0])["values"][0]
        if messagebox.askyesno("Confirm Delete", f"Remove house '{code}'? Students linked to this house will lose house tags."):
            conn = get_connection()
            cursor = conn.cursor()
            cursor.execute("DELETE FROM houses WHERE house_code = ?", (code,))
            conn.commit()
            conn.close()
            self.load_houses()
