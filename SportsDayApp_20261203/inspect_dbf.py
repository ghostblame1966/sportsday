import os
import struct

def parse_dbf_schema(filepath):
    """Dependency-free binary parser for dBase/FoxPro .DBF files."""
    try:
        with open(filepath, 'rb') as f:
            header = f.read(32)
            if len(header) < 32:
                return None, "Invalid DBF file (too short)"
                
            # Bytes 4-7: Number of records (32-bit unsigned integer)
            num_records = struct.unpack('<I', header[4:8])[0]
            # Bytes 8-9: Length of header (16-bit unsigned integer)
            header_len = struct.unpack('<H', header[8:10])[0]
            
            # Read descriptor bytes
            descriptor_bytes = f.read(header_len - 32)
            
            fields = []
            # Each field descriptor is exactly 32 bytes
            num_fields = (header_len - 33) // 32
            
            for i in range(num_fields):
                offset = i * 32
                desc = descriptor_bytes[offset:offset+32]
                if len(desc) < 32 or desc[0] == 0x0D:
                    break
                    
                # Field Name: Bytes 0-10, null-terminated/space-padded
                name_bytes = desc[0:11]
                name = name_bytes.split(b'\x00')[0].decode('ascii', errors='ignore').strip()
                if not name:
                    continue
                    
                # Field Type: Byte 11 (C=Char, N=Numeric, D=Date, L=Logical, M=Memo, etc.)
                ftype = chr(desc[11])
                # Field Length: Byte 16
                flen = desc[16]
                
                fields.append((name, ftype, flen))
                
            return num_records, fields
    except Exception as e:
        return None, str(e)

def main():
    print("=== PURE PYTHON FOXPRO DBF SCHEMAS INSPECTOR ===")
    print("No external dependencies required (no pip, no dbfread)!")
    print("------------------------------------------------\n")
    
    foxpro_dir = input("Please enter the full path to your old FoxPro folder (e.g., D:\\FoxProApp\\DATA): ").strip()
    # Clean up double-quotes if user dragged and dropped folder
    foxpro_dir = foxpro_dir.strip('"').strip("'")

    if not os.path.exists(foxpro_dir):
        print("\n❌ Directory not found! Please check the drive letter and spelling.")
        input("\nPress Enter to exit...")
        exit()

    output_lines = [
        "=== LEGACY FOXPRO DATABASE SCHEMA REPORT ===",
        f"Target Folder: {foxpro_dir}",
        "Generated using pure Python binary parser."
    ]

    dbf_files = [f for f in os.listdir(foxpro_dir) if f.upper().endswith('.DBF')]

    if not dbf_files:
        print("\n❌ No .DBF files found in that directory.")
        input("\nPress Enter to exit...")
        exit()

    print(f"\n🔍 Found {len(dbf_files)} tables. Parsing raw binary structures...")

    for dbf_file in dbf_files:
        file_path = os.path.join(foxpro_dir, dbf_file)
        result = parse_dbf_schema(file_path)
        
        if result[0] is None:
            output_lines.append(f"\n⚠️ Failed to read {dbf_file.upper()}: {result[1]}")
            continue
            
        num_records, fields = result
        output_lines.append(f"\n\n==========================================")
        output_lines.append(f"TABLE: {dbf_file.upper()}  (Records Count: {num_records})")
        output_lines.append(f"==========================================")
        
        for name, ftype, flen in fields:
            output_lines.append(f"  Field: {name:<11} | Type: {ftype:<3} | Length: {flen}")

    desktop = os.path.join(os.path.expanduser("~"), "Desktop")
    out_file = os.path.join(desktop, "foxpro_schema_report.txt")

    try:
        with open(out_file, "w", encoding="utf-8") as f:
            f.write("\n".join(output_lines))
        print(f"\n✨ Success! Schema report saved to your Desktop as: foxpro_schema_report.txt")
    except Exception as e:
        out_file = "foxpro_schema_report.txt"
        with open(out_file, "w", encoding="utf-8") as f:
            f.write("\n".join(output_lines))
        print(f"\n✨ Success! Schema report saved in your current folder as: {out_file}")

    print("\nPlease open this text file, copy all the content, and paste it here.")
    input("\nPress Enter to exit...")

if __name__ == "__main__":
    main()
