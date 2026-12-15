import random
import ast
import operator
import os
import subprocess
import webbrowser
import platform
import psutil
import ctypes
import shutil
from urllib.parse import quote_plus
from urllib.request import urlopen
from datetime import datetime

# Define allowed operators for safe evaluation
ALLOWED_OPERATORS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
    ast.USub: operator.neg,
    ast.UAdd: operator.pos
}


def safe_eval(node):
    if isinstance(node, ast.Constant):
        return node.value

    elif isinstance(node, ast.BinOp):
        left = safe_eval(node.left)
        right = safe_eval(node.right)

        op = ALLOWED_OPERATORS.get(type(node.op))

        if op:
            if isinstance(node.op, ast.Pow) and abs(right) > 10:
                raise ValueError("Exponent too large")

            return op(left, right)
        else:
            raise ValueError("Unsupported operation")

    elif isinstance(node, ast.UnaryOp):
        operand = safe_eval(node.operand)

        op = ALLOWED_OPERATORS.get(type(node.op))

        if op:
            return op(operand)
        else:
            raise ValueError("Unsupported operation")

    else:
        raise ValueError("Invalid calculation")


def safe_calculate(expression):
    expression = expression.strip()

    if not expression:
        raise ValueError("Empty expression")

    if len(expression) > 100:
       raise ValueError("Expression too long")

    tree = ast.parse(expression, mode="eval")
    result = safe_eval(tree.body)

    if type(result) not in (int, float):
        raise ValueError("Invalid result")

    if abs(result) > 10**12:
        raise ValueError("Result too large")

    return result

def press_volume_key(key):
    ctypes.windll.user32.keybd_event(key, 0, 0, 0)
    ctypes.windll.user32.keybd_event(key, 0, 2, 0)

def press_key_combo(*keys):
    for key in keys:
        ctypes.windll.user32.keybd_event(key, 0, 0, 0)

    for key in reversed(keys):
        ctypes.windll.user32.keybd_event(key, 0, 2, 0)

def start_jarvis():
    print("=" * 35)
    print("       J.A.R.V.I.S.")
    print("=" * 35)
    print("JARVIS is online!")
    print("Type 'help' to see commands.")
    print("Type 'exit' to shut down.")

    greetings = [
    "Hello boss! How can I help you?",
    "Welcome back, boss!",
    "At your service, Ansh!",
    "Systems ready. What's the plan?"
]

    while True:
        command = input("\nYou: ").strip().lower()

        if any(char.isdigit() for char in command) and any(
            op in command for op in ["+", "-", "*", "/", "%", "**"]
        ):
            try:
                result = safe_calculate(command)
                print(f"JARVIS: Result = {result}")
            except (ValueError, SyntaxError, ZeroDivisionError, TypeError, OverflowError):
                print("JARVIS: Invalid calculation.")
            continue    

        if any(word in command.split() for word in ["hello", "hi", "hey", "namaste"]):
            print("JARVIS:", random.choice(greetings))

        elif "date" in command and "time" in command:
            current_date = datetime.now().strftime("%d %B %Y")
            current_time = datetime.now().strftime("%I:%M %p")
            print(f"JARVIS: Today is {current_date} and the time is {current_time}.")

        elif "time" in command and "date" not in command:
            current_time = datetime.now().strftime("%I:%M %p")
            print(f"JARVIS: The current time is {current_time}.")

        elif "date" in command:
            current_date = datetime.now().strftime("%d %B %Y")
            print(f"JARVIS: Today's date is {current_date}.")

        elif "your name" in command or "who are you" in command:
            print("JARVIS: I am JARVIS, your personal AI assistant.")

        elif "who created you" in command or "who made you" in command:
            print("JARVIS: I was created by Ansh.")

        elif "how are you" in command or "how are things" in command:
            print("JARVIS: All systems operational, boss!")

        elif command == "calc":
            try:
                expression = input("JARVIS: Enter calculation: ")
                result = safe_calculate(expression)
                print(f"JARVIS: Result = {result}")

            except (ValueError, SyntaxError, ZeroDivisionError, TypeError, OverflowError):
                print("JARVIS: Invalid calculation.")

        elif "system info" in command or "pc information" in command:
            print("JARVIS: Here are your system details:")
            print("Operating System:", platform.system())
            print("OS Version:", platform.version())
            print("Machine:", platform.machine())
            print("Processor:", platform.processor())

        elif "battery" in command:
            try:
                battery = psutil.sensors_battery()

                if battery is None:
                    print("JARVIS: Battery information unavailable.")
                else:
                    print(f"JARVIS: Battery: {battery.percent}%")

                    if battery.power_plugged:
                        print("JARVIS: Charger connected.")
                    else:
                        print("JARVIS: Running on battery.")

            except Exception:
                print("JARVIS: Unable to retrieve battery information.")

        elif "cpu usage" in command:
            cpu = psutil.cpu_percent(interval=1)
            print(f"JARVIS: CPU usage is {cpu}%.")

        elif "ram usage" in command or "memory usage" in command:
            ram = psutil.virtual_memory()
            print(f"JARVIS: RAM usage is {ram.percent}%.")
            print(f"JARVIS: Available RAM is {ram.available / (1024**3):.2f} GB.")

        elif "disk usage" in command:
            try:
                for drive in ["C:\\", "D:\\"]:
                    usage = psutil.disk_usage(drive)

                    print(f"\nJARVIS: Drive {drive}")
                    print(f"Total: {usage.total / (1024 ** 3):.2f} GB")
                    print(f"Used: {usage.used / (1024 ** 3):.2f} GB")
                    print(f"Free: {usage.free / (1024 ** 3):.2f} GB")

            except OSError:
                print("JARVIS: Unable to retrieve disk information.")

        elif "uptime" in command or "pc running time" in command:
            boot_time = datetime.fromtimestamp(psutil.boot_time())
            uptime = datetime.now() - boot_time

            days = uptime.days
            hours, remainder = divmod(uptime.seconds, 3600)
            minutes = remainder // 60

            print(f"JARVIS: PC has been running for {days} days, {hours} hours and {minutes} minutes.")
        
        elif "volume up" in command or "increase volume" in command:
            press_volume_key(0xAF)
            print("JARVIS: Increasing volume.")

        elif "volume down" in command or "decrease volume" in command:
            press_volume_key(0xAE)
            print("JARVIS: Decreasing volume.")

        elif "unmute" in command:
            press_volume_key(0xAD)
            print("JARVIS: Toggling mute.")

        elif "mute" in command:
            press_volume_key(0xAD)
            print("JARVIS: Toggling mute.")

        elif "wifi status" in command or "wi-fi status" in command:
            try:
                result = subprocess.run(
                    ["netsh", "wlan", "show", "interfaces"],
                    capture_output=True,
                    text=True,
                    errors="replace",
                    check=True
                )

                output = result.stdout.lower()

                if "state" in output and "connected" in output:
                    print("JARVIS: Wi-Fi is connected.")

                elif "state" in output and "disconnected" in output:
                    print("JARVIS: Wi-Fi is disconnected.")

                else:
                    print("JARVIS: Wi-Fi status unavailable.")

            except (OSError, subprocess.SubprocessError):
                print("JARVIS: Unable to retrieve Wi-Fi status.")

        elif "internet status" in command or "check internet" in command:
            try:
                with urlopen(
                    "https://www.google.com/generate_204",
                    timeout=5
                ) as response:
                    print("JARVIS: Internet connection is working.")

            except Exception:
                print("JARVIS: Internet connection is unavailable.")

        elif "wifi name" in command or "network name" in command:
            try:
                result = subprocess.run(
                    ["netsh", "wlan", "show", "interfaces"],
                    capture_output=True,
                    text=True,
                    errors="replace",
                    check=True
                )

                wifi_name = None

                for line in result.stdout.splitlines():
                    line = line.strip()

                    if line.startswith("SSID") and not line.startswith("BSSID"):
                        wifi_name = line.split(":", 1)[1].strip()
                        break

                if wifi_name:
                    print(f"JARVIS: Connected Wi-Fi network is {wifi_name}.")

                else:
                    print("JARVIS: No Wi-Fi network is currently connected.")

            except (OSError, subprocess.SubprocessError):
                print("JARVIS: Unable to retrieve Wi-Fi name.")

        elif "search file" in command:
            search_name = input("JARVIS: Enter file name: ").strip()

            if not search_name:
                print("JARVIS: File name cannot be empty.")
                continue

            search_location = input(
                "JARVIS: Enter folder path to search in: "
            ).strip().strip('"')

            if os.path.isdir(search_location):
                found_files = []

                for root, dirs, files in os.walk(search_location):
                    for file in files:
                        if search_name.lower() in file.lower():
                            found_files.append(
                                os.path.join(root, file)
                            )

                if found_files:
                    print("JARVIS: Files found:")

                    for file_path in found_files:
                        print(file_path)

                else:
                    print("JARVIS: No matching files found.")

            else:
                print("JARVIS: Folder not found.")

        elif "search folder" in command:
            search_name = input("JARVIS: Enter folder name: ").strip()

        elif "create file" in command:
            file_name = input(
                "JARVIS: Enter file name (with .txt): "
            ).strip()

            file_location = input(
                "JARVIS: Enter folder location: "
            ).strip().strip('"')

            if (
                os.path.isdir(file_location)
                and file_name
                and os.path.basename(file_name) == file_name
                and file_name not in [".", ".."]
            ):
                new_file = os.path.join(
                    file_location,
                    file_name
                )

                try:
                    with open(new_file, "x", encoding="utf-8") as file:
                        file.write("")

                    print("JARVIS: File created successfully.")

                except FileExistsError:
                    print("JARVIS: File already exists.")
                    
                except OSError:
                    print("JARVIS: Unable to create the file.")

            else:
                print("JARVIS: Invalid file name or location.")

        elif "read file" in command:
            file_path = input(
                "JARVIS: Enter file path: "
            ).strip().strip('"')

            if os.path.isfile(file_path):
                try:
                    with open(file_path, "r", encoding="utf-8") as file:
                        content = file.read(5000)

                    print("JARVIS: File contents:")
                    print(content)

                except (OSError, UnicodeError):
                    print("JARVIS: Unable to read this file.")

            else:
                print("JARVIS: File not found.")

        elif "write to file" in command or "add text to file" in command:
            file_path = input(
                "JARVIS: Enter file path: "
            ).strip().strip('"')

            if os.path.isfile(file_path):
                content = input(
                    "JARVIS: Enter the text to add: "
                )

                try:
                    with open(file_path, "a", encoding="utf-8") as file:
                        file.write(content + "\n")

                    print("JARVIS: Text added successfully.")

                except OSError:
                    print("JARVIS: Unable to write to this file.")

            else:
                print("JARVIS: File not found.")

        elif "copy file" in command:
            source_path = input(
                "JARVIS: Enter source file path: "
            ).strip().strip('"')

            destination_folder = input(
                "JARVIS: Enter destination folder path: "
            ).strip().strip('"')

            if os.path.isfile(source_path) and os.path.isdir(destination_folder):
                destination_path = os.path.join(
                    destination_folder,
                    os.path.basename(source_path)
                )

                if os.path.exists(destination_path):
                    print("JARVIS: A file with this name already exists.")

                else:
                    try:
                        shutil.copy2(source_path, destination_path)
                        print("JARVIS: File copied successfully.")

                    except OSError:
                        print("JARVIS: Unable to copy the file.")

            else:
                print("JARVIS: Invalid source file or destination folder.")

        elif "move file" in command:
            source_path = input(
                "JARVIS: Enter source file path: "
            ).strip().strip('"')

            destination_folder = input(
                "JARVIS: Enter destination folder path: "
            ).strip().strip('"')

            if os.path.isfile(source_path) and os.path.isdir(destination_folder):
                destination_path = os.path.join(
                    destination_folder,
                    os.path.basename(source_path)
                )

                if os.path.exists(destination_path):
                    print("JARVIS: A file with this name already exists.")

                else:
                    try:
                        shutil.move(source_path, destination_path)
                        print("JARVIS: File moved successfully.")

                    except OSError:
                        print("JARVIS: Unable to move the file.")

            else:
                print("JARVIS: Invalid source file or destination folder.")

        elif "delete file" in command:
            file_path = input(
                "JARVIS: Enter file path to delete: "
            ).strip().strip('"')

            if os.path.isfile(file_path):
                confirmation = input(
                    "JARVIS: Are you sure? (yes/no): "
                ).strip().lower()

                if confirmation == "yes":
                    try:
                        os.remove(file_path)
                        print("JARVIS: File deleted successfully.")

                    except OSError:
                        print("JARVIS: Unable to delete the file.")

                else:
                    print("JARVIS: File deletion cancelled.")

            else:
                print("JARVIS: File not found.")

        elif "rename file" in command:
            file_path = input(
                "JARVIS: Enter current file path: "
            ).strip().strip('"')

            if os.path.isfile(file_path):
                new_name = input(
                    "JARVIS: Enter new file name: "
                ).strip()

                if new_name and os.path.basename(new_name) == new_name:
                    new_path = os.path.join(
                        os.path.dirname(file_path),
                        new_name
                    )

                    if os.path.exists(new_path):
                        print("JARVIS: A file with this name already exists.")

                    else:
                        try:
                            os.rename(file_path, new_path)
                            print("JARVIS: File renamed successfully.")

                        except OSError:
                            print("JARVIS: Unable to rename the file.")

                else:
                    print("JARVIS: Invalid file name.")

            else:
                print("JARVIS: File not found.")

        elif "list folder" in command or "show folder contents" in command:
            folder_path = input(
                "JARVIS: Enter folder path: "
            ).strip().strip('"')

            if os.path.isdir(folder_path):
                try:
                    contents = os.listdir(folder_path)

                    if contents:
                        print("JARVIS: Folder contents:")

                        for item in contents:
                            item_path = os.path.join(folder_path, item)

                            if os.path.isdir(item_path):
                                print(f"[FOLDER] {item}")
                            else:
                                print(f"[FILE] {item}")

                    else:
                        print("JARVIS: This folder is empty.")

                except OSError:
                    print("JARVIS: Unable to access this folder.")

            else:
                print("JARVIS: Folder not found.")

        elif "rename folder" in command:
            folder_path = input(
                "JARVIS: Enter current folder path: "
            ).strip().strip('"')

            if os.path.isdir(folder_path):
                new_name = input(
                    "JARVIS: Enter new folder name: "
                ).strip()

                if new_name and os.path.basename(new_name) == new_name:
                    new_path = os.path.join(
                        os.path.dirname(folder_path),
                        new_name
                    )

                    if os.path.exists(new_path):
                        print("JARVIS: A file or folder with this name already exists.")

                    else:
                        try:
                            os.rename(folder_path, new_path)
                            print("JARVIS: Folder renamed successfully.")

                        except OSError:
                            print("JARVIS: Unable to rename the folder.")

                else:
                    print("JARVIS: Invalid folder name.")

            else:
                print("JARVIS: Folder not found.")

        elif "search web" in command or "google search" in command:
            search_query = input(
                "JARVIS: What should I search for? "
            ).strip()

            if search_query:
                search_url = (
                    "https://www.google.com/search?q="
                    + quote_plus(search_query)
                )

                webbrowser.open(search_url)
                print("JARVIS: Searching the web.")

            else:
                print("JARVIS: Search query cannot be empty.")

        elif "open website" in command:
            website = input(
                "JARVIS: Enter website address: "
            ).strip()

            if website.startswith("https://") or website.startswith("http://"):
                webbrowser.open(website)
                print("JARVIS: Opening website.")

            else:
                print("JARVIS: Please enter a valid HTTP or HTTPS address.")

        elif "open task manager" in command:
            subprocess.Popen("taskmgr.exe")
            print("JARVIS: Opening Task Manager.")

        elif "open resource monitor" in command:
            subprocess.Popen("resmon.exe")
            print("JARVIS: Opening Resource Monitor.")

        elif "open control panel" in command:
            subprocess.Popen("control.exe")
            print("JARVIS: Opening Control Panel.")

        elif "open device manager" in command:
            subprocess.Popen("devmgmt.msc", shell=True)
            print("JARVIS: Opening Device Manager.")

        elif "open sound settings" in command:
            subprocess.Popen("start ms-settings:sound", shell=True)
            print("JARVIS: Opening Sound Settings.")

        elif "open bluetooth settings" in command:
            subprocess.Popen("start ms-settings:bluetooth", shell=True)
            print("JARVIS: Opening Bluetooth Settings.")

        elif "open display settings" in command:
            subprocess.Popen("start ms-settings:display", shell=True)
            print("JARVIS: Opening Display Settings.")

        elif "open network settings" in command:
            subprocess.Popen("start ms-settings:network-status", shell=True)
            print("JARVIS: Opening Network Settings.")

        elif "open personalization settings" in command:
            subprocess.Popen(
                "start ms-settings:personalization",
                shell=True
            )
            print("JARVIS: Opening Personalization Settings.")

        elif "open storage settings" in command:
            subprocess.Popen(
                "start ms-settings:storagesense",
                shell=True
            )
            print("JARVIS: Opening Storage Settings.")

        elif "lock pc" in command or "lock computer" in command:
            subprocess.Popen(
                "rundll32.exe user32.dll,LockWorkStation",
                shell=True
            )
            print("JARVIS: Locking your PC.")

        elif "open recycle bin" in command:
            subprocess.Popen(
                "explorer.exe shell:RecycleBinFolder"
            )
            print("JARVIS: Opening Recycle Bin.")

        elif "show desktop" in command or "minimize all windows" in command:
            press_key_combo(0x5B, 0x44)
            print("JARVIS: Showing Desktop.")

        elif "open task view" in command:
            press_key_combo(0x5B, 0x09)
            print("JARVIS: Opening Task View.")

        elif "minimize window" in command:
            press_key_combo(0x5B, 0x28)
            print("JARVIS: Minimizing active window.")

        elif "maximize window" in command:
            press_key_combo(0x5B, 0x26)
            print("JARVIS: Maximizing active window.")

        elif "switch window" in command or "switch between windows" in command:
            press_key_combo(0x12, 0x09)
            print("JARVIS: Switching between open windows.")

        elif "open quick settings" in command:
            press_key_combo(0x5B, 0x41)
            print("JARVIS: Opening Quick Settings.")

        elif "take screenshot" in command or "screenshot" in command:
            press_key_combo(0x5B, 0x10, 0x53)
            print("JARVIS: Opening screenshot tool.")

        elif "open notification center" in command or "show notifications" in command:
            press_key_combo(0x5B, 0x4E)
            print("JARVIS: Opening Notification Center.")
        
        elif "help" in command or "what can you do" in command:
            print("JARVIS: Available commands:")
            print("- hello")
            print("- time")
            print("- date")
            print("- your name")
            print("- who created you")
            print("- how are you")
            print("- calc")
            print("- help")
            print("- exit")
            print("- clear")
            print("- open folder")
            print("- open file")
            print("- system info")
            print("- pc information")
            print("- battery")
            print("- cpu usage")
            print("- ram usage")
            print("- disk usage")
            print("- storage information")
            print("- uptime")
            print("- pc running time")
            print("- volume up")
            print("- volume down")
            print("- mute")
            print("- unmute")
            print("- wifi status")
            print("- internet status")
            print("- wifi name")
            print("- search file")
            print("- search folder")
            print("- create folder")
            print("- create file")
            print("- read file")
            print("- write to file")
            print("- add text to file")
            print("- copy file")
            print("- move file")
            print("- delete file")
            print("- rename file")
            print("- list folder")
            print("- show folder contents")
            print("- rename folder")
            print("- search web")
            print("- open website")
            print("- google search")
            print("- open task manager")
            print("- open resource monitor")
            print("- open control panel")
            print("- open device manager")
            print("- open sound settings")
            print("- open bluetooth settings")
            print("- open display settings")
            print("- open network settings")
            print("- open personalization settings")
            print("- open storage settings")
            print("- lock pc")
            print("- open recycle bin")
            print("- show desktop")
            print("- open task view")
            print("- minimize all windows")
            print("- maximize window")
            print("- minimize window")
            print("- switch window")
            print("- switch between windows")
            print("- open quick settings")
            print("- take screenshot")
            print("- screenshot")
            print("- open notification center")
            print("- show notifications")
            print("- open notepad")
            print("- open calculator")
            print("- open paint")
            print("- open browser")
            print("open downloads")
            print("open documents")
            print("open desktop")
            print("open cmd")
            print("- open file explorer")
            print("- open youtube")
            print("- open google")
            print("- open gmail")
            print("- open spotify")
            print("- open settings")
            print("- open chrome")
            print("- open vscode")
            print("- open vs code")
            print("- open website")

        elif "open notepad" in command:
            subprocess.Popen("notepad.exe")
            print("JARVIS: Opening Notepad.")

        elif "open calculator" in command:
            subprocess.Popen("calc.exe")
            print("JARVIS: Opening Calculator.")

        elif "open paint" in command:
            subprocess.Popen("mspaint.exe")
            print("JARVIS: Opening Paint.")

        elif "open file explorer" in command:
            subprocess.Popen("explorer.exe")
            print("JARVIS: Opening File Explorer.")

        elif "open browser" in command:
            subprocess.Popen("start msedge", shell=True)
            print("JARVIS: Opening Microsoft Edge.")

        elif "open youtube" in command:
            webbrowser.open("https://www.youtube.com")
            print("JARVIS: Opening YouTube.")

        elif "open google" in command:
            webbrowser.open("https://www.google.com")
            print("JARVIS: Opening Google.")

        elif "open gmail" in command:
            webbrowser.open("https://mail.google.com")
            print("JARVIS: Opening Gmail.")

        elif "open spotify" in command:
            subprocess.Popen("start spotify:", shell=True)
            print("JARVIS: Opening Spotify app.")

        elif "open settings" in command:
            subprocess.Popen("start ms-settings:", shell=True)
            print("JARVIS: Opening Windows Settings.")

        elif "open chrome" in command:
            subprocess.Popen("start chrome", shell=True)
            print("JARVIS: Opening Google Chrome.")

        elif "open vscode" in command or "open vs code" in command:
            subprocess.Popen(
    r"C:\Users\asus\AppData\Local\Programs\Microsoft VS Code\Code.exe"
)
            print("JARVIS: Opening Visual Studio Code.")

        elif "open command prompt" in command or "open cmd" in command:
            subprocess.Popen("start cmd", shell=True)
            print("JARVIS: Opening Command Prompt.")


        elif "open downloads" in command:
            folder = os.path.join(os.path.expanduser("~"), "Downloads")

            try:
                os.startfile(folder)
                print("JARVIS: Opening Downloads folder.")

            except OSError:
                print("JARVIS: Unable to open Downloads folder.")

        elif "open documents" in command:
            folder = os.path.join(os.path.expanduser("~"), "Documents")

            try:
                os.startfile(folder)
                print("JARVIS: Opening Documents folder.")

            except OSError:
                print("JARVIS: Unable to open Documents folder.")

        elif "open desktop" in command:
            folder = os.path.join(os.path.expanduser("~"), "OneDrive", "Desktop")

            try:
                os.startfile(folder)
                print("JARVIS: Opening Desktop folder.")

            except OSError:
                print("JARVIS: Unable to open Desktop folder.")

        elif command == "open folder":
            folder_path = input(
                "JARVIS: Enter folder path: "
            ).strip().strip('"')

            if os.path.isdir(folder_path):
                try:
                    os.startfile(folder_path)
                    print("JARVIS: Opening folder.")

                except OSError:
                    print("JARVIS: Unable to open the folder.")

            else:
                print("JARVIS: Folder not found.")

        elif command == "open file":
            file_path = input(
                "JARVIS: Enter file path: "
            ).strip().strip('"')

            if os.path.isfile(file_path):
                try:
                    os.startfile(file_path)
                    print("JARVIS: Opening file.")

                except OSError:
                    print("JARVIS: Unable to open the file.")

            else:
                print("JARVIS: File not found.")

        elif command == "clear":
            os.system("cls")

        elif command in ["exit", "bye", "goodbye", "shutdown"]:
            print("JARVIS: Shutting down. Goodbye, boss!")
            break

        elif command == "":
            continue

        else:
            print("JARVIS: Sorry, I don't know that command yet.")


if __name__ == "__main__":
    start_jarvis()

