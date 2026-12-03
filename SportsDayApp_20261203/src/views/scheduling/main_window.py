import tkinter as tk
from src.views.scheduling.program_prep import ProgramScheduleDialog
from src.views.scheduling.lane_distribution import LaneDistributionWindow
from src.views.scheduling.results_input import ResultsInputWindow
from src.views.scheduling.semi_finals import SemiFinalsWindow
from src.views.scheduling.championships import ChampionshipsReportWindow

class EventSchedulingWindow(tk.Toplevel):
    """Core Scheduling Module capturing Heats Day and Finals Day processing sub-modules."""

    def __init__(self, parent_frame, day_type="Heats"):
        super().__init__(parent_frame)
        self.day_type = day_type
        self.p_table = "heats_program" if day_type == "Heats" else "finals_program"
        self.l_table = "lane_heats" if day_type == "Heats" else "lane_finals"

        self.title(f"📅 {self.day_type} Day Operations Control Terminal")
        self.geometry("900x550")
        self.configure(bg="#ffffff")
        self.grab_set()

        tk.Label(
            self, text=f"📅 {self.day_type.upper()} DAY OPERATIONS CONTROL TERMINAL", 
            font=("Arial", 13, "bold"), bg="#2c3e50", fg="white", pady=12
        ).pack(fill="x")

        btn_frm = tk.Frame(self, bg="#ffffff", padx=25, pady=25)
        btn_frm.pack(fill="both", expand=True)

        modules_cfg = [
            (f"Prepare {self.day_type} Day Program", self.open_program_prep, "#34495e"),
            ("Lane Distribution Menu", self.open_lane_distribution_menu, "#16a085"),
            (f"Input {self.day_type} Day Event Results", self.open_results_input, "#2980b9"),
            ("Semi-Finals Main Menu", self.open_semis_menu, "#d35400"),
            (f"{self.day_type} Day Championships Report", self.open_championships, "#8e44ad")
        ]

        for label, command, color in modules_cfg:
            btn = tk.Button(
                btn_frm, text=label, bg=color, fg="white", font=("Arial", 11, "bold"),
                height=2, command=command, cursor="hand2", anchor="w", padx=25
            )
            btn.pack(fill="x", pady=6)

        tk.Button(
            self, text="❌ Close Control Terminal", bg="#7f8c8d", fg="white",
            font=("Arial", 9, "bold"), command=self.destroy, cursor="hand2"
        ).pack(pady=15, side="bottom")

    def open_program_prep(self):
        ProgramScheduleDialog(self, self.day_type, self.p_table)

    def open_lane_distribution_menu(self):
        LaneDistributionWindow(self, self.day_type, self.p_table, self.l_table)

    def open_results_input(self):
        ResultsInputWindow(self, self.day_type, self.p_table, self.l_table)

    def open_semis_menu(self):
        SemiFinalsWindow(self)

    def open_championships(self):
        ChampionshipsReportWindow(self, self.day_type)
