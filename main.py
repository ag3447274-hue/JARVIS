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
import win32com.client
from urllib.parse import quote_plus
from urllib.request import urlopen
from datetime import datetime


# ======================================================
# SETTINGS
# ======================================================

VSCODE_PATH = r"C:\Users\asus\AppData\Local\Programs\Microsoft VS Code\Code.exe"
DRIVES_TO_CHECK = ["C:\\", "D:\\"]


# ======================================================
# VOICE
# ======================================================

VOICE_ENABLED = True

try:
    speaker = win32com.client.Dispatch("SAPI.SpVoice")
    speaker.Rate = 0
except Exception:
    speaker = None
    VOICE_ENABLED = False
    print("JARVIS: Voice engine could not start. Running in text mode.")


def speak(text):
    """Print JARVIS's reply and also speak it aloud (if voice is on)."""
    print("JARVIS:", text)

    if VOICE_ENABLED and speaker is not None:
        try:
            speaker.Speak(text)
        except Exception:
            print("JARVIS: (Voice error - continuing in text mode.)")


def set_voice(enabled):
    """Turn voice on or off. Returns True if voice is now on."""
    global VOICE_ENABLED
    VOICE_ENABLED = bool(enabled) and speaker is not None
    return VOICE_ENABLED 


# ======================================================
# SAFE CALCULATOR
# ======================================================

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


# ======================================================
# KEYBOARD HELPERS
# ======================================================

def press_volume_key(key):
    ctypes.windll.user32.keybd_event(key, 0, 0, 0)
    ctypes.windll.user32.keybd_event(key, 0, 2, 0)


def press_key_combo(*keys):
    for key in keys:
        ctypes.windll.user32.keybd_event(key, 0, 0, 0)

    for key in reversed(keys):
        ctypes.windll.user32.keybd_event(key, 0, 2, 0)


# ======================================================
# DISK USAGE HELPER
# ======================================================

def show_disk_usage():
    found_drive = False

    for drive in DRIVES_TO_CHECK:
        try:
            usage = psutil.disk_usage(drive)
        except OSError:
            continue

        found_drive = True
        total = usage.total / (1024 ** 3)
        used = usage.used / (1024 ** 3)
        free = usage.free / (1024 ** 3)

        print(f"\nDrive {drive}")
        print(f"Total: {total:.2f} GB")
        print(f"Used: {used:.2f} GB")
        print(f"Free: {free:.2f} GB")

        speak(f"Drive {drive[0]} has {free:.1f} GB free out of {total:.1f} GB.")

    if not found_drive:
        speak("Unable to retrieve disk information.")


# ======================================================
# HELP LIST
# ======================================================

HELP_COMMANDS = [
    "hello",
    "time",
    "date",
    "your name",
    "who created you",
    "how are you",
    "calc",
    "help",
    "exit",
    "clear",
    "voice on",
    "voice off",
    "open folder",
    "open file",
    "system info",
    "pc information",
    "battery",
    "cpu usage",
    "ram usage",
    "disk usage",
    "storage information",
    "uptime",
    "pc running time",
    "volume up",
    "volume down",
    "mute",
    "unmute",
    "wifi status",
    "internet status",
    "wifi name",
    "search file",
    "search folder",
    "create folder",
    "create file",
    "read file",
    "write to file",
    "add text to file",
    "copy file",
    "move file",
    "delete file",
    "rename file",
    "list folder",
    "show folder contents",
    "rename folder",
    "search web",
    "open website",
    "google search",
    "open task manager",
    "open resource monitor",
    "open control panel",
    "open device manager",
    "open sound settings",
    "open bluetooth settings",
    "open display settings",
    "open network settings",
    "open personalization settings",
    "open storage settings",
    "lock pc",
    "open recycle bin",
    "show desktop",
    "open task view",
    "minimize all windows",
    "maximize window",
    "minimize window",
    "switch window",
    "switch between windows",
    "open quick settings",
    "take screenshot",
    "screenshot",
    "open notification center",
    "show notifications",
    "open notepad",
    "open calculator",
    "open paint",
    "open browser",
    "open downloads",
    "open documents",
    "open desktop",
    "open cmd",
    "open file explorer",
    "open youtube",
    "open google",
    "open gmail",
    "open spotify",
    "open settings",
    "open chrome",
    "open vscode",
    "open vs code",
]


# ======================================================
# MAIN JARVIS LOOP
# ======================================================

def start_jarvis():
    print("=" * 35)
    print("       J.A.R.V.I.S.")
    print("=" * 35)
    speak("JARVIS is online!")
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

        # ---------- Quick calculator (e.g. 2+2*5) ----------
        if any(char.isdigit() for char in command) and any(
            op in command for op in ["+", "-", "*", "/", "%", "**"]
        ):
            try:
                result = safe_calculate(command)
                speak(f"Result = {result}")
            except (ValueError, SyntaxError, ZeroDivisionError, TypeError, OverflowError):
                speak("Invalid calculation.")
            continue

        # ---------- Greetings and basic talk ----------
        if any(word in command.split() for word in ["hello", "hi", "hey", "namaste"]):
            speak(random.choice(greetings))

        elif "voice off" in command:
            set_voice(False)
            print("JARVIS: Voice turned off. Text mode only.")

        elif "voice on" in command:
            if set_voice(True):
                speak("Voice turned on.")
            else:
                print("JARVIS: Voice engine is not available.")

        # NOTE: uptime must come BEFORE the time/date checks,
        # because the word "uptime" contains "time".
        elif "uptime" in command or "pc running time" in command:
            boot_time = datetime.fromtimestamp(psutil.boot_time())
            uptime = datetime.now() - boot_time

            days = uptime.days
            hours, remainder = divmod(uptime.seconds, 3600)
            minutes = remainder // 60

            speak(f"PC has been running for {days} days, {hours} hours and {minutes} minutes.")

        elif "date" in command and "time" in command:
            current_date = datetime.now().strftime("%d %B %Y")
            current_time = datetime.now().strftime("%I:%M %p")
            speak(f"Today is {current_date} and the time is {current_time}.")

        elif "time" in command and "date" not in command:
            current_time = datetime.now().strftime("%I:%M %p")
            speak(f"The current time is {current_time}.")

        elif "date" in command:
            current_date = datetime.now().strftime("%d %B %Y")
            speak(f"Today's date is {current_date}.")

        elif "your name" in command or "who are you" in command:
            speak("I am JARVIS, your personal AI assistant.")

        elif "who created you" in command or "who made you" in command:
            speak("I was created by Ansh.")

        elif "how are you" in command or "how are things" in command:
            speak("All systems operational, boss!")

        elif command == "calc":
            try:
                expression = input("JARVIS: Enter calculation: ")
                result = safe_calculate(expression)
                speak(f"Result = {result}")

            except (ValueError, SyntaxError, ZeroDivisionError, TypeError, OverflowError):
                speak("Invalid calculation.")

        # ---------- System information ----------
        elif "system info" in command or "pc information" in command:
            speak("Here are your system details:")
            print("Operating System:", platform.system())
            print("OS Version:", platform.version())
            print("Machine:", platform.machine())
            print("Processor:", platform.processor())

        elif "battery" in command:
            try:
                battery = psutil.sensors_battery()

                if battery is None:
                    speak("Battery information unavailable.")
                else:
                    speak(f"Battery: {battery.percent}%")

                    if battery.power_plugged:
                        speak("Charger connected.")
                    else:
                        speak("Running on battery.")

            except Exception:
                speak("Unable to retrieve battery information.")

        elif "cpu usage" in command:
            cpu = psutil.cpu_percent(interval=1)
            speak(f"CPU usage is {cpu}%.")

        elif "ram usage" in command or "memory usage" in command:
            ram = psutil.virtual_memory()
            speak(f"RAM usage is {ram.percent}%.")
            speak(f"Available RAM is {ram.available / (1024**3):.2f} GB.")

        elif "disk usage" in command or "storage information" in command:
            show_disk_usage()

        # ---------- Volume ----------
        elif "volume up" in command or "increase volume" in command:
            press_volume_key(0xAF)
            speak("Increasing volume.")

        elif "volume down" in command or "decrease volume" in command:
            press_volume_key(0xAE)
            speak("Decreasing volume.")

        elif "unmute" in command:
            press_volume_key(0xAD)
            speak("Toggling mute.")

        elif "mute" in command:
            press_volume_key(0xAD)
            speak("Toggling mute.")

        # ---------- Network ----------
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
                    speak("Wi-Fi is connected.")

                elif "state" in output and "disconnected" in output:
                    speak("Wi-Fi is disconnected.")

                else:
                    speak("Wi-Fi status unavailable.")

            except (OSError, subprocess.SubprocessError):
                speak("Unable to retrieve Wi-Fi status.")

        elif "internet status" in command or "check internet" in command:
            try:
                with urlopen(
                    "https://www.google.com/generate_204",
                    timeout=5
                ) as response:
                    speak("Internet connection is working.")

            except Exception:
                speak("Internet connection is unavailable.")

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
                    speak(f"Connected Wi-Fi network is {wifi_name}.")

                else:
                    speak("No Wi-Fi network is currently connected.")

            except (OSError, subprocess.SubprocessError):
                speak("Unable to retrieve Wi-Fi name.")

        # ---------- Files and folders ----------
        elif "search file" in command:
            search_name = input("JARVIS: Enter file name: ").strip()

            if not search_name:
                speak("File name cannot be empty.")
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
                    speak("Files found:")

                    for file_path in found_files:
                        print(file_path)

                else:
                    speak("No matching files found.")

            else:
                speak("Folder not found.")

        elif "search folder" in command:
            search_name = input("JARVIS: Enter folder name: ").strip()

            if not search_name:
                speak("Folder name cannot be empty.")
                continue

            search_location = input(
                "JARVIS: Enter folder path to search in: "
            ).strip().strip('"')

            if os.path.isdir(search_location):
                found_folders = []

                for root, dirs, files in os.walk(search_location):
                    for folder in dirs:
                        if search_name.lower() in folder.lower():
                            found_folders.append(
                                os.path.join(root, folder)
                            )

                if found_folders:
                    speak("Folders found:")

                    for folder_path in found_folders:
                        print(folder_path)

                else:
                    speak("No matching folders found.")

            else:
                speak("Folder not found.")

        elif "create folder" in command:
            folder_name = input("JARVIS: Enter folder name: ").strip()

            folder_location = input(
                "JARVIS: Enter location where the folder should be created: "
            ).strip().strip('"')

            if (
                os.path.isdir(folder_location)
                and folder_name
                and os.path.basename(folder_name) == folder_name
                and folder_name not in [".", ".."]
            ):
                new_folder = os.path.join(folder_location, folder_name)

                try:
                    os.mkdir(new_folder)
                    speak("Folder created successfully.")

                except FileExistsError:
                    speak("A folder with this name already exists.")

                except OSError:
                    speak("Unable to create the folder.")

            else:
                speak("Invalid folder name or location.")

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

                    speak("File created successfully.")

                except FileExistsError:
                    speak("File already exists.")

                except OSError:
                    speak("Unable to create the file.")

            else:
                speak("Invalid file name or location.")

        elif "read file" in command:
            file_path = input(
                "JARVIS: Enter file path: "
            ).strip().strip('"')

            if os.path.isfile(file_path):
                try:
                    with open(file_path, "r", encoding="utf-8") as file:
                        content = file.read(5000)

                    speak("File contents:")
                    print(content)

                except (OSError, UnicodeError):
                    speak("Unable to read this file.")

            else:
                speak("File not found.")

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

                    speak("Text added successfully.")

                except OSError:
                    speak("Unable to write to this file.")

            else:
                speak("File not found.")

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
                    speak("A file with this name already exists.")

                else:
                    try:
                        shutil.copy2(source_path, destination_path)
                        speak("File copied successfully.")

                    except OSError:
                        speak("Unable to copy the file.")

            else:
                speak("Invalid source file or destination folder.")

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
                    speak("A file with this name already exists.")

                else:
                    try:
                        shutil.move(source_path, destination_path)
                        speak("File moved successfully.")

                    except OSError:
                        speak("Unable to move the file.")

            else:
                speak("Invalid source file or destination folder.")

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
                        speak("File deleted successfully.")

                    except OSError:
                        speak("Unable to delete the file.")

                else:
                    speak("File deletion cancelled.")

            else:
                speak("File not found.")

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
                        speak("A file with this name already exists.")

                    else:
                        try:
                            os.rename(file_path, new_path)
                            speak("File renamed successfully.")

                        except OSError:
                            speak("Unable to rename the file.")

                else:
                    speak("Invalid file name.")

            else:
                speak("File not found.")

        elif "list folder" in command or "show folder contents" in command:
            folder_path = input(
                "JARVIS: Enter folder path: "
            ).strip().strip('"')

            if os.path.isdir(folder_path):
                try:
                    contents = os.listdir(folder_path)

                    if contents:
                        speak("Folder contents:")

                        for item in contents:
                            item_path = os.path.join(folder_path, item)

                            if os.path.isdir(item_path):
                                print(f"[FOLDER] {item}")
                            else:
                                print(f"[FILE] {item}")

                    else:
                        speak("This folder is empty.")

                except OSError:
                    speak("Unable to access this folder.")

            else:
                speak("Folder not found.")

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
                        speak("A file or folder with this name already exists.")

                    else:
                        try:
                            os.rename(folder_path, new_path)
                            speak("Folder renamed successfully.")

                        except OSError:
                            speak("Unable to rename the folder.")

                else:
                    speak("Invalid folder name.")

            else:
                speak("Folder not found.")

        # ---------- Web ----------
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
                speak("Searching the web.")

            else:
                speak("Search query cannot be empty.")

        elif "open website" in command:
            website = input(
                "JARVIS: Enter website address: "
            ).strip()

            if website.startswith("https://") or website.startswith("http://"):
                webbrowser.open(website)
                speak("Opening website.")

            else:
                speak("Please enter a valid HTTP or HTTPS address.")

        # ---------- Windows tools and settings ----------
        elif "open task manager" in command:
            subprocess.Popen("taskmgr.exe")
            speak("Opening Task Manager.")

        elif "open resource monitor" in command:
            subprocess.Popen("resmon.exe")
            speak("Opening Resource Monitor.")

        elif "open control panel" in command:
            subprocess.Popen("control.exe")
            speak("Opening Control Panel.")

        elif "open device manager" in command:
            subprocess.Popen("devmgmt.msc", shell=True)
            speak("Opening Device Manager.")

        elif "open sound settings" in command:
            subprocess.Popen("start ms-settings:sound", shell=True)
            speak("Opening Sound Settings.")

        elif "open bluetooth settings" in command:
            subprocess.Popen("start ms-settings:bluetooth", shell=True)
            speak("Opening Bluetooth Settings.")

        elif "open display settings" in command:
            subprocess.Popen("start ms-settings:display", shell=True)
            speak("Opening Display Settings.")

        elif "open network settings" in command:
            subprocess.Popen("start ms-settings:network-status", shell=True)
            speak("Opening Network Settings.")

        elif "open personalization settings" in command:
            subprocess.Popen(
                "start ms-settings:personalization",
                shell=True
            )
            speak("Opening Personalization Settings.")

        elif "open storage settings" in command:
            subprocess.Popen(
                "start ms-settings:storagesense",
                shell=True
            )
            speak("Opening Storage Settings.")

        elif "lock pc" in command or "lock computer" in command:
            subprocess.Popen(
                "rundll32.exe user32.dll,LockWorkStation",
                shell=True
            )
            speak("Locking your PC.")

        elif "open recycle bin" in command:
            subprocess.Popen(
                "explorer.exe shell:RecycleBinFolder"
            )
            speak("Opening Recycle Bin.")

        # ---------- Window shortcuts ----------
        elif "show desktop" in command or "minimize all windows" in command:
            press_key_combo(0x5B, 0x44)
            speak("Showing Desktop.")

        elif "open task view" in command:
            press_key_combo(0x5B, 0x09)
            speak("Opening Task View.")

        elif "minimize window" in command:
            press_key_combo(0x5B, 0x28)
            speak("Minimizing active window.")

        elif "maximize window" in command:
            press_key_combo(0x5B, 0x26)
            speak("Maximizing active window.")

        elif "switch window" in command or "switch between windows" in command:
            press_key_combo(0x12, 0x09)
            speak("Switching between open windows.")

        elif "open quick settings" in command:
            press_key_combo(0x5B, 0x41)
            speak("Opening Quick Settings.")

        elif "take screenshot" in command or "screenshot" in command:
            press_key_combo(0x5B, 0x10, 0x53)
            speak("Opening screenshot tool.")

        elif "open notification center" in command or "show notifications" in command:
            press_key_combo(0x5B, 0x4E)
            speak("Opening Notification Center.")

        # ---------- Help ----------
        elif "help" in command or "what can you do" in command:
            speak("Available commands:")

            for item in HELP_COMMANDS:
                print(f"- {item}")

        # ---------- Open apps and websites ----------
        elif "open notepad" in command:
            subprocess.Popen("notepad.exe")
            speak("Opening Notepad.")

        elif "open calculator" in command:
            subprocess.Popen("calc.exe")
            speak("Opening Calculator.")

        elif "open paint" in command:
            subprocess.Popen("mspaint.exe")
            speak("Opening Paint.")

        elif "open file explorer" in command:
            subprocess.Popen("explorer.exe")
            speak("Opening File Explorer.")

        elif "open browser" in command:
            subprocess.Popen("start msedge", shell=True)
            speak("Opening Microsoft Edge.")

        elif "open youtube" in command:
            webbrowser.open("https://www.youtube.com")
            speak("Opening YouTube.")

        elif "open google" in command:
            webbrowser.open("https://www.google.com")
            speak("Opening Google.")

        elif "open gmail" in command:
            webbrowser.open("https://mail.google.com")
            speak("Opening Gmail.")

        elif "open spotify" in command:
            subprocess.Popen("start spotify:", shell=True)
            speak("Opening Spotify app.")

        elif "open settings" in command:
            subprocess.Popen("start ms-settings:", shell=True)
            speak("Opening Windows Settings.")

        elif "open chrome" in command:
            subprocess.Popen("start chrome", shell=True)
            speak("Opening Google Chrome.")

        elif "open vscode" in command or "open vs code" in command:
            if os.path.exists(VSCODE_PATH):
                subprocess.Popen(VSCODE_PATH)
            else:
                subprocess.Popen("code", shell=True)

            speak("Opening Visual Studio Code.")

        elif "open command prompt" in command or "open cmd" in command:
            subprocess.Popen("start cmd", shell=True)
            speak("Opening Command Prompt.")

        # ---------- Open folders ----------
        elif "open downloads" in command:
            folder = os.path.join(os.path.expanduser("~"), "Downloads")

            try:
                os.startfile(folder)
                speak("Opening Downloads folder.")

            except OSError:
                speak("Unable to open Downloads folder.")

        elif "open documents" in command:
            folder = os.path.join(os.path.expanduser("~"), "Documents")

            try:
                os.startfile(folder)
                speak("Opening Documents folder.")

            except OSError:
                speak("Unable to open Documents folder.")

        elif "open desktop" in command:
            home = os.path.expanduser("~")
            folder = os.path.join(home, "OneDrive", "Desktop")

            if not os.path.isdir(folder):
                folder = os.path.join(home, "Desktop")

            try:
                os.startfile(folder)
                speak("Opening Desktop folder.")

            except OSError:
                speak("Unable to open Desktop folder.")

        elif command == "open folder":
            folder_path = input(
                "JARVIS: Enter folder path: "
            ).strip().strip('"')

            if os.path.isdir(folder_path):
                try:
                    os.startfile(folder_path)
                    speak("Opening folder.")

                except OSError:
                    speak("Unable to open the folder.")

            else:
                speak("Folder not found.")

        elif command == "open file":
            file_path = input(
                "JARVIS: Enter file path: "
            ).strip().strip('"')

            if os.path.isfile(file_path):
                try:
                    os.startfile(file_path)
                    speak("Opening file.")

                except OSError:
                    speak("Unable to open the file.")

            else:
                speak("File not found.")

        # ---------- Clear / exit ----------
        elif command == "clear":
            os.system("cls")

        elif command in ["exit", "bye", "goodbye", "shutdown"]:
            speak("Shutting down. Goodbye, boss!")
            break

        elif command == "":
            continue

        else:
            speak("Sorry, I don't know that command yet.")


if __name__ == "__main__":
    start_jarvis()
