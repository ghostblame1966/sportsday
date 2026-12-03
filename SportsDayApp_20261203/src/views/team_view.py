import tkinter as tk
from tkinter import messagebox, ttk
import sqlite3
from src.database.connection import get_connection


class TeamManagementFrame(tk.Frame):
    def __init__(self, parent):
        super().__init__(parent, bg="#ffffff", padx=20, pady=20)
        tk.Label(self, text="👥 Team & Cooperative Group Manager", font=("Arial", 14, "bold"), bg="#ffffff", fg="#2c3e50").pack(anchor="w", pady=(0, 15))

        workspace = tk.Frame(self, bg="#ffffff")
        workspace.pack(fill="both", expand=True)
        workspace.grid_columnconfigure(0, weight=1)
        workspace.grid_columnconfigure(1, weight=1)

        # Left Panel: Team Profiles
        left_panel = tk.LabelFrame(workspace, text=" Step 1: Manage Group Profiles ", bg="#ffffff", font=("Arial", 10, "bold"), padx=10, pady=10)
        left_panel.grid(row=0, column=0, sticky="nsew", padx=(0, 10))

        tk.Label(left_panel, text="Group/Team Name:", bg="#ffffff", font=("Arial", 9, "bold")).pack(anchor="w", pady=(5, 0))
        self.team_name_entry = tk.Entry(left_panel)
        self.team_name_entry.pack(fill="x", pady=5)

        tk.Label(left_panel, text="Associate to Event:", bg="#ffffff", font=("Arial", 9, "bold")).pack(anchor="w", pady=(5, 0))
        self.event_select = ttk.Combobox(left_panel, state="readonly")
        self.event_select.pack(fill="x", pady=5)

        tk.Button(left_panel, text="➕ Create Group Profile", bg="#2980b9", fg="white", font=("Arial", 9, "bold"), command=self.create_group, pady=5, cursor="hand2").pack(fill="x", pady=5)

        self.teams_tree = ttk.Treeview(left_panel, columns=("id", "name", "event"), show="headings", height=8)
        self.teams_tree.heading("id", text="ID")
        self.teams_tree.heading("name", text="Group Name")
        self.teams_tree.heading("event", text="Target Event")
        self.teams_tree.column("id", width=50, anchor="center")
        self.teams_tree.pack(fill="both", expand=True, pady=5)
        self.teams_tree.bind("<<TreeviewSelect>>", self.load_group_members)

        tk.Button(left_panel, text="❌ Delete Group Profile", bg="#e74c3c", fg="white", font=("Arial", 9, "bold"), command=self.delete_group_profile, pady=5, cursor="hand2").pack(fill="x", pady=(5, 0))

        # Right Panel: Assign Athletes & Manage Members
        right_panel = tk.LabelFrame(workspace, text=" Step 2: Assign & Edit Competitors ", bg="#ffffff", font=("Arial", 10, "bold"), padx=10, pady=10)
        right_panel.grid(row=0, column=1, sticky="nsew", padx=(10, 0))

        tk.Label(right_panel, text="Select Athlete to Add:", bg="#ffffff", font=("Arial", 9, "bold")).pack(anchor="w", pady=(5, 0))
        self.athlete_select = ttk.Combobox(right_panel, state="readonly")
        self.athlete_select.pack(fill="x", pady=5)

        tk.Button(right_panel, text="📥 Assign to Group Roster", bg="#27ae60", fg="white", font=("Arial", 9, "bold"), command=self.assign_to_group, pady=5, cursor="hand2").pack(fill="x", pady=5)

        self.members_tree = ttk.Treeview(right_panel, columns=("record_no", "name", "house"), show="headings", height=8)
        self.members_tree.heading("record_no", text="Record No")
        self.members_tree.heading("name", text="Member Name")
        self.members_tree.heading("house", text="House")
        self.members_tree.column("record_no", width=80, anchor="center")
        self.members_tree.pack(fill="both", expand=True, pady=5)

        tk.Button(right_panel, text="❌ Remove Selected Member", bg="#d35400", fg="white", font=("Arial", 9, "bold"), command=self.remove_member, pady=5, cursor="hand2").pack(fill="x", pady=(5, 0))

        self.on_show()

    def on_show(self):
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute("SELECT id, event_name, event_code FROM events")
        events = [f"{row[0]} | {row[1]} - {row[2]}" for row in cursor.fetchall()]
        self.event_select["values"] = events
        if events:
            self.event_select.set(events[0])

        cursor.execute("SELECT record_no, english_name, class_name FROM participants")
        athletes = [f"{row[0]} | {row[1]} ({row[2]})" for row in cursor.fetchall()]
        self.athlete_select["values"] = athletes
        if athletes:
            self.athlete_select.set(athletes[0])

        conn.close()
        self.load_teams_grid()

    def load_teams_grid(self):
        for item in self.teams_tree.get_children():
            self.teams_tree.delete(item)
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            SELECT t.id, t.team_name, e.event_name
            FROM teams t
            JOIN events e ON t.event_id = e.id
            ORDER BY t.id DESC
        """)
        for row in cursor.fetchall():
            self.teams_tree.insert("", "end", values=row)
        conn.close()

    def create_group(self):
        """Creates team/group record for a specific event with a save confirmation."""
        team_name, event_raw = self.team_name_entry.get().strip(), self.event_select.get()
        if not team_name or not event_raw:
            messagebox.showerror("Error", "Missing Fields.")
            return

        event_id = int(event_raw.split(" | ")[0])
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("INSERT INTO teams (team_name, event_id) VALUES (?, ?)", (team_name, event_id))
        conn.commit()
        conn.close()

        self.team_name_entry.delete(0, tk.END)
        self.load_teams_grid()
        # Save confirmation alert [source: 8]
        messagebox.showinfo("Roster Saved", f"Team group '{team_name}' has been successfully created and saved to the event registry.")

    def delete_group_profile(self):
        selected_team = self.teams_tree.selection()
        if not selected_team:
            messagebox.showwarning("Selection Missing", "Please select a group profile from the left list first.")
            return
        team_id = self.teams_tree.item(selected_team[0])["values"][0]
        team_name = self.teams_tree.item(selected_team[0])["values"][1]

        if messagebox.askyesno("Confirm Delete", f"Delete team group profile '{team_name}'?"):
            conn = get_connection()
            cursor = conn.cursor()
            cursor.execute("DELETE FROM teams WHERE id = ?", (team_id,))
            conn.commit()
            conn.close()
            self.load_teams_grid()
            for item in self.members_tree.get_children():
                self.members_tree.delete(item)

    def load_group_members(self, event):
        selected = self.teams_tree.selection()
        if not selected:
            return
        team_id = self.teams_tree.item(selected[0])["values"][0]

        for item in self.members_tree.get_children():
            self.members_tree.delete(item)
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            SELECT p.record_no, p.english_name, p.house_code
            FROM participants p
            JOIN team_members tm ON p.record_no = tm.participant_id
            WHERE tm.team_id = ?
        """, (team_id,))
        for row in cursor.fetchall():
            self.members_tree.insert("", "end", values=row)
        conn.close()

    def assign_to_group(self):
        """Assigns competitors to the active group roster with save confirmation."""
        selected_team = self.teams_tree.selection()
        if not selected_team:
            messagebox.showwarning("Selection Missing", "Select a target team profile first.")
            return
        team_id = self.teams_tree.item(selected_team[0])["values"][0]
        athlete_raw = self.athlete_select.get()
        if not athlete_raw:
            return
        athlete_id = int(athlete_raw.split(" | ")[0])

        try:
            conn = get_connection()
            cursor = conn.cursor()
            cursor.execute("INSERT INTO team_members (team_id, participant_id) VALUES (?, ?)", (team_id, athlete_id))
            conn.commit()
            conn.close()
            self.load_group_members(None)
            messagebox.showinfo("Roster Saved", "Athlete assigned and saved successfully to the group roster!")
        except sqlite3.IntegrityError:
            messagebox.showerror("Error", "This athlete is already assigned to this group!")

    def remove_member(self):
        selected_team = self.teams_tree.selection()
        selected_member = self.members_tree.selection()
        if not selected_team or not selected_member:
            messagebox.showwarning("Selection Missing", "Please select a member to remove from the right list.")
            return

        team_id = self.teams_tree.item(selected_team[0])["values"][0]
        member_rec_no = self.members_tree.item(selected_member[0])["values"][0]
        member_name = self.members_tree.item(selected_member[0])["values"][1]

        if messagebox.askyesno("Confirm Remove", f"Remove '{member_name}' from this team?"):
            conn = get_connection()
            cursor = conn.cursor()
            cursor.execute("DELETE FROM team_members WHERE team_id = ? AND participant_id = ?", (team_id, member_rec_no))
            conn.commit()
            conn.close()
            self.load_group_members(None)
