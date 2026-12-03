import os
import sys
import subprocess

def create_windows_shortcut():
    # 1. Locate the User's Windows Desktop
    desktop = os.path.join(os.path.expanduser("~"), "Desktop")
    shortcut_path = os.path.join(desktop, "College Sportsday.lnk")
    
    # 2. Define App Target Paths
    target_py_file = r"D:\SportsDayApp_Project\SportsDayApp_20261202\SportsDayApp_20261202\src\main.py"
    working_directory = r"D:\SportsDayApp_Project\SportsDayApp_20261202\SportsDayApp_20261202\src"
    
    # Use pythonw.exe to run the app silently without a black CMD console hanging in the background
    pythonw_exe = sys.executable.lower().replace("python.exe", "pythonw.exe")
    
    # 3. Construct the native PowerShell Command to write the shortcut (.lnk) binary
    powershell_cmd = f'''
    $WshShell = New-Object -ComObject WScript.Shell;
    $Shortcut = $WshShell.CreateShortcut("{shortcut_path}");
    $Shortcut.TargetPath = "{pythonw_exe}";
    $Shortcut.Arguments = "`"{target_py_file}`"";
    $Shortcut.WorkingDirectory = "{working_directory}";
    $Shortcut.IconLocation = "shell32.dll, 24";  # Beautiful Windows Gold Trophy/Medal Icon
    $Shortcut.Description = "Launch College Sportsday App";
    $Shortcut.Save();
    '''
    
    try:
        subprocess.run(["powershell", "-NoProfile", "-Command", powershell_cmd], check=True)
        print(f"Success! 'College Sportsday' shortcut created on your Desktop.")
    except Exception as e:
        print(f"Failed to create shortcut automatically: {e}")

if __name__ == '__main__':
    create_windows_shortcut()
