"""
FoxPro DBF Data Synchronization Module
Path: src/database/sync_foxpro.py
Sports Day Game Management System
Christian Alliance Cheng Wing Gee College
"""

import os
import sys
import struct
import sqlite3
from typing import Any, Dict, List, Optional, Tuple

# Fix module import paths so the script can run directly from any directory
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from src.database.connection import get_connection


# =============================================================================
# PURE-PYTHON BINARY DBF PARSER (Zero external dependencies)
# =============================================================================

def read_dbf_header_and_records(file_path: str, encoding: str = "cp950") -> Tuple[List[str], List[Dict[str, Any]]]:
    """
    Parses dBASE III / Visual FoxPro .DBF binary files directly.
    Returns: (list_of_field_names, list_of_record_dictionaries)
    """
    if not file_path or not os.path.isfile(file_path):
        return [], []

    records = []
    fields = []
    try:
        with open(file_path, "rb") as f:
            header_data = f.read(32)
            if len(header_data) < 32:
                return [], []

            num_records, header_len, record_len = struct.unpack("<4xIHH", header_data[:12])

            while True:
                field_data = f.read(32)
                if not field_data or field_data[0] == 0x0D:
                    break
                if len(field_data) < 32:
                    break

                name = field_data[:11].replace(b"\x00", b"").decode("ascii", errors="ignore").strip().lower()
                field_type = chr(field_data[11])
                field_len = field_data[16]
                fields.append((name, field_type, field_len))

            f.seek(header_len)
            field_names = [f[0] for f in fields]

            for _ in range(num_records):
                record_bytes = f.read(record_len)
                if not record_bytes or len(record_bytes) < record_len:
                    break

                # 0x2A '*' indicates deleted record in FoxPro/dBASE
                if record_bytes[0] == 0x2A:
                    continue

                rec_dict = {}
                offset = 1
                for name, f_type, length in fields:
                    val_bytes = record_bytes[offset : offset + length]
                    offset += length

                    try:
                        val_str = val_bytes.decode(encoding, errors="replace").strip()
                    except Exception:
                        val_str = val_bytes.decode("latin1", errors="replace").strip()

                    val_str = val_str.replace("\x00", "").strip()

                    if f_type in ("N", "F"):
                        if "." in val_str:
                            try:
                                val: Any = float(val_str)
                            except ValueError:
                                val = 0.0
                        else:
                            try:
                                val = int(val_str)
                            except ValueError:
                                val = 0
                    elif f_type == "L":
                        val = val_str.upper() in ("T", "Y", "1")
                    else:
                        val = val_str

                    rec_dict[name] = val

                records.append(rec_dict)

            return field_names, records
    except Exception as e:
        print(f"Error reading DBF {file_path}: {e}")
        return [], []


def get_bool(val: Any) -> int:
    """Safely converts legacy truthy values to integer boolean 1/0."""
    if isinstance(val, (int, float)):
        return 1 if val > 0 else 0
    if isinstance(val, str):
        return 1 if val.upper() in ("Y", "T", "1", "TRUE", "YES") else 0
    return 1 if val else 0


# =============================================================================
# SYNCHRONIZATION WORKER
# =============================================================================

class FoxProSyncWorker:
    def __init__(self, foxpro_dir: str):
        self.foxpro_dir = foxpro_dir
        self.logs: List[str] = []

    def log(self, message: str):
        self.logs.append(message)

    def find_file(self, exact_name: str, fallback_candidates: Optional[List[str]] = None) -> Optional[str]:
        """Finds a file case-insensitively in the target directory."""
        if not os.path.isdir(self.foxpro_dir):
            return None

        candidates = [exact_name] + (fallback_candidates or [])
        file_map = {f.lower(): f for f in os.listdir(self.foxpro_dir)}

        for cand in candidates:
            cand_lower = cand.lower()
            if not cand_lower.endswith(".dbf"):
                cand_lower += ".dbf"
            if cand_lower in file_map:
                return os.path.join(self.foxpro_dir, file_map[cand_lower])

        return None

    def ensure_schema(self, conn: sqlite3.Connection):
        """Ensures all target SQLite tables and columns exist before syncing."""
        cursor = conn.cursor()

        # 1. Houses Table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS houses (
                house_code TEXT PRIMARY KEY,
                house_name TEXT,
                total_score INTEGER DEFAULT 0
            )
        """)

        # 2. Participants Table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS participants (
                student_id TEXT PRIMARY KEY,
                id_no TEXT,
                english_name TEXT,
                chinese_name TEXT,
                class_name TEXT,
                class_no INTEGER,
                gender TEXT,
                grade TEXT,
                house_code TEXT
            )
        """)

        cursor.execute("PRAGMA table_info(participants)")
        p_cols = [c[1].lower() for c in cursor.fetchall()]
        if "id_no" not in p_cols:
            cursor.execute("ALTER TABLE participants ADD COLUMN id_no TEXT")

        # 3. Events Table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                event_code TEXT UNIQUE,
                event_name TEXT,
                event_type TEXT,
                grade TEXT,
                event_sex TEXT,
                track_field TEXT,
                set_lane INTEGER DEFAULT 1,
                class_score INTEGER DEFAULT 1,
                house_score INTEGER DEFAULT 1,
                self_score INTEGER DEFAULT 1,
                record_athlete TEXT,
                record_house TEXT,
                record_year TEXT,
                record_holder TEXT,
                standard_score TEXT
            )
        """)

        cursor.execute("PRAGMA table_info(events)")
        e_cols = [c[1].lower() for c in cursor.fetchall()]
        columns_to_add = {
            "track_field": "TEXT DEFAULT 'T'",
            "set_lane": "INTEGER DEFAULT 1",
            "class_score": "INTEGER DEFAULT 1",
            "house_score": "INTEGER DEFAULT 1",
            "self_score": "INTEGER DEFAULT 1",
            "record_athlete": "TEXT DEFAULT NULL",
            "record_house": "TEXT DEFAULT NULL",
            "record_year": "TEXT DEFAULT NULL",
            "record_holder": "TEXT DEFAULT NULL",
            "standard_score": "TEXT DEFAULT NULL"
        }
        for col, col_def in columns_to_add.items():
            if col not in e_cols:
                cursor.execute(f"ALTER TABLE events ADD COLUMN {col} {col_def}")

        # 4. Scheduling Tables
        for tbl in ("heats_program", "finals_program"):
            cursor.execute(f"""
                CREATE TABLE IF NOT EXISTS {tbl} (
                    event_no INTEGER PRIMARY KEY,
                    event_time TEXT,
                    event_code TEXT,
                    isfinal INTEGER DEFAULT 0,
                    partbonus INTEGER DEFAULT 1,
                    stdbonus INTEGER DEFAULT 1,
                    recbonus INTEGER DEFAULT 1,
                    extra_bonus REAL DEFAULT 1.0,
                    totheats INTEGER DEFAULT 1
                )
            """)

            cursor.execute(f"PRAGMA table_info({tbl})")
            tbl_cols = [c[1].lower() for c in cursor.fetchall()]
            columns_to_ensure = {
                "isfinal": "INTEGER DEFAULT 0",
                "partbonus": "INTEGER DEFAULT 1",
                "stdbonus": "INTEGER DEFAULT 1",
                "recbonus": "INTEGER DEFAULT 1",
                "totheats": "INTEGER DEFAULT 1"
            }
            for col, col_def in columns_to_ensure.items():
                if col not in tbl_cols:
                    cursor.execute(f"ALTER TABLE {tbl} ADD COLUMN {col} {col_def}")

        # 5. Lane Distribution Tables
        for tbl in ("lane_heats", "lane_finals"):
            cursor.execute(f"""
                CREATE TABLE IF NOT EXISTS {tbl} (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    event_no INTEGER,
                    heat_no INTEGER,
                    lane_no INTEGER,
                    student_id TEXT,
                    position INTEGER DEFAULT NULL,
                    record TEXT DEFAULT NULL,
                    score INTEGER DEFAULT NULL,
                    comment TEXT DEFAULT NULL
                )
            """)
            cursor.execute(f"PRAGMA table_info({tbl})")
            lh_cols = [c[1].lower() for c in cursor.fetchall()]
            lh_cols_add = {
                "position": "INTEGER DEFAULT NULL",
                "record": "TEXT DEFAULT NULL",
                "score": "INTEGER DEFAULT NULL",
                "comment": "TEXT DEFAULT NULL"
            }
            for col, col_def in lh_cols_add.items():
                if col not in lh_cols:
                    cursor.execute(f"ALTER TABLE {tbl} ADD COLUMN {col} {col_def}")

        conn.commit()

    def sync_houses(self, conn: sqlite3.Connection):
        file_path = self.find_file("SYSHOUSE.dbf", ["houses", "house"])
        if not file_path:
            return

        _, records = read_dbf_header_and_records(file_path)
        cursor = conn.cursor()
        count = 0

        for r in records:
            code = str(r.get("house_code") or r.get("house") or "").strip()
            name = str(r.get("house_name") or code).strip()
            if not code:
                continue

            cursor.execute("""
                INSERT INTO houses (house_code, house_name)
                VALUES (?, ?)
                ON CONFLICT(house_code) DO UPDATE SET house_name=excluded.house_name
            """, (code, name))
            count += 1

        conn.commit()
        self.log(f"• Houses: {count} records synced from {os.path.basename(file_path)}")

    def sync_participants(self, conn: sqlite3.Connection):
        file_path = self.find_file("STUDENT.dbf", ["students", "athletes", "participants"])
        if not file_path:
            return

        _, records = read_dbf_header_and_records(file_path)
        cursor = conn.cursor()
        count = 0

        for r in records:
            hkid = str(r.get("hkid") or "").strip()
            idno = str(r.get("idno") or "").strip()
            ename = str(r.get("ename") or "").strip()
            cname = str(r.get("cname") or "").strip()
            cls_name = str(r.get("class") or "").strip()
            c_no_raw = r.get("no")
            gender = str(r.get("sex") or "").strip()
            house = str(r.get("house") or "").strip()
            grade = str(r.get("grade") or "").strip()

            student_id = hkid if hkid else idno
            if not student_id:
                continue

            try:
                c_no_int = int(c_no_raw) if c_no_raw is not None and str(c_no_raw).strip() != "" else None
            except ValueError:
                c_no_int = None

            cursor.execute("""
                INSERT INTO participants (student_id, id_no, english_name, chinese_name, class_name, class_no, gender, grade, house_code)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(student_id) DO UPDATE SET
                    id_no=excluded.id_no,
                    english_name=excluded.english_name,
                    chinese_name=excluded.chinese_name,
                    class_name=excluded.class_name,
                    class_no=excluded.class_no,
                    gender=excluded.gender,
                    grade=excluded.grade,
                    house_code=excluded.house_code
            """, (student_id, idno, ename, cname, cls_name, c_no_int, gender, grade, house))
            count += 1

        conn.commit()
        self.log(f"• Participants: {count} records synced from {os.path.basename(file_path)}")

    def sync_events(self, conn: sqlite3.Connection):
        file_path = self.find_file("SYSCODES.dbf", ["events", "event"])
        if not file_path:
            return

        _, records = read_dbf_header_and_records(file_path)
        cursor = conn.cursor()
        count = 0

        for r in records:
            r_lower = {k.lower(): v for k, v in r.items()}

            code = str(r_lower.get("event_code") or r_lower.get("code") or "").strip()
            name = str(r_lower.get("event_name") or r_lower.get("name") or code).strip()
            grade = str(r_lower.get("grade") or "").strip()
            raw_type = str(r_lower.get("trackfield") or r_lower.get("track_field") or r_lower.get("tf") or "").strip()
            sex = str(r_lower.get("event_sex") or r_lower.get("sex") or "").strip()

            # Record & Standard fields mapping (Holder, House, R_YEAR -> record_year, RECORD -> record_holder, STANDARD -> standard_score)
            holder = r_lower.get("holder") or r_lower.get("record_athlete")
            house = r_lower.get("house") or r_lower.get("record_house")
            recyear = r_lower.get("r_year") or r_lower.get("recyear") or r_lower.get("recordyear") or r_lower.get("record_year")
            record_best = r_lower.get("record") or r_lower.get("record_holder")
            standard = r_lower.get("standard") or r_lower.get("standard_score")

            # Score configurations & track_field toggles (SETLANE -> set_lane, CLASSSCORE -> class_score, HOUSESCORE -> house_score, SELFSCORE -> self_score)
            setlane = r_lower.get("setlane") or r_lower.get("set_lane")
            classscore = r_lower.get("classscore") or r_lower.get("class_score") or r_lower.get("class_sc")
            housescore = r_lower.get("housescore") or r_lower.get("house_score") or r_lower.get("house_sc")
            selfscore = r_lower.get("selfscore") or r_lower.get("self_score") or r_lower.get("self_sc")

            if any(t in (raw_type + code).upper() for t in ["TRACK", "100M", "200M", "400M", "800M", "1500M", "RELAY", "HURDLE", "M"]):
                ev_type = "Track"
                tf_code = "T"
            else:
                ev_type = "Field"
                tf_code = "F"

            if not code:
                continue

            setlane_val = get_bool(setlane) if setlane is not None else 1
            classscore_val = get_bool(classscore) if classscore is not None else 1
            housescore_val = get_bool(housescore) if housescore is not None else 1
            selfscore_val = get_bool(selfscore) if selfscore is not None else 1

            cursor.execute("""
                INSERT INTO events (
                    event_code, event_name, event_type, grade, event_sex, 
                    track_field, set_lane, class_score, house_score, self_score,
                    record_athlete, record_house, record_year, record_holder, standard_score
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(event_code) DO UPDATE SET
                    event_name=excluded.event_name,
                    event_type=excluded.event_type,
                    grade=excluded.grade,
                    event_sex=excluded.event_sex,
                    track_field=excluded.track_field,
                    set_lane=excluded.set_lane,
                    class_score=excluded.class_score,
                    house_score=excluded.house_score,
                    self_score=excluded.self_score,
                    record_athlete=excluded.record_athlete,
                    record_house=excluded.record_house,
                    record_year=excluded.record_year,
                    record_holder=excluded.record_holder,
                    standard_score=excluded.standard_score
            """, (
                code, name, ev_type, grade, sex, 
                tf_code, setlane_val, classscore_val, housescore_val, selfscore_val,
                holder, house, recyear, record_best, standard
            ))
            count += 1

        conn.commit()
        self.log(f"• Events: {count} records synced thoroughly from {os.path.basename(file_path)}")

    def sync_scheduling(self, conn: sqlite3.Connection):
        schedule_specs = [
            ("heats_program", "PRGMHEAT.dbf", ["heats_prog", "heats_sched"]),
            ("finals_program", "PRGMFNL.dbf", ["finals_prog", "finals_sched"])
        ]

        cursor = conn.cursor()

        for dest_tbl, main_file, alt_files in schedule_specs:
            file_path = self.find_file(main_file, alt_files)
            if not file_path:
                continue

            _, records = read_dbf_header_and_records(file_path)
            cursor.execute(f"DELETE FROM {dest_tbl}")
            count = 0

            for r in records:
                r_lower = {k.lower(): v for k, v in r.items()}

                ev_num = r_lower.get("event_num") or r_lower.get("event_no") or (count + 1)
                ev_time = str(r_lower.get("event_time") or "09:00").strip()
                ev_code = str(r_lower.get("event_code") or "").strip()
                totheats = int(r_lower.get("totheats") or r_lower.get("total_heats") or r_lower.get("totalheats") or r_lower.get("tot_heats") or 1)

                # Pull values directly from legacy FoxPro fields without overriding them with events table defaults
                is_final = get_bool(r_lower.get("isfinal"))
                partbonus = get_bool(r_lower.get("partbonus"))
                stdbonus = get_bool(r_lower.get("stdbonus"))
                recbonus = get_bool(r_lower.get("recbonus"))

                try:
                    bonusx = float(r_lower.get("bonusx") or 1.0)
                except ValueError:
                    bonusx = 1.0

                cursor.execute(f"""
                    INSERT INTO {dest_tbl} (
                        event_no, event_time, event_code, isfinal, 
                        totheats, partbonus, stdbonus, 
                        recbonus, extra_bonus
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (int(ev_num), ev_time, ev_code, is_final, totheats, partbonus, stdbonus, recbonus, bonusx))
                count += 1

            conn.commit()
            self.log(f"• Event Scheduling ({dest_tbl}): {count} records synced with Event Management configurations from {os.path.basename(file_path)}")

    def sync_lane_distribution(self, conn: sqlite3.Connection):
        cursor = conn.cursor()
        cursor.execute("SELECT id_no, student_id FROM participants WHERE id_no IS NOT NULL AND id_no != ''")
        idno_to_student_id = {str(row[0]).strip(): str(row[1]).strip() for row in cursor.fetchall()}

        lane_specs = [
            ("lane_heats", "LANEHEAT.dbf", ["heats_lane", "lane_heat"]),
            ("lane_finals", "LANEFNL.dbf", ["finals_lane", "lane_final"])
        ]

        for dest_tbl, main_file, alt_files in lane_specs:
            file_path = self.find_file(main_file, alt_files)
            if not file_path:
                continue

            _, records = read_dbf_header_and_records(file_path)
            cursor.execute(f"DELETE FROM {dest_tbl}")
            count = 0

            for r in records:
                r_lower = {k.lower(): v for k, v in r.items()}

                ev_num = r_lower.get("event_num") or r_lower.get("event_no") or 0
                heat_num = r_lower.get("heat_num") or r_lower.get("heat_no") or 1
                lane_no = r_lower.get("lane_no") or r_lower.get("lane") or 1
                legacy_idno = str(r_lower.get("idno") or "").strip()

                position = r_lower.get("position") or r_lower.get("pos") or r_lower.get("rank")
                record = r_lower.get("record") or r_lower.get("rec") or r_lower.get("result")
                score = r_lower.get("score") or r_lower.get("pts") or r_lower.get("points") or r_lower.get("tot_scores")
                comment = r_lower.get("remarks") or r_lower.get("comment") or r_lower.get("remark") or r_lower.get("note")

                student_id = idno_to_student_id.get(legacy_idno, legacy_idno)
                if not student_id or student_id in ("--", "0"):
                    student_id = None

                cursor.execute(f"""
                    INSERT INTO {dest_tbl} (event_no, heat_no, lane_no, student_id, position, record, score, comment)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """, (int(ev_num), int(heat_num), int(lane_no), student_id, position, record, score, comment))
                count += 1

            conn.commit()
            self.log(f"• Lane Distribution ({dest_tbl}): {count} records synced thoroughly from {os.path.basename(file_path)}")


# =============================================================================
# ENTRY FUNCTION CALLED BY school_setup_view.py & CLI
# =============================================================================

def sync_from_foxpro(directory: str) -> Tuple[bool, str]:
    if not os.path.isdir(directory):
        return False, f"Folder not found: {directory}"

    worker = FoxProSyncWorker(directory)
    conn = get_connection()
    cursor = conn.cursor()

    try:
        cursor.execute("PRAGMA foreign_keys = OFF;")

        worker.ensure_schema(conn)
        worker.sync_houses(conn)
        worker.sync_events(conn)
        worker.sync_participants(conn)
        worker.sync_scheduling(conn)
        worker.sync_lane_distribution(conn)

        if not worker.logs:
            return True, "No compatible FoxPro DBF files were found in the selected folder."

        cursor.execute("PRAGMA foreign_keys = ON;")
        conn.commit()

        summary = "\n".join(worker.logs)
        return True, summary
    except Exception as e:
        import traceback
        return False, f"{str(e)}\n\n{traceback.format_exc()}"
    finally:
        conn.close()


if __name__ == "__main__":
    print("=== FoxPro Synchronization CLI Test ===")
    target_dir = input("Enter FoxPro DBF directory path: ").strip()
    if target_dir:
        success, msg = sync_from_foxpro(target_dir)
        print("\n" + ("SUCCESS:" if success else "FAILED:"))
        print(msg)
