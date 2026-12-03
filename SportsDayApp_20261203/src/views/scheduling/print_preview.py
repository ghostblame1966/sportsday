"""
Universal Print Preview & Report Generation Engine
Path: src/views/scheduling/print_preview.py
Sports Day Game Management System
Matches: Heats, Finals, Field Events, and High Jump Sheets
"""

import datetime
import math
import os
import subprocess
import tempfile
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import webbrowser
import re

from src.database.connection import get_connection


def get_windows_printers():
    printers = []
    try:
        import win32print
        flags = win32print.PRINTER_ENUM_LOCAL | win32print.PRINTER_ENUM_CONNECTIONS
        for p in win32print.EnumPrinters(flags):
            printers.append(p[2])
    except Exception:
        try:
            cmd = ["powershell", "-NoProfile", "-Command", "Get-Printer | Select-Object -ExpandProperty Name"]
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=5, creationflags=0x08000000)
            if proc.returncode == 0:
                printers = [name.strip() for name in proc.stdout.splitlines() if name.strip()]
        except Exception:
            pass
    if not printers:
        printers = ["Microsoft Print to PDF", "Send to OneNote"]
    return printers


class UniversalPrintDialog(tk.Toplevel):
    def __init__(self, parent, title="Sports Day Report", headers=None, rows=None, extra_info=None, doc_type="STANDARD", event_pages=None):
        super().__init__(parent)
        self.doc_title = title
        self.doc_type = doc_type  # "STANDARD", "ENTRY_FORM", "EVENT_RECORD_SHEET", "MASTER_LANE_DISTRIBUTED", "RESULT_BY_LANE", "RESULT_BY_POSITION"
        
        # Query dynamic headings from database system_settings
        conn = get_connection()
        cursor = conn.cursor()
        try:
            cursor.execute("SELECT setting_key, setting_value FROM system_settings")
            db_settings = dict(cursor.fetchall())
            self.school_name = db_settings.get("school_name", "CHRISTIAN ALLIANCE CHENG WING GEE COLLEGE")
            self.meet_subtitle = f"{db_settings.get('comp_title', '52th Sports Day')} ({db_settings.get('school_year', '2026-2027')})"
        except Exception:
            self.school_name = "CHRISTIAN ALLIANCE CHENG WING GEE COLLEGE"
            self.meet_subtitle = "52th Sports Day"
        finally:
            conn.close()
            
        self.extra_info = extra_info or f"{self.meet_subtitle} | Date: 2026-10-29"

        self.event_pages = event_pages or []
        self.headers = headers or []
        self.rows = rows or []

        title_lower = title.lower()
        if "semi" in title_lower or "semis" in title_lower:
            self.p_table = "semis_program"
            self.l_table = "lane_semis"
        elif "final" in title_lower:
            self.p_table = "finals_program"
            self.l_table = "lane_finals"
        else:
            self.p_table = "heats_program"
            self.l_table = "lane_heats"

        if self.doc_type == "EVENT_RECORD_SHEET":
            self.total_pages = max(1, len(self.event_pages))
        elif self.doc_type == "MASTER_LANE_DISTRIBUTED":
            self.events_per_page = 3
            self.total_pages = max(1, math.ceil(len(self.event_pages) / self.events_per_page))
        elif self.doc_type in ("RESULT_BY_LANE", "RESULT_BY_POSITION"):
            self.rows_per_page = 15
            self.total_pages = max(1, math.ceil(len(self.rows) / self.rows_per_page))
        else:
            self.rows_per_page = 22
            self.total_pages = max(1, math.ceil(len(self.rows) / self.rows_per_page))

        self.current_page = 1

        self.title(f"Print - {self.doc_title}")
        self.geometry("1320x820")
        self.configure(bg="#f3f3f3")
        self.grab_set()

        sidebar = tk.Frame(self, bg="#e6e6e6", width=280, padx=16, pady=16)
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)

        tk.Label(sidebar, text="Print", font=("Segoe UI", 22, "bold"), bg="#e6e6e6", fg="#2b579a").pack(anchor="w", pady=(0, 10))

        tk.Button(
            sidebar, text="🖨️ Print Document / PDF", font=("Segoe UI", 11, "bold"),
            bg="#107c41", fg="white", bd=0, cursor="hand2", command=self.open_browser_preview
        ).pack(fill="x", pady=5)

        tk.Label(sidebar, text="Select Printer", font=("Segoe UI", 10, "bold"), bg="#e6e6e6").pack(anchor="w", pady=(15, 2))
        printers_list = get_windows_printers()
        self.printer_combo = ttk.Combobox(sidebar, values=printers_list, state="readonly")
        self.printer_combo.set(printers_list[0] if printers_list else "Microsoft Print to PDF")
        self.printer_combo.pack(fill="x")

        tk.Label(sidebar, text="Paper Size", font=("Segoe UI", 10, "bold"), bg="#e6e6e6").pack(anchor="w", pady=(12, 2))
        self.paper_size_combo = ttk.Combobox(sidebar, values=["A4 (210 x 297 mm)", "Letter (8.5 x 11 in)", "A3 (297 x 420 mm)"], state="readonly")
        self.paper_size_combo.set("A4 (210 x 297 mm)")
        self.paper_size_combo.pack(fill="x")

        tk.Label(sidebar, text="Orientation", font=("Segoe UI", 10, "bold"), bg="#e6e6e6").pack(anchor="w", pady=(12, 2))
        default_orient = "Portrait" if self.doc_type in ("EVENT_RECORD_SHEET", "RESULT_BY_LANE", "RESULT_BY_POSITION") else "Landscape"
        self.orient_combo = ttk.Combobox(sidebar, values=["Portrait", "Landscape"], state="readonly")
        self.orient_combo.set(default_orient)
        self.orient_combo.pack(fill="x")
        self.orient_combo.bind("<<ComboboxSelected>>", self.on_orientation_changed)

        ttk.Separator(sidebar, orient="horizontal").pack(fill="x", pady=15)

        tk.Label(sidebar, text="Page Navigation", font=("Segoe UI", 10, "bold"), bg="#e6e6e6").pack(anchor="w", pady=(4, 2))
        nav_box = tk.Frame(sidebar, bg="#e6e6e6")
        nav_box.pack(fill="x", pady=4)
        tk.Button(nav_box, text="◀ Prev", width=8, command=self.prev_page).pack(side="left")
        self.lbl_page_counter = tk.Label(nav_box, text=f"Page {self.current_page} / {self.total_pages}", font=("Segoe UI", 9, "bold"), bg="#e6e6e6")
        self.lbl_page_counter.pack(side="left", expand=True)
        tk.Button(nav_box, text="Next ▶", width=8, command=self.next_page).pack(side="right")

        ttk.Separator(sidebar, orient="horizontal").pack(fill="x", pady=15)
        tk.Button(sidebar, text="📊 Export to CSV", font=("Segoe UI", 9, "bold"), bg="#217346", fg="white", bd=0, command=self.export_csv).pack(fill="x", pady=5)
        tk.Button(sidebar, text="Close", font=("Segoe UI", 9), command=self.destroy).pack(fill="x", pady=15)

        preview_container = tk.Frame(self, bg="#6f6f6f")
        preview_container.pack(side="right", fill="both", expand=True)
        self.canvas = tk.Canvas(preview_container, bg="#6f6f6f", highlightthickness=0)
        v_scroll = ttk.Scrollbar(preview_container, orient="vertical", command=self.canvas.yview)
        h_scroll = ttk.Scrollbar(preview_container, orient="horizontal", command=self.canvas.xview)
        
        self.canvas.configure(yscrollcommand=v_scroll.set, xscrollcommand=h_scroll.set)
        v_scroll.pack(side="right", fill="y")
        h_scroll.pack(side="bottom", fill="x")
        self.canvas.pack(side="left", fill="both", expand=True)

        self.paper_frame = tk.Frame(self.canvas, bg="#ffffff", bd=2, relief="solid")
        self.canvas_win_id = self.canvas.create_window((30, 30), window=self.paper_frame, anchor="nw")

        self.canvas.bind("<Configure>", self.recenter_sheet)
        self.render_sheet()

    def prev_page(self):
        if self.current_page > 1:
            self.current_page -= 1
            self.lbl_page_counter.configure(text=f"Page {self.current_page} / {self.total_pages}")
            self.render_sheet()

    def next_page(self):
        if self.current_page < self.total_pages:
            self.current_page += 1
            self.lbl_page_counter.configure(text=f"Page {self.current_page} / {self.total_pages}")
            self.render_sheet()

    def render_sheet(self):
        for widget in self.paper_frame.winfo_children():
            widget.destroy()

        is_land = self.orient_combo.get() == "Landscape"
        sheet_w = 1140 if is_land else 820
        self.paper_frame.configure(width=sheet_w, padx=25, pady=20)

        now_date_str = datetime.date.today().strftime("%d/%m/%Y")

        # ---------------------------------------------------------------------
        # RENDER MODE 1: EVENT_RECORD_SHEET (LaneDistributed-per event.pdf)
        # ---------------------------------------------------------------------
        if self.doc_type == "EVENT_RECORD_SHEET":
            if not self.event_pages:
                tk.Label(self.paper_frame, text="\nNo Event Record data found.\n", font=("Arial", 11, "bold"), bg="white", fg="red").pack()
                return

            page_data = self.event_pages[self.current_page - 1]
            meta = page_data["meta"]
            event_no = meta.get("event_number")

            event_type = str(meta.get("event_type", "")).strip().lower()
            event_name = str(meta.get("event_name", "")).strip().lower()
            
            is_high_jump = "high jump" in event_name
            is_field = "field" in event_type or "field" in str(meta.get("track_field", "")).lower() or is_high_jump or any(term in event_name for term in ["jump", "throw", "put", "javelin", "discus", "shot put"])

            if is_high_jump:
                headers = ["Order", "Class", "No", "House", "Student Name", "Height 1", "Height 2", "Height 3", "Height 4", "Height 5", "Height 6", "Best Result", "Pos"]
                col_widths = [6, 6, 5, 6, 20, 7, 7, 7, 7, 7, 7, 10, 5]
            elif is_field:
                headers = ["Order", "Class", "No", "House", "Student Name", "Trial 1", "Trial 2", "Trial 3", "Best 1-3", "Trial 4", "Trial 5", "Trial 6", "Best Result", "Pos"]
                col_widths = [5, 5, 5, 5, 18, 7, 7, 7, 8, 7, 7, 7, 10, 5]
            else:
                headers = ["Lane No", "Class", "No", "House", "Student Name", "ID. No.", "Position", "Time/Dist. Recorded", "Judge's Remarks"]
                col_widths = [8, 8, 6, 8, 22, 10, 10, 20, 16]

            tbl = tk.Frame(self.paper_frame, bg="#333", bd=1)
            tbl.pack(fill="x")

            h_row = tk.Frame(tbl, bg="#e9ecef")
            h_row.pack(fill="x")

            for h_idx, h_text in enumerate(headers):
                tk.Label(
                    h_row, text=h_text, font=("Arial", 8, "bold"),
                    bg="#f1f3f5", fg="#111", relief="solid", bd=1,
                    width=col_widths[h_idx], pady=5
                ).pack(side="left", fill="both", expand=(h_idx == 4))

            # Render Page Rows
            rows = page_data.get("rows", [])
            for r_idx, row in enumerate(rows):
                bg_c = "#fff" if r_idx % 2 == 0 else "#fafafa"
                r_frame = tk.Frame(tbl, bg=bg_c)
                r_frame.pack(fill="x")

                for c_idx, cell in enumerate(row):
                    anch = "w" if c_idx == 4 else "center"
                    tk.Label(
                        r_frame, text=str(cell), font=("Arial", 9),
                        bg=bg_c, relief="solid", bd=1,
                        width=col_widths[c_idx], anchor=anch, pady=7,
                        wraplength=(150 if c_idx in (4, 5, 1, 2) else 0), justify="left" if c_idx == 4 else "center"
                    ).pack(side="left", fill="both", expand=(c_idx == 4))

            # Bottom Footer
            foot_bar = tk.Frame(self.paper_frame, bg="white")
            foot_bar.pack(fill="x", pady=(15, 0))

            part_val = meta.get("total_participants", 0)
            part_str = f"Total Participants: {part_val}  |  " if part_val else ""
            part_txt = f"{part_str}Page {self.current_page} of {self.total_pages}"
            tk.Label(foot_bar, text=f"{part_txt}", font=("Arial", 9), bg="white", justify="left").pack(side="left")
            tk.Label(foot_bar, text="Chief Judge / Judge: __________________________", font=("Arial", 9, "bold"), bg="white").pack(side="right")

        # ---------------------------------------------------------------------
        # RENDER MODE 2: MASTER_LANE_DISTRIBUTED (LaneDistributed.pdf layout)
        # ---------------------------------------------------------------------
        elif self.doc_type == "MASTER_LANE_DISTRIBUTED":
            if not self.event_pages:
                tk.Label(self.paper_frame, text="\nNo Master Lane Distribution records.\n", font=("Arial", 11, "bold"), bg="white", fg="red").pack()
                return

            top_bar = tk.Frame(self.paper_frame, bg="white")
            top_bar.pack(fill="x")

            tk.Label(top_bar, text="HEATS" if "Heats" in self.doc_title else "FINALS", font=("Arial", 10, "bold"), bg="white", justify="left").pack(side="left", anchor="nw")

            center_box = tk.Frame(top_bar, bg="white")
            center_box.pack(side="left", expand=True)
            tk.Label(center_box, text=self.school_name, font=("Arial", 12, "bold"), bg="white").pack()
            tk.Label(center_box, text=self.meet_subtitle, font=("Arial", 10, "bold"), bg="white").pack()
            tk.Label(center_box, text="LANE DISTRIBUTION MASTER SHEET", font=("Arial", 11, "bold"), bg="white").pack(pady=2)

            tk.Label(top_bar, text=now_date_str, font=("Arial", 9), bg="white").pack(side="right", anchor="ne")

            start_idx = (self.current_page - 1) * self.events_per_page
            events_on_page = self.event_pages[start_idx: start_idx + self.events_per_page]

            for ev_item in events_on_page:
                ev_header = ev_item["header"]
                ev_frame = tk.Frame(self.paper_frame, bg="white", bd=0)
                ev_frame.pack(fill="x", pady=(10, 15))

                tk.Label(ev_frame, text=ev_header, font=("Arial", 9, "bold"), bg="white", anchor="w").pack(fill="x", pady=(0, 2))

                tbl = tk.Frame(ev_frame, bg="#333", bd=1)
                tbl.pack(fill="x")

                # Use preloaded rows directly from ev_item["rows"] to ensure 100% data consistency!
                ev_rows = ev_item["rows"]
                num_lanes = len(ev_rows[0]) - 1 if ev_rows else 8

                th_cols = ["Heat"] + [f"Lane-{i}" for i in range(1, num_lanes + 1)]
                h_row = tk.Frame(tbl, bg="#e9ecef")
                h_row.pack(fill="x")

                tk.Label(h_row, text=th_cols[0], font=("Arial", 8, "bold"), bg="#f1f3f5", width=6, relief="solid", bd=1, pady=3).pack(side="left")
                for c_name in th_cols[1:]:
                    tk.Label(h_row, text=c_name, font=("Arial", 8, "bold"), bg="#f1f3f5", relief="solid", bd=1, pady=3).pack(side="left", fill="both", expand=True)

                # Draw the split rows
                for r_idx, row in enumerate(ev_rows):
                    r_frame = tk.Frame(tbl, bg="white")
                    r_frame.pack(fill="x")

                    tk.Label(r_frame, text=str(row[0]), font=("Arial", 8, "bold"), bg="white", width=6, relief="solid", bd=1).pack(side="left", fill="y")

                    for cell_data in row[1:]:
                        c_box = tk.Frame(r_frame, bg="white", relief="solid", bd=1, padx=2, pady=3)
                        c_box.pack(side="left", fill="both", expand=True)

                        if cell_data:
                            student_display_name = cell_data.get('name', '')
                            tk.Label(c_box, text=student_display_name, font=("Arial", 8, "bold"), bg="white", anchor="w", wraplength=100, justify="left").pack(anchor="w")
                            tk.Label(c_box, text=cell_data.get("id_no", ""), font=("Arial", 8), bg="white", anchor="w").pack(anchor="w")
                            tk.Label(c_box, text=cell_data.get("class_info", ""), font=("Arial", 8), bg="white", fg="#444", anchor="w").pack(anchor="w")
                        else:
                            tk.Label(c_box, text="", font=("Arial", 8), bg="white").pack()

            # Bottom Footer
            foot_bar = tk.Frame(self.paper_frame, bg="white")
            foot_bar.pack(fill="x", side="bottom")
            now_ts = datetime.datetime.now().strftime("%d/%m/%Y %H:%M:%S")
            tk.Label(foot_bar, text=f"Page No. {self.current_page}    Master Participant List for All Events    {now_ts}", font=("Arial", 8), bg="white").pack(anchor="w")

        # ---------------------------------------------------------------------
        # RENDER MODE 4: RESULT_BY_LANE & RESULT_BY_POSITION
        # ---------------------------------------------------------------------
        elif self.doc_type in ("RESULT_BY_LANE", "RESULT_BY_POSITION"):
            meta = self.extra_info
            
            top_bar = tk.Frame(self.paper_frame, bg="white")
            top_bar.pack(fill="x")
            
            now_ts = datetime.datetime.now().strftime("%d/%m/%Y %H:%M:%S")
            tk.Label(top_bar, text=now_ts, font=("Arial", 9), bg="white").pack(side="right", anchor="ne")
            
            center_box = tk.Frame(top_bar, bg="white")
            center_box.pack(side="left", expand=True)
            tk.Label(center_box, text=meta.get("school_name", self.school_name), font=("Arial", 12, "bold"), bg="white").pack()
            tk.Label(center_box, text=meta.get("meet_subtitle", self.meet_subtitle), font=("Arial", 10, "bold"), bg="white").pack()
            tk.Label(center_box, text=meta.get("meet_date_str", "22/04/2026"), font=("Arial", 10, "bold"), bg="white").pack()
            
            title_row = tk.Frame(self.paper_frame, bg="white")
            title_row.pack(fill="x", pady=(10, 5))
            
            if self.doc_type == "RESULT_BY_LANE":
                tk.Label(title_row, text="EVENT RECORD SHEET", font=("Arial", 11, "bold"), bg="white").pack(side="left")
                tk.Label(title_row, text="(Sorted By Lane No.)", font=("Arial", 9, "bold"), bg="white").pack(side="right")
            else:
                center_title_box = tk.Frame(title_row, bg="white")
                center_title_box.pack(fill="x")
                display_day_title = "Semi-Finals Day" if "semi" in meta.get("day_type", "Heats").lower() else ("Finals Day" if "final" in meta.get("day_type", "Heats").lower() else "Heats Day")
                tk.Label(center_title_box, text=f"{display_day_title} Final Results/Winners", font=("Arial", 11, "bold"), bg="white").pack()
                tk.Label(center_title_box, text="(Sorted by Position)", font=("Arial", 9, "bold"), bg="white").pack()
                
            meta_box = tk.Frame(self.paper_frame, bg="white", bd=0)
            meta_box.pack(fill="x", pady=(5, 10))
            
            row1 = tk.Frame(meta_box, bg="white")
            row1.pack(fill="x", pady=2)
            tk.Label(row1, text=f"Event Number:  {meta.get('event_number', '')}", font=("Courier", 10, "bold"), bg="white").pack(side="left")
            tk.Label(row1, text=f"Event Code:  {meta.get('event_code', '')}", font=("Courier", 10, "bold"), bg="white", padx=40).pack(side="left")
            tk.Label(row1, text=f"Grade:  {meta.get('grade', '')}", font=("Courier", 10, "bold"), bg="white").pack(side="right")
            
            row2 = tk.Frame(meta_box, bg="white")
            row2.pack(fill="x", pady=2)
            tk.Label(row2, text=f"Heat Number:   {meta.get('heat_number', '')}", font=("Courier", 10, "bold"), bg="white").pack(side="left")
            tk.Label(row2, text=f"Event Name:  {meta.get('event_name', '')}", font=("Courier", 10, "bold"), bg="white", padx=40).pack(side="left")
            tk.Label(row2, text=f"Sex:  {meta.get('sex', '')}", font=("Courier", 10, "bold"), bg="white").pack(side="right")

            tbl = tk.Frame(self.paper_frame, bg="#333", bd=1)
            tbl.pack(fill="x")

            h_row = tk.Frame(tbl, bg="#e9ecef")
            h_row.pack(fill="x")

            col_widths = [5, 5, 4, 18, 8, 5, 4, 12, 12, 8, 8, 8, 12] if self.doc_type == "RESULT_BY_LANE" else [4, 5, 5, 4, 18, 8, 5, 12, 12, 8, 8, 8, 12]
            
            for h_idx, h_text in enumerate(self.headers):
                tk.Label(
                    h_row, text=h_text, font=("Arial", 8, "bold"),
                    bg="#f1f3f5", fg="#111", relief="solid", bd=1,
                    width=col_widths[h_idx], pady=5, wraplength=col_widths[h_idx]*7
                ).pack(side="left", fill="both", expand=(h_idx == (3 if self.doc_type == "RESULT_BY_LANE" else 4)))

            start_idx = (self.current_page - 1) * self.rows_per_page
            page_rows = self.rows[start_idx: start_idx + self.rows_per_page]

            for r_idx, row in enumerate(page_rows):
                bg_c = "#fff" if r_idx % 2 == 0 else "#fafafa"
                r_frame = tk.Frame(tbl, bg=bg_c)
                r_frame.pack(fill="x")

                for c_idx, cell in enumerate(row):
                    anch = "w" if c_idx == (3 if self.doc_type == "RESULT_BY_LANE" else 4) else "center"
                    tk.Label(
                        r_frame, text=str(cell), font=("Arial", 9),
                        bg=bg_c, relief="solid", bd=1,
                        width=col_widths[c_idx], anchor=anch, pady=7,
                        wraplength=(120 if c_idx == (3 if self.doc_type == "RESULT_BY_LANE" else 4) else 0), justify="left" if c_idx == (3 if self.doc_type == "RESULT_BY_LANE" else 4) else "center"
                    ).pack(side="left", fill="both", expand=(c_idx == (3 if self.doc_type == "RESULT_BY_LANE" else 4)))

            # Bottom Footer
            foot_bar = tk.Frame(self.paper_frame, bg="white")
            foot_bar.pack(fill="x", pady=(15, 0))

            tk.Label(foot_bar, text=f"Page {self.current_page}", font=("Arial", 9), bg="white").pack(side="left")
            tk.Label(foot_bar, text="Chief Judge: __________________________", font=("Arial", 9, "bold"), bg="white").pack(side="right")

        # ---------------------------------------------------------------------
        # RENDER MODE 3: ENTRY_FORM & STANDARD
        # ---------------------------------------------------------------------
        else:
            header_box = tk.Frame(self.paper_frame, bg="white")
            header_box.pack(fill="x", pady=(0, 10))

            tk.Label(header_box, text=f"{self.doc_title}\n{now_date_str}", font=("Arial", 10, "bold"), bg="white", justify="left").pack(side="left")
            c_box = tk.Frame(header_box, bg="white")
            c_box.pack(side="left", expand=True)

            tk.Label(c_box, text=self.school_name, font=("Arial", 13, "bold"), bg="white").pack()
            tk.Label(c_box, text=self.meet_subtitle, font=("Arial", 10, "bold"), bg="white").pack()
            
            tk.Label(header_box, text=f"Page {self.current_page} of {self.total_pages}", font=("Arial", 9), bg="white", justify="right").pack(side="right")

            if self.extra_info:
                tk.Label(self.paper_frame, text=self.extra_info, font=("Arial", 9, "bold"), bg="white", fg="#2c3e50").pack(anchor="w", pady=(0, 8))

            if not self.rows:
                tk.Label(self.paper_frame, text="\nNo data to display.\n", font=("Arial", 11, "bold"), bg="white", fg="red").pack()
                return

            start_idx = (self.current_page - 1) * self.rows_per_page
            page_rows = self.rows[start_idx: start_idx + self.rows_per_page]

            tbl = tk.Frame(self.paper_frame, bg="#333", bd=1)
            tbl.pack(fill="x")

            h_row = tk.Frame(tbl, bg="#e9ecef")
            h_row.pack(fill="x")

            col_count = len(self.headers) if self.headers else 10
            base_w = max(5, int(80 / max(1, col_count)))

            for idx, col_name in enumerate(self.headers):
                char_w = 20 if "Name" in col_name else base_w
                cleaned_header = col_name.replace("\n", " ")
                tk.Label(
                    h_row, text=cleaned_header, font=("Arial", 8, "bold"),
                    bg="#f1f3f5", fg="#111", relief="solid", bd=1,
                    width=char_w, pady=5
                ).pack(side="left", fill="both", expand=("Name" in col_name))

            for r_idx, row in enumerate(page_rows):
                bg_c = "#fff" if r_idx % 2 == 0 else "#fafafa"
                r_frame = tk.Frame(tbl, bg=bg_c)
                r_frame.pack(fill="x")

                for c_idx, cell in enumerate(row):
                    header = self.headers[c_idx] if c_idx < len(self.headers) else ""
                    char_w = 20 if "Name" in header else base_w
                    anch = "w" if "Name" in header else "center"
                    tk.Label(
                        r_frame, text=str(cell), font=("Arial", 8),
                        bg=bg_c, relief="solid", bd=1, width=char_w,
                        anchor=anch, padx=2, pady=3
                    ).pack(side="left", fill="both", expand=("Name" in header))

        self.paper_frame.update_idletasks()
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def recenter_sheet(self, event=None):
        is_land = self.orient_combo.get() == "Landscape"
        sheet_w = 1140 if is_land else 820
        x_pos = max(20, (self.canvas.winfo_width() - sheet_w) // 2)
        self.canvas.coords(self.canvas_win_id, x_pos, 25)

    def on_orientation_changed(self, event=None):
        self.render_sheet()
        self.recenter_sheet()

    def open_browser_preview(self):
        is_land = self.orient_combo.get().lower()
        html_file = self.build_paginated_html(is_land)
        webbrowser.open(f"file://{os.path.abspath(html_file)}")

    def build_paginated_html(self, orientation):
        pages_html = ""
        now_date_str = datetime.date.today().strftime("%d/%m/%Y")
        now_ts = datetime.datetime.now().strftime("%d/%m/%Y %H:%M:%S")

        # ---------------------------------------------------------------------
        # HTML 1: EVENT_RECORD_SHEET (LaneDistributed-per event.pdf)
        # ---------------------------------------------------------------------
        if self.doc_type == "EVENT_RECORD_SHEET":
            page_data = self.event_pages[0] if self.event_pages else {"meta": {}}
            meta = page_data.get("meta", {})
            event_name = str(meta.get("event_name", "")).strip().lower()
            event_type = str(meta.get("event_type", "")).strip().lower()
            
            is_high_jump = "high jump" in event_name
            is_field = "field" in event_type or "field" in str(meta.get("track_field", "")).lower() or is_high_jump or any(term in event_name for term in ["jump", "throw", "put", "javelin", "discus", "shot put"])

            if is_high_jump:
                headers = ["Order", "Class", "No", "House", "Student Name", "Height 1", "Height 2", "Height 3", "Height 4", "Height 5", "Height 6", "Best Result", "Pos"]
                col_widths_pct = [5, 5, 5, 5, 20, 7, 7, 7, 7, 7, 7, 10, 5]
            elif is_field:
                headers = ["Order", "Class", "No", "House", "Student Name", "Trial 1", "Trial 2", "Trial 3", "Best 1-3", "Trial 4", "Trial 5", "Trial 6", "Best Result", "Pos"]
                col_widths_pct = [5, 5, 4, 5, 18, 7, 7, 7, 8, 7, 7, 7, 8, 5]
            else:
                headers = ["Lane No", "Class", "No", "House", "Student Name", "ID. No.", "Position", "Time/Dist. Recorded", "Judge's Remarks"]
                col_widths_pct = [7, 7, 6, 7, 25, 10, 10, 14, 14]

            col_tags = "".join([f'<col style="width: {pct}%;">' for pct in col_widths_pct])
            th_cells = "".join([f"<th style='padding:6px 3px; border:1px solid #333; background:#e9ecef; font-size:10px;'>{h}</th>" for h in headers])

            for p_idx, page_data in enumerate(self.event_pages, start=1):
                meta = page_data["meta"]
                raw_rows = page_data["rows"]
                event_no = meta.get("event_number")

                rows = raw_rows

                rows_html = ""
                # Dynamically adjust padding and height to easily fit 10+ lanes on a single page
                row_padding = "5px 4px" if len(rows) > 8 else "9px 4px"
                row_height = "25px" if len(rows) > 8 else "36px"
                for r in rows:
                    cols_list = []
                    for i, c in enumerate(r):
                        align = 'left' if i == 4 else 'center'
                        cols_list.append(f"<td style='padding:{row_padding}; border:1px solid #333; text-align:{align}; font-size:10px; height:{row_height}; word-wrap:break-word; word-break:break-all;'>{c}</td>")
                    cols_html = "".join(cols_list)
                    rows_html += f"<tr>{cols_html}</tr>"

                break_style = "page-break-after: always; break-after: page;" if (p_idx < len(self.event_pages)) else ""
                part_line = f"<div style='font-size:10px; margin-bottom:3px;'>Total Participants: {meta.get('total_participants', 0)}</div>" if (p_idx == len(self.event_pages)) else ""

                pages_html += f"""
                <div class="print-page" style="{break_style} padding: 15px 12px; font-family: Arial, sans-serif;">
                    <div style="display:flex; justify-content:space-between; align-items:flex-start; margin-bottom:6px;">
                        <div style="font-size:10.5px; font-weight:bold; line-height:1.4;">
                            {meta.get('meet_date', '')} &nbsp; {meta.get('meet_type', '')}
                        </div>
                        <div style="text-align:center;">
                            <h2 style="margin:0; font-size:15px; font-family:'Times New Roman',serif; font-weight:bold;">{self.school_name}</h2>
                            <h3 style="margin:2px 0; font-size:12.5px; font-weight:bold;">{self.meet_subtitle}</h3>
                            <h4 style="margin:2px 0; font-size:11.5px; text-decoration:underline; font-weight:bold;">LANE DISTRIBUTION &amp; EVENT RECORD SHEET</h4>
                        </div>
                        <div style="font-size:10.5px; text-align:right;">
                            {now_date_str}
                        </div>
                    </div>

                    <div style="border:1px solid #333; padding:8px 12px; margin-bottom:10px; font-size:10.5px; display:flex; justify-content:space-between; background:#fafafa;">
                        <div style="line-height:1.6; font-family:monospace; font-size:11px;">
                            <strong>Event Number :</strong> {meta.get('event_number', '')}<br>
                            <strong>Event Time   :</strong> {meta.get('event_time', '09:00')}<br>
                            <strong>Event Type   :</strong> {meta.get('event_type', '')}<br>
                            <strong>Event Code   :</strong> {meta.get('event_code', '')}<br>
                            <strong>Event Name   :</strong> {meta.get('event_name', '')}<br>
                            <strong>Grade        :</strong> {meta.get('grade', '')}<br>
                            <strong>Sex          :</strong> {meta.get('sex', '')}<br>
                            <strong>Heat/Final   :</strong> {meta.get('heat_final', '')}<br>
                            <strong>Heat Number  :</strong> {meta.get('heat_number', '')}
                        </div>
                        <div style="line-height:1.6; font-family:monospace; font-size:11px;">
                            <strong>Record Time/Distance   :</strong> {meta.get('record_time', '')}<br>
                            <strong>Standard Time/Distance :</strong> {meta.get('standard_time', '')}
                        </div>
                    </div>

                    <table style="width:100%; border-collapse:collapse; margin-bottom:12px; table-layout:fixed;">
                        <colgroup>{col_tags}</colgroup>
                        <thead><tr>{th_cells}</tr></thead>
                        <tbody>{rows_html}</tbody>
                    </table>

                    <div style="display:flex; justify-content:space-between; align-items:flex-end; font-size:10px; border-top:1px solid #aaa; padding-top:6px;">
                        <div>
                            {part_line}
                            <div>Page {p_idx}</div>
                        </div>
                        <div style="font-weight:bold;">Chief Judge / Judge: ______________________________</div>
                    </div>
                </div>"""

        # ---------------------------------------------------------------------
        # HTML 2: MASTER_LANE_DISTRIBUTED (LaneDistributed.pdf)
        # ---------------------------------------------------------------------
        elif self.doc_type == "MASTER_LANE_DISTRIBUTED":
            for p in range(self.total_pages):
                start = p * self.events_per_page
                events_on_page = self.event_pages[start: start + self.events_per_page]

                events_html = ""
                for ev_item in events_on_page:
                    ev_header = ev_item["header"]
                    ev_rows = ev_item["rows"]
                    
                    num_lanes = len(ev_rows[0]) - 1 if ev_rows else 8
                    col_width_pct = 95.0 / num_lanes
                    colgroup_html = '<col style="width: 5%;">' + "".join([f'<col style="width: {col_width_pct:.1f}%;">' for _ in range(num_lanes)])
                    th_header_html = '<th style="padding:4px; border:1px solid #333;">Heat</th>' + "".join([f'<th style="padding:4px; border:1px solid #333;">Lane-{i}</th>' for i in range(1, num_lanes + 1)])
                    
                    tbody_html = ""
                    for r in ev_rows:
                        heat_num = r[0]
                        cells_html = f"<td style='padding:5px; text-align:center; font-weight:bold; border:1px solid #333; background:#f9f9f9;'>{heat_num}</td>"
                        for cell_data in r[1:]:
                            if cell_data:
                                student_display_name = cell_data.get('name', '')
                                content = f"""<div style='font-weight:bold; font-size:9.5px; word-wrap:break-word;'>{student_display_name}</div>
                                               <div style='font-size:9px;'>{cell_data.get('id_no', '')}</div>
                                               <div style='font-size:9px; color:#333;'>{cell_data.get('class_info', '')}</div>"""
                            else:
                                content = "&nbsp;"
                            cells_html += f"<td style='padding:4px 3px; border:1px solid #333; vertical-align:top; word-wrap:break-word;'>{content}</td>"
                        tbody_html += f"<tr>{cells_html}</tr>"

                    events_html += f"""
                    <div style="margin-bottom:14px;">
                        <div style="font-size:10px; font-weight:bold; margin-bottom:3px;">{ev_header}</div>
                        <table style="width:100%; border-collapse:collapse; font-size:9.5px; table-layout:fixed;">
                            <colgroup>
                                {colgroup_html}
                            </colgroup>
                            <thead>
                                <tr style="background:#e9ecef;">
                                    {th_header_html}
                                </tr>
                            </thead>
                            <tbody>{tbody_html}</tbody>
                        </table>
                    </div>"""

                break_style = "page-break-after: always; break-after: page;" if (p < self.total_pages - 1) else ""

                pages_html += f"""
                <div class="print-page" style="{break_style} padding: 12px 8px; font-family: Arial, sans-serif;">
                    <div style="display:flex; justify-content:space-between; align-items:flex-start; margin-bottom:10px; border-bottom:2px solid #333; padding-bottom:5px;">
                        <div style="font-size:10px; font-weight:bold; line-height:1.4;">
                            HEATS / FINALS PROGRAM
                        </div>
                        <div style="text-align:center;">
                            <h2 style="margin:0; font-size:15px; font-family:'Times New Roman',serif; font-weight:bold;">{self.school_name}</h2>
                            <h3 style="margin:2px 0; font-size:12px; font-weight:bold;">{self.meet_subtitle}</h3>
                            <h4 style="margin:2px 0; font-size:11px; text-decoration:underline; font-weight:bold;">LANE DISTRIBUTION MASTER SHEET</h4>
                        </div>
                        <div style="font-size:10px; text-align:right;">
                            {now_date_str}
                        </div>
                    </div>
                    {events_html}
                    <div style="display:flex; justify-content:space-between; font-size:9px; color:#555; border-top:1px solid #999; padding-top:4px; margin-top:8px;">
                        <span>Page No. {p+1}</span>
                        <span style="font-weight:bold;">Master Participant List for All Events</span>
                        <span>{now_ts}</span>
                    </div>
                </div>"""

        # ---------------------------------------------------------------------
        # HTML 4: RESULT_BY_LANE & RESULT_BY_POSITION
        # ---------------------------------------------------------------------
        elif self.doc_type in ("RESULT_BY_LANE", "RESULT_BY_POSITION"):
            meta = self.extra_info
            
            col_widths_pct = [5, 5, 4, 20, 8, 5, 4, 11, 11, 7, 7, 7, 10] if self.doc_type == "RESULT_BY_LANE" else [4, 5, 5, 4, 20, 8, 5, 11, 11, 7, 7, 7, 10]
            col_tags = "".join([f'<col style="width: {pct}%;">' for pct in col_widths_pct])
            th_cells = "".join([f"<th style='padding:6px 3px; border:1px solid #333; background:#e9ecef; font-size:10px;'>{h}</th>" for h in self.headers])

            for p in range(self.total_pages):
                start = p * self.rows_per_page
                p_rows = self.rows[start: start + self.rows_per_page]

                rows_html = ""
                for r in p_rows:
                    cols_html = "".join([f"<td style='padding:9px 4px; border:1px solid #333; text-align:{'left' if i == (3 if self.doc_type == 'RESULT_BY_LANE' else 4) else 'center'}; font-size:10px; height:36px;'>{c}</td>" for i, c in enumerate(r)])
                    rows_html += f"<tr>{cols_html}</tr>"

                break_style = "page-break-after: always; break-after: page;" if (p < self.total_pages - 1) else ""

                title_html = ""
                if self.doc_type == "RESULT_BY_LANE":
                    title_html = f"""
                    <div style="display:flex; justify-content:space-between; align-items:flex-end; margin-top:10px; margin-bottom:5px;">
                        <span style="font-size:13px; font-weight:bold; font-style:italic;">EVENT RECORD SHEET</span>
                        <span style="font-size:11px; font-weight:bold; font-style:italic;">(Sorted By Lane No.)</span>
                    </div>"""
                else:
                    title_html = f"""
                    <div style="text-align:center; margin-top:10px; margin-bottom:5px;">
                        <div style="font-size:13px; font-weight:bold; font-style:italic;">Heats Day Final Results/Winners</div>
                        <div style="font-size:11px; font-weight:bold; font-style:italic;">(Sorted by Position)</div>
                    </div>"""

                pages_html += f"""
                <div class="print-page" style="{break_style} padding: 15px 12px; font-family: Arial, sans-serif;">
                    <div style="display:flex; justify-content:space-between; align-items:flex-start;">
                        <div style="font-size:10px; color:#fff;">&nbsp;</div>
                        <div style="text-align:center;">
                            <h2 style="margin:0; font-size:16px; font-family:'Times New Roman',serif; font-weight:bold;">{meta.get('school_name', self.school_name)}</h2>
                            <h3 style="margin:2px 0; font-size:13px; font-weight:bold;">{meta.get('meet_subtitle', self.meet_subtitle)}</h3>
                            <h4 style="margin:2px 0; font-size:12px; font-weight:bold;">{meta.get('meet_date_str', '22/04/2026')}</h4>
                        </div>
                        <div style="font-size:10.5px; text-align:right;">
                            {now_ts}
                        </div>
                    </div>

                    {title_html}

                    <div style="display:flex; justify-content:space-between; margin-bottom:10px; font-size:11px; font-family:monospace; font-weight:bold; background:#fff; padding:5px 0;">
                        <div>
                            Event Number:  {meta.get('event_number', '')}<br>
                            Heat Number:   {meta.get('heat_number', '')}
                        </div>
                        <div style="text-align:left;">
                            Event Code:  {meta.get('event_code', '')}<br>
                            Event Name:  {meta.get('event_name', '')}
                        </div>
                        <div style="text-align:right;">
                            Grade:  {meta.get('grade', '')}<br>
                            Sex:    {meta.get('sex', '')}
                        </div>
                    </div>

                    <table style="width:100%; border-collapse:collapse; margin-bottom:12px; table-layout:fixed;">
                        <colgroup>{col_tags}</colgroup>
                        <thead><tr>{th_cells}</tr></thead>
                        <tbody>{rows_html}</tbody>
                    </table>

                    <div style="display:flex; justify-content:space-between; align-items:flex-end; font-size:10px; padding-top:6px;">
                        <div>Page {p+1}</div>
                        <div style="font-weight:bold; font-size:11px;">Chief Judge: ______________________________</div>
                    </div>
                </div>"""

        # ---------------------------------------------------------------------
        # HTML 3: ENTRY_FORM & STANDARD
        # ---------------------------------------------------------------------
        else:
            col_count = len(self.headers) if self.headers else 10
            col_pct = 100.0 / col_count
            col_tags = "".join([f'<col style="width: {col_pct:.1f}%;">' for _ in range(col_count)])

            for p in range(self.total_pages):
                start = p * self.rows_per_page
                p_rows = self.rows[start: start + self.rows_per_page]

                rows_html = ""
                for r in p_rows:
                    cols_html = "".join([f"<td style='padding:5px 3px; border:1px solid #333; text-align:{'left' if i == 1 else 'center'}; font-size:9.5px;'>{c}</td>" for i, c in enumerate(r)])
                    rows_html += f"<tr>{cols_html}</tr>"

                th_cells = "".join([f"<th style='padding:5px 2px; border:1px solid #333; background:#e9ecef; font-size:9.5px;'>{h.replace(chr(10), '<br>')}</th>" for h in self.headers])
                break_style = "page-break-after: always; break-after: page;" if (p < self.total_pages - 1) else ""

                pages_html += f"""
                <div class="print-page" style="{break_style} padding: 12px 6px; font-family: Arial, sans-serif;">
                    <div style="display:flex; justify-content:space-between; align-items:flex-start; margin-bottom:8px;">
                        <div style="font-size:10px; font-weight:bold;">{self.doc_title}<br>{now_date_str}</div>
                        <div style="text-align:center;">
                            <h2 style="margin:0; font-size:15px; font-family:'Times New Roman',serif;">{self.school_name}</h2>
                            <h3 style="margin:2px 0; font-size:12px;">{self.meet_subtitle}</h3>
                        </div>
                        <div style="font-size:9.5px; text-align:right;">Page {p+1} of {self.total_pages}</div>
                    </div>

                    <div style="font-size:9.5px; font-weight:bold; margin-bottom:6px; color:#2c3e50;">{self.extra_info}</div>

                    <table style="width:100%; border-collapse:collapse; table-layout:fixed;">
                        <colgroup>{col_tags}</colgroup>
                        <thead><tr>{th_cells}</tr></thead>
                        <tbody>{rows_html}</tbody>
                    </table>
                </div>"""

        selected_size = "A4" if "A4" in self.paper_size_combo.get() else ("Letter" if "Letter" in self.paper_size_combo.get() else "A3")

        html_content = f"""<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <title>{self.doc_title}</title>
    <style>
        @page {{ size: {selected_size} {orientation}; margin: 8mm 6mm; }}
        body {{ font-family: Arial, sans-serif; color: #111; margin: 0; padding: 0; }}
        table, th, td {{ border: 1px solid #333; }}
        tr {{ page-break-inside: avoid; break-inside: avoid; }}
        .print-page {{ page-break-inside: avoid; break-inside: avoid; }}
        @media print {{ .no-print {{ display: none; }} }}
    </style>
</head>
<body>
    <div class="no-print" style="background:#2b579a; color:white; padding:10px 15px; text-align:right;">
        <button onclick="window.print()" style="font-weight:bold; padding:8px 18px; cursor:pointer; background:#107c41; color:white; border:none; border-radius:3px;">🖨️ Print Document / Save PDF</button>
    </div>
    {pages_html}
    <script>window.onload = function() {{ window.print(); }};</script>
</body>
</html>"""

        with tempfile.NamedTemporaryFile(delete=False, suffix=".html", mode="w", encoding="utf-8") as tmp:
            tmp.write(html_content)
            return tmp.name

    def export_csv(self):
        save_path = filedialog.asksaveasfilename(
            defaultextension=".csv",
            filetypes=[("CSV File", "*.csv")],
            initialfile=f"{self.doc_title.replace(' ', '_')}.csv"
        )
        if not save_path:
            return

        with open(save_path, "w", newline="", encoding="utf-8-sig") as f:
            if self.doc_type == "EVENT_RECORD_SHEET":
                f.write("Event No,Event Time,Event Name,Heat,Lane,Class,No,House,Student Name,ID No,Position,Time,Remarks\n")
                for page_data in self.event_pages:
                    meta = page_data["meta"]
                    for r in page_data["rows"]:
                        f.write(f'"{meta["event_number"]}","{meta.get("event_time","")}","{meta["event_name"]}","{meta["heat_number"]}","{r[0]}","{r[1]}","{r[2]}","{r[3]}","{r[4]}","{r[5]}","","",""\n')
            elif self.doc_type == "MASTER_LANE_DISTRIBUTED":
                f.write("Event Header,Heat,Lane 1,Lane 2,Lane 3,Lane 4,Lane 5,Lane 6,Lane 7,Lane 8\n")
                for ev in self.event_pages:
                    h_title = ev["header"]
                    for r in ev["rows"]:
                        cells = [f'"{c["name"]} {c["id_no"]} {c["class_info"]}"' if c else '""' for c in r[1:]]
                        f.write(f'"{h_title}","{r[0]}",' + ",".join(cells) + "\n")
            else:
                header_line = ",".join(h.replace("\n", " ") for h in self.headers)
                f.write(header_line + "\n")
                for r in self.rows:
                    f.write(",".join([f'"{c}"' for c in r]) + "\n")

        messagebox.showinfo("Export Successful", f"Saved to:\n{save_path}", parent=self)


def open_print_preview_dialog(document_name="Programme Schedule List", p_table="heats_program", day_type="Heats", treeview=None, **kwargs):
    """Wrapper to launch standard schedule list preview with properly extracted scalar values."""
    if document_name in ("result_input_Lane", "result_input_Pos"):
        event_no = kwargs.get("event_no")
        sort_by = kwargs.get("sort_by", "lane")
        
        if "final" in p_table.lower():
            l_table = "lane_finals"
        elif "semi" in p_table.lower():
            l_table = "lane_semis"
        else:
            l_table = "lane_heats"
        
        conn = get_connection()
        cursor = conn.cursor()
        
        cursor.execute(f"""
            SELECT p.event_no, p.event_time, p.event_code, e.event_name, e.grade, e.event_sex, p.totheats, p.isfinal
            FROM {p_table} p
            LEFT JOIN events e ON p.event_code = e.event_code
            WHERE p.event_no = ?
        """, (event_no,))
        ev_row = cursor.fetchone()
        
        cursor.execute("SELECT setting_key, setting_value FROM system_settings")
        settings = dict(cursor.fetchall())
        school_name = settings.get("school_name", "CHRISTIAN ALLIANCE CHENG WING GEE COLLEGE")
        comp_title = settings.get("comp_title", "52th Sports Day")
        meet_date = settings.get("heats_day", "2026-10-29") if "heat" in p_table.lower() else settings.get("finals_day", "2026-10-30")
        
        try:
            dt = datetime.datetime.strptime(meet_date, "%Y-%m-%d")
            meet_date_str = dt.strftime("%d/%m/%Y")
        except Exception:
            meet_date_str = meet_date
            
        absence_penalty_val = float(settings.get("absence_penalty", "-1.0"))
        record_col_name = "result_time" if "semis" in l_table.lower() else "record"
        
        cursor.execute(f"""
            SELECT l.lane_no, p.class_name, p.class_no, p.english_name, p.id_no, p.house_code, 
                   l.position, l.{record_col_name}, l.score, l.comment, l.heat_no
            FROM {l_table} l
            LEFT JOIN participants p ON l.student_id = p.student_id
            WHERE l.event_no = ?
        """, (event_no,))
        
        all_lanes = cursor.fetchall()
        
        formatted_rows = []
        for r in all_lanes:
            lane_no = r[0]
            class_name = r[1] or "--"
            class_no = r[2] or "--"
            english_name = r[3] or "--"
            id_no = r[4] or "--"
            house_code = r[5] or "--"
            pos_val = r[6]
            rec_val = r[7] or ""
            score_val = r[8]
            comment_val = r[9] or ""
            heat_no = r[10]
            
            is_straight_final = ev_row[7] if (ev_row and len(ev_row) > 7) else 0
            
            if pos_val is None or pos_val == 0 or pos_val == -1:
                pos_str = ""
                abs_penalty = absence_penalty_val
                pos_score = 0.0
                bonus_score = 0.0
                total_score = absence_penalty_val
            else:
                pos_str = str(pos_val)
                abs_penalty = 0.0
                is_semi = "semi" in p_table.lower() or "semis" in p_table.lower() or "semi" in day_type.lower()
                if is_straight_final == 1 or is_semi:
                    cursor.execute("SELECT position_score FROM position_lane_settings WHERE position=?", (pos_val,))
                    pos_score_row = cursor.fetchone()
                    pos_score = float(pos_score_row[0]) if pos_score_row else 0.0
                else:
                    pos_score = 0.0
                total_score = float(score_val) if score_val is not None else 0.0
                bonus_score = total_score - pos_score
                
            formatted_rows.append({
                "lane_no": lane_no,
                "class_name": class_name,
                "class_no": class_no,
                "english_name": english_name,
                "id_no": id_no,
                "house_code": house_code,
                "position": pos_str,
                "record": rec_val,
                "bonus_score": f"{bonus_score:.1f}" if bonus_score != 0 else "0.0",
                "pos_score": f"{pos_score:.1f}" if pos_score != 0 else "0.0",
                "abs_penalty": f"{abs_penalty:.1f}" if abs_penalty != 0 else "0.0",
                "total_score": f"{total_score:.1f}",
                "remarks": comment_val,
                "heat_no": heat_no
            })
            
        if sort_by == "position":
            formatted_rows.sort(key=lambda x: (
                9999 if x["position"] == "" else int(x["position"]),
                x["lane_no"]
            ))
        else:
            formatted_rows.sort(key=lambda x: (x["heat_no"], x["lane_no"]))
            
        conn.close()
        
        meta_info = {
            "event_number": f"{ev_row[0]:03d}" if ev_row else "",
            "event_time": ev_row[1] if ev_row else "09:00",
            "event_code": ev_row[2] if ev_row else "",
            "event_name": ev_row[3] if ev_row else "",
            "grade": ev_row[4] if ev_row else "",
            "sex": ev_row[5] if ev_row else "",
            "heat_number": "All" if sort_by == "position" else (str(formatted_rows[0]["heat_no"]) if formatted_rows else "1"),
            "meet_date_str": meet_date_str,
            "school_name": school_name,
            "meet_subtitle": comp_title,
            "sort_by": sort_by,
            "day_type": day_type
        }
        
        if sort_by == "position":
            custom_headers = [
                "Pos", "Lane\\nNo", "Class", "No.", "Participant's Name", "ID.\\nNo.", 
                "House", "Recorded\\nTime/Dist.\\n**New Record", "Score for\\nStandard/Record/\\nParticipate Bonus", 
                "Position\\nScore", "Absence\\nPenalty", "Total\\nScores", "Remarks"
            ]
            rows_list = []
            for item in formatted_rows:
                rows_list.append([
                    item["position"],
                    str(item["lane_no"]),
                    item["class_name"],
                    item["class_no"],
                    item["english_name"],
                    item["id_no"],
                    item["house_code"],
                    item["record"],
                    item["bonus_score"],
                    item["pos_score"],
                    item["abs_penalty"],
                    item["total_score"],
                    item["remarks"]
                ])
            doc_type = "RESULT_BY_POSITION"
        else:
            custom_headers = [
                "Lane\\nNo", "Class", "No.", "Participant's Name", "ID.\\nNo.", 
                "House", "Pos.", "Recorded\\nTime/Dist.\\n**New Record", "Score for\\nStandard/Record/\\nParticipate Bonus", 
                "Position\\nScore", "Absence\\nPenalty", "Total\\nScores", "Remarks"
            ]
            rows_list = []
            for item in formatted_rows:
                rows_list.append([
                    str(item["lane_no"]),
                    item["class_name"],
                    item["class_no"],
                    item["english_name"],
                    item["id_no"],
                    item["house_code"],
                    item["position"],
                    item["record"],
                    item["bonus_score"],
                    item["pos_score"],
                    item["abs_penalty"],
                    item["total_score"],
                    item["remarks"]
                ])
            doc_type = "RESULT_BY_LANE"
            
        UniversalPrintDialog(None, title=document_name, headers=custom_headers, rows=rows_list, extra_info=meta_info, doc_type=doc_type)
        return

    custom_headers = [
        "Event\\nNo.", "Time", "Event\\nCode", "Event Name", "Type",
        "Straight\\nFinals", "Participation\\nScore", "Award Standard\\nTime Score",
        "Award Record\\nTime Score", "Extra\\nBonus", "No. of heats\\norder", "Total\\nHeats", "Total no.\\nPart."
    ]
    extracted_rows = []
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute(f"""
            SELECT p.event_no, COALESCE(p.event_time, '09:00'), COALESCE(p.event_code, ''),
                   COALESCE(e.event_name, p.event_code),
                   CASE WHEN UPPER(e.event_type) = 'F' OR UPPER(e.track_field) = 'F' THEN 'Field' ELSE 'Track' END,
                   COALESCE(p.is_final, 0), COALESCE(p.cal_part_score, 1),
                   COALESCE(p.cal_standard_score, 1), COALESCE(p.cal_break_record, 1),
                   COALESCE(p.extra_bonus, 1.0), COALESCE(p.total_heats, 1)
            FROM {p_table} p
            LEFT JOIN events e ON p.event_code = e.event_code
            ORDER BY p.event_time ASC, p.event_no ASC
        """)
        for r in cursor.fetchall():
            yes_no = lambda v: "Yes" if str(v) in ("1", "Yes") else "No"
            try:
                bonus_str = f"{float(r[9]):.1f}x"
            except (ValueError, TypeError):
                bonus_str = "1.0x"

            extracted_rows.append([
                f"{r[0]:03d}",
                str(r[1]),
                str(r[2]),
                str(r[3]),
                str(r[4]),
                yes_no(r[5]),
                yes_no(r[6]),
                yes_no(r[7]),
                yes_no(r[8]),
                bonus_str,
                "1 of 1",
                str(r[10] if r[10] is not None else 1),
                "0"
            ])
        conn.close()
    except Exception as err:
        messagebox.showerror("Error", f"Failed to generate schedule list.\\nError: {err}")
        return

    UniversalPrintDialog(None, title=document_name, headers=custom_headers, rows=extracted_rows, doc_type="STANDARD")
