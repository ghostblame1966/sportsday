import sqlite3
from src.database.connection import get_connection

def init_db(db_path="sportsday.db"):
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    # Enable foreign keys
    cursor.execute("PRAGMA foreign_keys = ON;")

    # Create athletes table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS athletes (
        athlete_id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        gender TEXT CHECK(gender IN ('M', 'F', 'X')),
        grade TEXT NOT NULL,
        class TEXT NOT NULL,
        house TEXT NOT NULL
    );
    """)

    # Create events table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS events (
        event_id INTEGER PRIMARY KEY AUTOINCREMENT,
        event_name TEXT NOT NULL,
        event_type TEXT CHECK(event_type IN ('Track', 'Field')),
        gender TEXT CHECK(gender IN ('M', 'F', 'X')),
        grade TEXT NOT NULL
    );
    """)

    # Create registrations table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS registrations (
        registration_id INTEGER PRIMARY KEY AUTOINCREMENT,
        athlete_id INTEGER,
        event_id INTEGER,
        FOREIGN KEY (athlete_id) REFERENCES athletes(athlete_id) ON DELETE CASCADE,
        FOREIGN KEY (event_id) REFERENCES events(event_id) ON DELETE CASCADE
    );
    """)

    # Create lane_distribution table (populated by lane_distribution.py)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS lane_distribution (
        distribution_id INTEGER PRIMARY KEY AUTOINCREMENT,
        event_id INTEGER,
        heat_no INTEGER NOT NULL,
        lane_no INTEGER NOT NULL,
        athlete_id INTEGER,
        FOREIGN KEY (event_id) REFERENCES events(event_id) ON DELETE CASCADE,
        FOREIGN KEY (athlete_id) REFERENCES athletes(athlete_id) ON DELETE CASCADE,
        UNIQUE(event_id, heat_no, lane_no)
    );
    """)

    # Create results table (populated by results_input.py)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS results (
        result_id INTEGER PRIMARY KEY AUTOINCREMENT,
        event_id INTEGER,
        heat_no INTEGER NOT NULL,
        lane_no INTEGER NOT NULL,
        athlete_id INTEGER,
        result_time REAL,
        position INTEGER,
        points INTEGER,
        FOREIGN KEY (event_id) REFERENCES events(event_id) ON DELETE CASCADE,
        FOREIGN KEY (athlete_id) REFERENCES athletes(athlete_id) ON DELETE CASCADE,
        UNIQUE(event_id, heat_no, lane_no)
    );
    """)

    conn.commit()
    conn.close()

def init_database():
    conn = get_connection()
    cursor = conn.cursor()

    # 1. BYPASS STRICT FOREIGN KEY CHECKS FOR LEGACY DATA
    # This prevents the app from crashing when loading old FoxPro data
    cursor.execute("PRAGMA foreign_keys = OFF;")

    # =========================================================================
    # CREATE ALL REQUIRED TABLES
    # =========================================================================
    
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS system_settings (
            setting_key TEXT PRIMARY KEY,
            setting_value TEXT
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS position_lane_settings (
            position INTEGER PRIMARY KEY,
            lane_priority INTEGER,
            position_score INTEGER DEFAULT 0
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS houses (
            house_code TEXT PRIMARY KEY,
            house_name TEXT
        )
    """)

    # --- NEW: Master Grades / Divisions Table ---
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS grades (
            grade_code TEXT PRIMARY KEY, -- e.g., 'Grade A', 'Grade B'
            grade_name TEXT
        )
    """)

    # Corrected Events Table (Explicit reference to the central grades table)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            event_code TEXT UNIQUE,
            event_name TEXT,
            event_type TEXT,
            grade TEXT,
            event_sex TEXT,
            FOREIGN KEY (grade) REFERENCES grades(grade_code) ON UPDATE CASCADE
        )
    """)

    # Corrected Participants Table (Explicit reference to the central grades table)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS participants (
            record_no INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id TEXT UNIQUE,
            id_no TEXT,
            english_name TEXT,
            chinese_name TEXT,
            class_name TEXT,
            class_no TEXT,
            gender TEXT,
            house_code TEXT,
            grade TEXT,
            FOREIGN KEY (house_code) REFERENCES houses(house_code),
            FOREIGN KEY (grade) REFERENCES grades(grade_code) ON UPDATE CASCADE
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS heats_program (
            event_no INTEGER PRIMARY KEY,
            event_time TEXT,
            event_code TEXT,
            isfinal INTEGER DEFAULT 0,
            partbonus INTEGER DEFAULT 1,
            stdbonus INTEGER DEFAULT 1,
            recbonus INTEGER DEFAULT 1,
            extra_bonus REAL DEFAULT 1.0,
            totheats INTEGER DEFAULT 1,
            FOREIGN KEY (event_code) REFERENCES events(event_code)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS finals_program (
            event_no INTEGER PRIMARY KEY,
            event_time TEXT,
            event_code TEXT,
            isfinal INTEGER DEFAULT 0,
            partbonus INTEGER DEFAULT 1,
            stdbonus INTEGER DEFAULT 1,
            recbonus INTEGER DEFAULT 1,
            extra_bonus REAL DEFAULT 1.0,
            totheats INTEGER DEFAULT 1,
            FOREIGN KEY (event_code) REFERENCES events(event_code)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS lane_heats (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            event_no INTEGER,
            heat_no INTEGER,
            lane_no INTEGER,
            student_id TEXT,
            FOREIGN KEY (event_no) REFERENCES heats_program(event_no),
            FOREIGN KEY (student_id) REFERENCES participants(student_id)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS lane_finals (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            event_no INTEGER,
            heat_no INTEGER,
            lane_no INTEGER,
            student_id TEXT,
            FOREIGN KEY (event_no) REFERENCES finals_program(event_no),
            FOREIGN KEY (student_id) REFERENCES participants(student_id)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS semis_program (
            event_no INTEGER PRIMARY KEY,
            event_time TEXT,
            event_code TEXT,
            isfinal INTEGER DEFAULT 0,
            partbonus INTEGER DEFAULT 1,
            stdbonus INTEGER DEFAULT 1,
            recbonus INTEGER DEFAULT 1,
            extra_bonus REAL DEFAULT 1.0,
            totheats INTEGER DEFAULT 1,
            FOREIGN KEY (event_code) REFERENCES events(event_code)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS lane_semis (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            event_no INTEGER,
            heat_no INTEGER,
            lane_no INTEGER,
            student_id TEXT,
            result_time TEXT,
            position INTEGER,
            score INTEGER,
            FOREIGN KEY (event_no) REFERENCES semis_program(event_no),
            FOREIGN KEY (student_id) REFERENCES participants(student_id)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS teams (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            team_name TEXT,
            event_id INTEGER,
            FOREIGN KEY (event_id) REFERENCES events(id)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS team_members (
            team_id INTEGER,
            participant_id INTEGER,
            PRIMARY KEY (team_id, participant_id),
            FOREIGN KEY (team_id) REFERENCES teams(id) ON DELETE CASCADE,
            FOREIGN KEY (participant_id) REFERENCES participants(record_no) ON DELETE CASCADE
        )
    """)

    # =========================================================================
    # INSERT DEFAULT SYSTEM SETTINGS & DEFAULT GRADES (Using INSERT OR IGNORE)
    # =========================================================================
    
    default_settings = [
        ("school_name", "CHRISTIAN ALLIANCE CHENG WING GEE COLLEGE"),
        ("comp_title", "52th Sports Day"),
        ("school_year", "2026-2027"),
        ("heats_day", "2026-10-29"),
        ("finals_day", "2026-10-30"),
        ("std_score_heats", "1"),
        ("std_score_finals", "2"),
        ("record_break_heats", "3"),
        ("record_break_finals", "5"),
        ("record_even_heats", "2"),
        ("record_even_finals", "3"),
        ("bonus_participation", "1"),
        ("absence_penalty", "-1"),
        ("relay_multiplier", "2")
    ]

    default_grades = [
        ("Grade A", "Grade A"),
        ("Grade B", "Grade B"),
        ("Grade C", "Grade C")
    ]

    try:
        # Insert Settings
        cursor.executemany("""
            INSERT OR IGNORE INTO system_settings (setting_key, setting_value) 
            VALUES (?, ?)
        """, default_settings)

        # Insert Default Grades
        cursor.executemany("""
            INSERT OR IGNORE INTO grades (grade_code, grade_name) 
            VALUES (?, ?)
        """, default_grades)

        # Insert Default Position & Lane Settings
        default_pos_settings = [
            (1, 4, 10),
            (2, 5, 8),
            (3, 3, 6),
            (4, 6, 4),
            (5, 2, 3),
            (6, 7, 2),
            (7, 1, 1),
            (8, 8, 1)
        ]
        cursor.executemany("""
            INSERT OR IGNORE INTO position_lane_settings (position, lane_priority, position_score)
            VALUES (?, ?, ?)
        """, default_pos_settings)

    except sqlite3.IntegrityError as e:
        print(f"Ignored minor database constraints during init: {e}")
    except Exception as e:
        print(f"Notice during init: {e}")

    # 2. TURN STRICT CHECKS BACK ON FOR FUTURE OPERATIONS
    cursor.execute("PRAGMA foreign_keys = ON;")
    conn.commit()
    conn.close()

if __name__ == "__main__":
    init_database()
    print("Database schema successfully verified and updated.")
