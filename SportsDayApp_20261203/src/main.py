import sys
import os

# Appends the root folder to system path to resolve relative imports cleanly
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.database.schema import init_database
from src.views.main_window import DashboardApp

def main():
    # Establishes schema and validates configurations
    init_database()
    
    # Boots UI main loop
    app = DashboardApp()
    app.mainloop()

if __name__ == "__main__":
    main()
