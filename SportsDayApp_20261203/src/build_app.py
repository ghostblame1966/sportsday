import os
import subprocess

def build():
    print("🚀 Running compilation compiler...")
    
    script_path = os.path.join("src", "main.py")
    
    command = [
        "pyinstaller",
        "--noconfirm",
        "--onedir",       # Standard folder structure compilation
        "--windowed",     # Run application with command console hidden
        "--name=SportsDaySuite",
        "--add-data=data;data", # Bundles the data folder
        script_path
    ]
    
    print(f"📦 Executing compilation command: {' '.join(command)}")
    subprocess.run(command)
    print("✨ Compilation complete! standalone application is ready in the 'dist/SportsDaySuite' folder.")

if __name__ == "__main__":
    build()
