import tkinter as tk
from tkinter import ttk
from src.models.match_model import get_house_standings

class ScoreboardFrame(tk.Frame):
    """UI module: Displays live sports meet leadership stats and House medal tallies."""
    def __init__(self, parent):
        super().__init__(parent, bg="#ffffff", padx=20, pady=20)
        
        tk.Label(
            self, text="🏆 Live House Standings & Scoreboard", 
            font=("Arial", 14, "bold"), bg="#ffffff", fg="#2c3e50"
        ).pack(anchor="w", pady=(0, 20))
        
        columns = ("rank", "house_code", "house_name", "gold", "silver", "bronze", "points")
        self.tree = ttk.Treeview(self, columns=columns, show="headings", height=10)
        
        self.tree.heading("rank", text="Rank")
        self.tree.heading("house_code", text="House Code")
        self.tree.heading("house_name", text="House Name")
        self.tree.heading("gold", text="🥇 Gold")
        self.tree.heading("silver", text="🥈 Silver")
        self.tree.heading("bronze", text="🥉 Bronze")
        self.tree.heading("points", text="🔥 Total Points")
        
        self.tree.column("rank", width=60, anchor="center")
        self.tree.column("house_code", width=100, anchor="center")
        self.tree.column("house_name", width=180, anchor="w")
        self.tree.column("gold", width=100, anchor="center")
        self.tree.column("silver", width=100, anchor="center")
        self.tree.column("bronze", width=100, anchor="center")
        self.tree.column("points", width=120, anchor="center")
        
        self.tree.pack(fill="both", expand=True)
        
        tk.Button(
            self, text="🔄 Refresh Standings", bg="#2980b9", fg="white", 
            font=("Arial", 10, "bold"), command=self.on_show, padx=15, pady=8, cursor="hand2"
        ).pack(anchor="w", pady=(15, 0))
        
        self.on_show()
        
    def on_show(self):
        for item in self.tree.get_children():
            self.tree.delete(item)
            
        standings = get_house_standings()
        for rank, row in enumerate(standings, start=1):
            self.tree.insert("", "end", values=(
                rank, row[0], row[1], row[2], row[3], row[4], row[5]
            ))
