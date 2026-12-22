"""
J.A.R.V.I.S. - Just A Rather Very Intelligent System   (v3.1)
Owner: Ansh

What is inside this single file
-------------------------------
1. Typed commands (all your old PC / file / system commands still work)
2. Voice OUTPUT   - Windows SAPI voice (English or Hindi, if installed)
3. Voice INPUT    - say "listen" to start voice mode (needs SpeechRecognition + PyAudio)
4. AI BRAIN       - Google Gemini (free tier). Natural Hinglish chat + understands
                    sentences like "cpu kitna use ho raha hai?" and runs the right command
5. Memory         - "remember ..." / "show memory" / "forget 2"   (saved in jarvis_data/)
6. Tasks          - "add task ..." / "show tasks" / "task done 1"
7. Code helper    - "write code <what you want>"  -> saved in jarvis_workspace/ (never auto-run)
8. Research       - "research <topic>"  (Gemini + Google Search)
9. Screen help    - "explain screen"  (screenshot -> Gemini, only after you confirm)
10. Reminders     - "remind me in 10 minutes to ..."  /  "timer 5 minutes"
11. HUD           - "hud on"  (local dashboard page, needs hud.html)
12. Phone link    - Telegram bot ("phone setup", "phone on")
13. Audit log     - "show log" (what JARVIS did, who asked, allowed or blocked)
14. Online voice  - "voice engine edge" (free Microsoft neural voices, Hindi too)
15. Dev review    - "review project" (AI reads main.py and writes a report, changes nothing)

Setup (one time)
----------------
    pip install SpeechRecognition PyAudio Pillow
    Create a file named  .env  in this folder with:
        GEMINI_API_KEY=your_key_here
    (Never share this key. .env must be listed in .gitignore.)
"""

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
import json
import re
import base64
import io
import time
import difflib
import asyncio
import tempfile
import threading
import secrets
import collections
import http.server
import urllib.error
import urllib.request
from urllib.parse import quote_plus, urlparse, parse_qs
from urllib.request import urlopen
from datetime import datetime, timedelta

# ---- Optional libraries: JARVIS still runs if any of these are missing ----
try:
    import win32com.client
except ImportError:
    win32com = None

try:
    import speech_recognition as sr
except ImportError:
    sr = None

try:
    from PIL import ImageGrab
except ImportError:
    ImageGrab = None

try:
    import winsound
except ImportError:
    winsound = None

try:
    import edge_tts
except ImportError:
    edge_tts = None


# ======================================================
# SETTINGS
# ======================================================

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "jarvis_data")
WORKSPACE_DIR = os.path.join(BASE_DIR, "jarvis_workspace")
ENV_FILE = os.path.join(BASE_DIR, ".env")

VSCODE_PATH = r"C:\Users\asus\AppData\Local\Programs\Microsoft VS Code\Code.exe"
DRIVES_TO_CHECK = ["C:\\", "D:\\"]

GEMINI_BASE = "https://generativelanguage.googleapis.com/v1beta"

# Free-tier model names (they change over time; fix them in .env if needed:
#   GEMINI_MODEL=...   and   GEMINI_CODE_MODEL=...   or use the command "ai models")
DEFAULT_CHAT_MODEL = "gemini-3.5-flash-lite"
DEFAULT_CODE_MODEL = "gemini-3.8-flash"
FALLBACK_MODELS = [
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
    "gemini-3.8-flash",
    "gemini-3.6-flash",
]

HISTORY_LIMIT = 12          # remembered chat messages (6 question/answer pairs)
MAX_MEMORY_ITEMS = 100
MAX_TASKS = 200

ALLOWED_CODE_EXTENSIONS = {
    ".py", ".js", ".ts", ".html", ".css", ".json", ".md", ".txt",
    ".java", ".c", ".cpp", ".cs", ".go", ".rs", ".sql",
}


def load_env():
    """Read KEY=VALUE lines from the .env file (no extra library needed)."""
    if not os.path.isfile(ENV_FILE):
        return

    try:
        with open(ENV_FILE, "r", encoding="utf-8-sig") as file:
            for line in file:
                line = line.strip()

                if not line or line.startswith("#") or "=" not in line:
                    continue

                key, value = line.split("=", 1)
                key = key.strip()
                value = value.strip().strip('"').strip("'")

                if key and key not in os.environ:
                    os.environ[key] = value

    except OSError:
        pass


load_env()


def data_path(name):
    os.makedirs(DATA_DIR, exist_ok=True)
    return os.path.join(DATA_DIR, name)


def load_json(name, default):
    try:
        with open(data_path(name), "r", encoding="utf-8") as file:
            return json.load(file)
    except (OSError, ValueError):
        return default


def save_json(name, data):
    try:
        with open(data_path(name), "w", encoding="utf-8") as file:
            json.dump(data, file, ensure_ascii=False, indent=2)
        return True
    except OSError:
        return False


def get_setting(key, default=None):
    settings = load_json("settings.json", {})
    return settings.get(key, default) if isinstance(settings, dict) else default


def set_setting(key, value):
    settings = load_json("settings.json", {})

    if not isinstance(settings, dict):
        settings = {}

    settings[key] = value
    save_json("settings.json", settings)


# ======================================================
# SHARED STATE (used by the HUD page and the phone link)
# ======================================================

LOG = collections.deque(maxlen=60)
STATE = {"status": "idle"}          # idle / speaking / thinking
THREAD_LOCAL = threading.local()    # per-thread: sink, silent, source


def log_event(who, text):
    LOG.append({"t": datetime.now().strftime("%H:%M:%S"), "who": who, "text": str(text)[:700]})


def emit(text):
    """Print a block of text and also hand it to the HUD / phone if they asked for it."""
    print(text)
    log_event("JARVIS", text)
    sink = getattr(THREAD_LOCAL, "sink", None)

    if sink is not None:
        sink.append(str(text))


# ======================================================
# AUDIT LOG (what JARVIS did, who asked, allowed or blocked)
# ======================================================

AUDIT_FILE = "audit.log"
AUDIT_MAX_BYTES = 1_000_000
AUDIT_LOCK = threading.Lock()


def audit(source, action, detail="", outcome="ok"):
    """Adds one line to jarvis_data/audit.log. Passwords, OTPs and ID numbers are never written."""
    try:
        detail = str(detail).replace("\n", " ")[:200]

        if looks_sensitive(detail):
            detail = "[redacted]"

        entry = {
            "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "source": source,
            "action": action,
            "detail": detail,
            "outcome": outcome,
        }

        with AUDIT_LOCK:
            path = data_path(AUDIT_FILE)

            if os.path.exists(path) and os.path.getsize(path) > AUDIT_MAX_BYTES:
                os.replace(path, path + ".old")

            with open(path, "a", encoding="utf-8") as file:
                file.write(json.dumps(entry, ensure_ascii=False) + "\n")

    except Exception:
        pass


def audit_show(only_blocked=False, limit=15):
    path = data_path(AUDIT_FILE)

    try:
        with open(path, "r", encoding="utf-8") as file:
            lines = file.readlines()[-400:]
    except OSError:
        speak("Audit log abhi khaali hai.")
        return

    entries = []

    for line in lines:
        try:
            entries.append(json.loads(line))
        except ValueError:
            continue

    if only_blocked:
        entries = [e for e in entries if str(e.get("outcome", "")).startswith("blocked")]

    if not entries:
        speak("Koi blocked entry nahi mili." if only_blocked else "Audit log abhi khaali hai.")
        return

    speak(f"Last {min(limit, len(entries))} entries:")

    for entry in entries[-limit:]:
        emit(
            f"{entry.get('time', '')[11:]} [{entry.get('source', '')}] "
            f"{entry.get('action', '')}: {entry.get('detail', '')} -> {entry.get('outcome', '')}"
        )


def audit_clear():
    path = data_path(AUDIT_FILE)

    if not os.path.exists(path):
        speak("Audit log pehle se khaali hai.")
        return

    if confirm("JARVIS: Poora audit log delete karun? (yes/no): "):
        try:
            os.remove(path)
            speak("Audit log delete ho gaya.")
        except OSError:
            speak("Audit log delete nahi ho paya.")
    else:
        speak("Cancelled.")


# ======================================================
# VOICE OUTPUT (Windows SAPI)
# ======================================================

VOICE_ENABLED = True
speaker = None


def init_voice():
    global speaker, VOICE_ENABLED

    if win32com is None:
        speaker = None
        VOICE_ENABLED = False
        print("JARVIS: Voice engine missing (pip install pywin32). Running in text mode.")
        return

    try:
        speaker = win32com.client.Dispatch("SAPI.SpVoice")
        speaker.Rate = int(get_setting("voice_rate", 0))

        saved_voice = get_setting("voice_name", "")
        if saved_voice:
            for index, description in enumerate(get_voice_list()):
                if description == saved_voice:
                    select_voice(index)
                    break

    except Exception:
        speaker = None
        VOICE_ENABLED = False
        print("JARVIS: Voice engine could not start. Running in text mode.")


def get_voice_list():
    if speaker is None:
        return []

    try:
        voices = speaker.GetVoices()
        return [voices.Item(i).GetDescription() for i in range(voices.Count)]
    except Exception:
        return []


def select_voice(index):
    voices = speaker.GetVoices()
    speaker.Voice = voices.Item(index)


def current_voice_is_hindi():
    if speaker is None:
        return False

    try:
        return "hindi" in speaker.Voice.GetDescription().lower()
    except Exception:
        return False


def clean_for_speech(text):
    """Remove symbols and very long text so the voice sounds natural."""
    text = re.sub(r"https?://\S+", "link", text)
    text = re.sub(r"[*#`_>|]", "", text)
    text = re.sub(r"\s+", " ", text).strip()

    if len(text) > 500:
        cut = text[:500]
        end = max(cut.rfind(". "), cut.rfind("? "), cut.rfind("! "), cut.rfind("\u0964 "))
        text = cut[: end + 1] if end > 100 else cut

    return text


# ---------- Optional online voice (edge-tts: free Microsoft neural voices) ----------

EDGE_VOICES = {
    "swara": "hi-IN-SwaraNeural",
    "madhur": "hi-IN-MadhurNeural",
    "neerja": "en-IN-NeerjaNeural",
    "prabhat": "en-IN-PrabhatNeural",
}
EDGE_STATE = {"failures": 0, "broken": False}


def edge_voice_name():
    return get_setting("edge_voice", EDGE_VOICES["swara"])


def edge_active():
    return (
        edge_tts is not None
        and get_setting("voice_engine", "sapi") == "edge"
        and not EDGE_STATE["broken"]
        and hasattr(ctypes, "windll")
    )


def edge_rate_text():
    steps = int(get_setting("voice_rate", 0))
    return f"{steps * 10:+d}%"


def play_mp3(path):
    """Plays an mp3 with the player built into Windows (no extra library)."""
    winmm = ctypes.windll.winmm
    alias = f"jarvis{threading.get_ident()}"

    if winmm.mciSendStringW(f'open "{path}" type mpegvideo alias {alias}', None, 0, None) != 0:
        return False

    try:
        return winmm.mciSendStringW(f"play {alias} wait", None, 0, None) == 0
    finally:
        winmm.mciSendStringW(f"close {alias}", None, 0, None)


async def edge_save(text, path):
    communicate = edge_tts.Communicate(text, edge_voice_name(), rate=edge_rate_text())
    await asyncio.wait_for(communicate.save(path), timeout=20)


def edge_speak(text):
    """Speaks with the online voice. Returns True if it worked."""
    path = os.path.join(tempfile.gettempdir(), f"jarvis_tts_{os.getpid()}_{threading.get_ident()}.mp3")

    try:
        asyncio.run(edge_save(text, path))

        if not play_mp3(path):
            raise RuntimeError("mp3 play failed")

        EDGE_STATE["failures"] = 0
        return True

    except Exception as error:
        EDGE_STATE["failures"] += 1
        print(f"JARVIS: (Online voice problem: {str(error)[:80]})")

        if EDGE_STATE["failures"] >= 3:
            EDGE_STATE["broken"] = True
            print("JARVIS: (Online voice band kar di, Windows voice use hogi. Dobara try: voice engine edge)")

        return False

    finally:
        try:
            os.remove(path)
        except OSError:
            pass


def voice_is_hindi():
    if edge_active():
        return edge_voice_name().lower().startswith("hi-")

    if threading.current_thread() is threading.main_thread():
        return current_voice_is_hindi()

    return "hindi" in str(get_setting("voice_name", "")).lower()


def speak_from_thread(text):
    """Speak from a background thread. SAPI needs its own COM object in every thread."""
    if not VOICE_ENABLED or win32com is None:
        return

    try:
        import pythoncom

        pythoncom.CoInitialize()

        try:
            voice = win32com.client.Dispatch("SAPI.SpVoice")
            voice.Rate = int(get_setting("voice_rate", 0))
            saved_voice = get_setting("voice_name", "")

            if saved_voice:
                voices = voice.GetVoices()

                for index in range(voices.Count):
                    if voices.Item(index).GetDescription() == saved_voice:
                        voice.Voice = voices.Item(index)
                        break

            voice.Speak(text)

        finally:
            pythoncom.CoUninitialize()

    except Exception:
        pass


def speak_aloud(text, speech=None):
    """Speaks with the chosen engine: online voice first (if selected), else the Windows voice."""
    if not VOICE_ENABLED:
        return

    chosen = clean_for_speech(speech if (speech and voice_is_hindi()) else text)

    if not chosen:
        return

    if edge_active():
        if edge_speak(chosen):
            return

        chosen = clean_for_speech(text)      # Windows voice cannot read Devanagari

        if not chosen:
            return

    if threading.current_thread() is threading.main_thread():
        if speaker is not None:
            speaker.Speak(chosen)
    else:
        speak_from_thread(chosen)


def speak(text, speech=None):
    """Print JARVIS's reply and also speak it aloud (if voice is on).

    speech = optional version of the text with Hindi words in Devanagari.
    It is used only when a Hindi voice is selected.
    """
    print("JARVIS:", text)
    log_event("JARVIS", text)
    sink = getattr(THREAD_LOCAL, "sink", None)

    if sink is not None:
        sink.append(str(text))

    if getattr(THREAD_LOCAL, "silent", False):
        return

    if VOICE_ENABLED and (speaker is not None or edge_active()):
        STATE["status"] = "speaking"

        try:
            speak_aloud(text, speech)
        except Exception:
            print("JARVIS: (Voice error - continuing in text mode.)")
        finally:
            STATE["status"] = "idle"


def set_voice(enabled):
    """Turn voice on or off. Returns True if voice is now on."""
    global VOICE_ENABLED
    VOICE_ENABLED = bool(enabled) and speaker is not None
    return VOICE_ENABLED


def confirm(prompt):
    answer = input(prompt).strip().lower()
    return answer in ("y", "yes", "haan", "han", "ha", "ok", "confirm")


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


MATH_PATTERN = re.compile(r"[\d\s.+\-*/%()]+")


def try_quick_calculation(command):
    """Handles things like '2+3*4' or 'what is 12/4'. Returns True if it was math."""
    expression = re.sub(r"^(what is|what's|calculate|calc|solve)\s+", "", command).strip()

    if not expression or not MATH_PATTERN.fullmatch(expression):
        return False

    if not any(ch.isdigit() for ch in expression):
        return False

    if not any(op in expression for op in "+-*/%"):
        return False

    try:
        result = safe_calculate(expression)
        speak(f"Result = {result}")
    except (ValueError, SyntaxError, ZeroDivisionError, TypeError, OverflowError):
        speak("Invalid calculation.")

    return True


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
# MEMORY  (facts you ask JARVIS to remember)
# ======================================================

SENSITIVE_PATTERN = re.compile(
    r"(password|passcode|\botp\b|\bpin\b|\bcvv\b|card number|aadhaar|aadhar|pan number|account number)",
    re.IGNORECASE,
)


def looks_sensitive(text):
    digits_only = text.replace(" ", "").replace("-", "")
    return bool(SENSITIVE_PATTERN.search(text)) or bool(re.search(r"\d{9,}", digits_only))


def load_memory():
    items = load_json("memory.json", [])
    return items if isinstance(items, list) else []


def memory_add(text):
    text = text.strip()

    if not text:
        return False, "Kya yaad rakhna hai? Likho: remember <baat>"

    if looks_sensitive(text):
        return False, "Passwords, OTP, PIN ya ID/phone numbers main save nahi karta. Kuch aur yaad rakhwao."

    items = load_memory()

    if len(items) >= MAX_MEMORY_ITEMS:
        return False, "Memory full hai. Pehle kuch 'forget' karo."

    items.append({"text": text[:300], "time": datetime.now().strftime("%Y-%m-%d %H:%M")})
    save_json("memory.json", items)
    return True, "Theek hai, yaad rakh liya."


def memory_show():
    items = load_memory()

    if not items:
        speak("Memory khaali hai.")
        return

    speak(f"I remember {len(items)} things:")

    for number, item in enumerate(items, start=1):
        emit(f"{number}. {item.get('text', '')}  ({item.get('time', '')})")


def memory_forget(argument):
    argument = argument.strip().lower()
    items = load_memory()

    if argument == "all":
        if items and confirm("JARVIS: Saari memory delete kar du? (yes/no): "):
            save_json("memory.json", [])
            speak("Saari memory delete ho gayi.")
        else:
            speak("Cancelled.")
        return

    if argument in ("last", "it", "that", "last one") and items:
        removed = items.pop()
        save_json("memory.json", items)
        speak(f"Forgot: {removed.get('text', '')}")
        return

    if argument.isdigit() and 1 <= int(argument) <= len(items):
        removed = items.pop(int(argument) - 1)
        save_json("memory.json", items)
        speak(f"Forgot: {removed.get('text', '')}")
    else:
        speak("Likho: 'forget 1' (number), 'forget last' ya 'forget all'. Numbers ke liye 'show memory' chalao.")


# ======================================================
# TASKS
# ======================================================

def load_tasks():
    items = load_json("tasks.json", [])
    return items if isinstance(items, list) else []


def task_add(text):
    text = text.strip()

    if not text:
        speak("Task kya hai? Likho: add task <kaam>")
        return

    items = load_tasks()

    if len(items) >= MAX_TASKS:
        speak("Task list full hai. Pehle completed tasks clear karo.")
        return

    items.append({"text": text[:200], "done": False, "time": datetime.now().strftime("%Y-%m-%d %H:%M")})
    save_json("tasks.json", items)
    speak("Task added.")


def task_show():
    items = load_tasks()

    if not items:
        speak("Koi task nahi hai.")
        return

    pending = sum(1 for item in items if not item.get("done"))
    speak(f"You have {pending} pending tasks.")

    for number, item in enumerate(items, start=1):
        mark = "x" if item.get("done") else " "
        emit(f"{number}. [{mark}] {item.get('text', '')}")


def task_done(argument):
    items = load_tasks()
    argument = argument.strip()

    if argument.isdigit() and 1 <= int(argument) <= len(items):
        items[int(argument) - 1]["done"] = True
        save_json("tasks.json", items)
        speak("Task marked as done.")
    else:
        speak("Task number galat hai. 'show tasks' se list dekho.")


def task_clear_done():
    items = load_tasks()
    remaining = [item for item in items if not item.get("done")]
    save_json("tasks.json", remaining)
    speak(f"Removed {len(items) - len(remaining)} completed tasks.")


# ======================================================
# REMINDERS AND TIMERS
# ======================================================

REMINDER_LOCK = threading.Lock()
REMINDER_THREAD = None
MAX_REMINDER_SECONDS = 7 * 24 * 3600
UNIT_PATTERN = r"(sec(?:ond)?s?|min(?:ute)?s?|minat|hours?|hrs?|ghante|ghanta|ghantay)"
NUMBER_PATTERN = r"(\d+(?:\.\d+)?)"
HINGLISH_REMINDER_RE = re.compile(rf"^{NUMBER_PATTERN}\s*{UNIT_PATTERN}\s*(?:baad|mein|me)\s+")


def unit_seconds(unit):
    unit = unit.lower()

    if unit.startswith("s"):
        return 1

    if unit.startswith("m"):
        return 60

    return 3600


def is_reminder_sentence(command):
    return command.startswith(("remind", "timer ", "set timer", "set a timer")) or bool(
        HINGLISH_REMINDER_RE.match(command)
    )


def parse_reminder(command):
    """Understands reminder sentences. Returns (seconds_from_now, text) or None."""
    text = command.strip()

    # timer 5 minutes / set a timer for 30 seconds
    match = re.match(rf"^(?:set (?:a )?)?timer(?: for)?\s+{NUMBER_PATTERN}\s*{UNIT_PATTERN}\b\s*(.*)$", text)
    if match:
        return float(match.group(1)) * unit_seconds(match.group(2)), (match.group(3).strip() or "Timer finished")

    # remind me in 10 minutes to drink water
    match = re.match(
        rf"^remind(?: me)?\s+(?:in|after)\s+{NUMBER_PATTERN}\s*{UNIT_PATTERN}\b\s*(?:to|that|about)?\s*(.*)$", text
    )
    if match:
        return float(match.group(1)) * unit_seconds(match.group(2)), (match.group(3).strip() or "Reminder")

    # remind me to call mom in 2 hours
    match = re.match(
        rf"^remind(?: me)?\s+(?:to\s+|that\s+|about\s+)?(.+?)\s+(?:in|after)\s+{NUMBER_PATTERN}\s*{UNIT_PATTERN}\b\s*$", text
    )
    if match:
        return float(match.group(2)) * unit_seconds(match.group(3)), (match.group(1).strip() or "Reminder")

    # remind me at 6:30 pm to study
    match = re.match(r"^remind(?: me)?\s+at\s+(\d{1,2})(?::(\d{2}))?\s*(am|pm)?\s*(?:to|that|about)?\s*(.*)$", text)
    if match:
        hour = int(match.group(1))
        minute = int(match.group(2) or 0)
        meridiem = match.group(3)

        if meridiem == "pm" and hour < 12:
            hour += 12
        if meridiem == "am" and hour == 12:
            hour = 0

        if hour > 23 or minute > 59:
            return None

        now = datetime.now()
        due = now.replace(hour=hour, minute=minute, second=0, microsecond=0)

        if due <= now:
            due += timedelta(days=1)

        return (due - now).total_seconds(), (match.group(4).strip() or "Reminder")

    # Hinglish: 10 minute baad paani peena yaad dilana
    match = re.match(
        rf"^{NUMBER_PATTERN}\s*{UNIT_PATTERN}\s*(?:baad|mein|me)\s+(.*?)\s*(?:yaad\s*dila\w*|remind\w*)(?:\s+(?:karna|karo|kar\s*do|dena|do))?\s*$", text
    )
    if match:
        return float(match.group(1)) * unit_seconds(match.group(2)), (match.group(3).strip() or "Reminder")

    return None


def describe_when(seconds):
    now = datetime.now()
    due = now + timedelta(seconds=seconds)

    if seconds < 120:
        return f"in {int(round(seconds))} seconds"

    if due.date() == now.date():
        return "at " + due.strftime("%I:%M %p")

    return "on " + due.strftime("%d %B at %I:%M %p")


def load_reminders():
    items = load_json("reminders.json", [])
    return items if isinstance(items, list) else []


def prune_reminders(items):
    pending = [item for item in items if not item.get("done")]
    finished = [item for item in items if item.get("done")][-20:]
    return finished + pending


def reminders_pending():
    items = [item for item in load_reminders() if not item.get("done")]
    return sorted(items, key=lambda item: item.get("due", 0))


def reminder_add(seconds, text):
    """Saves a reminder. Returns the due time, or None if too many are pending."""
    with REMINDER_LOCK:
        items = load_reminders()

        if sum(1 for item in items if not item.get("done")) >= 50:
            return None

        due = time.time() + seconds
        items.append({"due": due, "text": (text.strip()[:200] or "Reminder"), "done": False})
        save_json("reminders.json", prune_reminders(items))

    return due


def handle_reminder_command(command):
    """Returns True if the sentence was about a reminder or timer."""
    parsed = parse_reminder(command)

    if parsed is None:
        if command.startswith(("remind", "timer", "set timer", "set a timer")):
            speak("Aise likho: remind me in 10 minutes to drink water. Ya: remind me at 6:30 pm to study. Ya: timer 5 minutes.")
            return True

        return False

    seconds, text = parsed

    if not (1 <= seconds <= MAX_REMINDER_SECONDS):
        speak("Reminder 1 second se 7 din ke beech ka hona chahiye.")
        return True

    if reminder_add(seconds, text) is None:
        speak("Bahut saare reminders pending hain. Pehle kuch cancel karo.")
        return True

    when = describe_when(seconds)

    if text == "Timer finished":
        speak(f"Timer set {when}.")
    else:
        speak(f"Okay boss, I will remind you {when}: {text}.")

    return True


def reminder_show():
    items = reminders_pending()

    if not items:
        speak("Koi pending reminder nahi hai.")
        return

    speak(f"You have {len(items)} pending reminders.")

    for number, item in enumerate(items, start=1):
        when = datetime.fromtimestamp(item.get("due", 0)).strftime("%d %b %I:%M %p")
        emit(f"{number}. {item.get('text', '')}  ({when})")


def reminder_cancel(argument):
    argument = argument.strip()
    pending = reminders_pending()

    if not (argument.isdigit() and 1 <= int(argument) <= len(pending)):
        speak("Reminder number galat hai. 'show reminders' se list dekho.")
        return

    target = pending[int(argument) - 1]

    with REMINDER_LOCK:
        items = load_reminders()

        for index, item in enumerate(items):
            if (
                not item.get("done")
                and item.get("due") == target.get("due")
                and item.get("text") == target.get("text")
            ):
                del items[index]
                break

        save_json("reminders.json", prune_reminders(items))

    speak("Reminder cancel ho gaya.")


def reminder_clear():
    if not reminders_pending():
        speak("Koi pending reminder nahi hai.")
        return

    if confirm("JARVIS: Saare reminders cancel karun? (yes/no): "):
        with REMINDER_LOCK:
            items = [item for item in load_reminders() if item.get("done")]
            save_json("reminders.json", items)

        speak("Saare reminders cancel ho gaye.")
    else:
        speak("Cancelled.")


def notify_reminder(item, late=False):
    text = item.get("text", "Reminder")
    message = f"Reminder: {text}"

    if late:
        message += " (missed while JARVIS was off)"

    print(f"\nJARVIS: {message}")
    log_event("JARVIS", message)

    if winsound is not None:
        try:
            winsound.Beep(880, 250)
        except Exception:
            pass

    speak_aloud(f"Reminder: {text}")
    push_phone(message)


def reminder_check_once():
    due_items = []
    now = time.time()

    with REMINDER_LOCK:
        items = load_reminders()

        for item in items:
            if not item.get("done") and item.get("due", 0) <= now:
                item["done"] = True
                due_items.append(item)

        if due_items:
            save_json("reminders.json", prune_reminders(items))

    for item in due_items:
        notify_reminder(item, late=(now - item.get("due", now)) > 90)

    return due_items


def reminder_loop():
    while True:
        try:
            reminder_check_once()
        except Exception:
            pass

        time.sleep(1)


def start_reminder_thread():
    global REMINDER_THREAD

    if REMINDER_THREAD is not None and REMINDER_THREAD.is_alive():
        return

    REMINDER_THREAD = threading.Thread(target=reminder_loop, daemon=True)
    REMINDER_THREAD.start()


# ======================================================
# AI BRAIN (Google Gemini)
# ======================================================

CHAT_HISTORY = []


class BrainError(Exception):
    def __init__(self, kind, message=""):
        super().__init__(message)
        self.kind = kind
        self.message = message


def get_api_key():
    return os.environ.get("GEMINI_API_KEY", "").strip()


def brain_available():
    return bool(get_api_key()) and bool(get_setting("brain_enabled", True))


def get_chat_model():
    return get_setting("chat_model") or os.environ.get("GEMINI_MODEL", "").strip() or DEFAULT_CHAT_MODEL


def get_code_model():
    return os.environ.get("GEMINI_CODE_MODEL", "").strip() or DEFAULT_CODE_MODEL


def model_chain(primary):
    chain = [primary]

    for model in FALLBACK_MODELS:
        if model not in chain:
            chain.append(model)

    return chain


def gemini_post(model, payload, timeout=45):
    url = f"{GEMINI_BASE}/models/{model}:generateContent"
    body = json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(
        url,
        data=body,
        headers={
            "Content-Type": "application/json",
            "x-goog-api-key": get_api_key(),
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8"))

    except urllib.error.HTTPError as error:
        try:
            error_body = error.read().decode("utf-8", errors="replace")
        except Exception:
            error_body = ""

        message = error_body[:300]

        if error.code in (401, 403) or "API_KEY_INVALID" in error_body or "API key not valid" in error_body:
            raise BrainError("bad_key", message)
        if error.code == 404:
            raise BrainError("not_found", message)
        if error.code == 429:
            raise BrainError("quota", message)
        if error.code in (500, 502, 503, 504):
            raise BrainError("server", message)

        raise BrainError("other", f"HTTP {error.code}: {message}")

    except (urllib.error.URLError, TimeoutError, OSError) as error:
        raise BrainError("network", str(error))

    except ValueError as error:
        raise BrainError("other", f"Bad response: {error}")


def extract_text(data):
    candidates = data.get("candidates") or []

    if not candidates:
        block = (data.get("promptFeedback") or {}).get("blockReason")

        if block:
            raise BrainError("blocked", str(block))

        raise BrainError("other", "Empty reply from Gemini.")

    parts = (candidates[0].get("content") or {}).get("parts") or []
    texts = [part.get("text", "") for part in parts if part.get("text") and not part.get("thought")]
    text = "".join(texts).strip()

    if not text:
        raise BrainError("other", "Gemini returned no text.")

    return text


def gemini_generate(payload, models=None, timeout=45):
    """Try the main model first, then the fallbacks. Returns (text, model_used, raw_data)."""
    if not get_api_key():
        raise BrainError("no_key", "GEMINI_API_KEY missing")

    models = models or model_chain(get_chat_model())
    last_error = None

    for model in models:
        try:
            data = gemini_post(model, payload, timeout)
        except BrainError as error:
            last_error = error

            if error.kind in ("not_found", "quota", "server"):
                continue

            raise

        return extract_text(data), model, data

    raise last_error or BrainError("other", "No model could answer.")


def report_brain_error(error, announce=True):
    messages = {
        "no_key": "AI brain off hai. .env file mein GEMINI_API_KEY daalo.",
        "bad_key": "Gemini API key galat ya band lag rahi hai. .env file check karo.",
        "quota": "Free limit khatam ho gayi lagti hai. Thodi der baad try karo.",
        "not_found": "Model nahi mila. 'ai models' chala ke sahi naam dekho.",
        "network": "Internet ya Google service se connect nahi ho paya.",
        "blocked": "Gemini ne ye request block kar di.",
        "server": "Gemini abhi busy hai. Thodi der baad try karo.",
    }
    text = messages.get(error.kind, f"AI error: {error.message}")

    if announce:
        speak(text)
    else:
        print("JARVIS:", f"(AI brain unavailable - {text})")


# Commands the AI is allowed to run for you (no extra questions, nothing destructive)
SAFE_COMMANDS = (
    "time", "date", "date and time", "uptime", "system info", "battery",
    "cpu usage", "ram usage", "disk usage",
    "volume up", "volume down", "mute",
    "wifi status", "internet status", "wifi name",
    "open task manager", "open resource monitor", "open control panel",
    "open device manager", "open sound settings", "open bluetooth settings",
    "open display settings", "open network settings",
    "open personalization settings", "open storage settings",
    "open recycle bin", "show desktop", "open task view",
    "minimize window", "maximize window", "switch window",
    "open quick settings", "take screenshot", "open notification center",
    "open notepad", "open calculator", "open paint", "open file explorer",
    "open browser", "open youtube", "open google", "open gmail",
    "open spotify", "open settings", "open chrome", "open vscode",
    "open command prompt", "open downloads", "open documents", "open desktop",
    "show tasks", "show memory",
)

# Commands the AI may run only after you type yes
CONFIRM_COMMANDS = ("lock pc",)

BRAIN_ACTIONS = ("none", "run_command", "web_search", "open_website", "remember", "reminder")


def build_system_prompt():
    now = datetime.now().strftime("%A, %d %B %Y, %I:%M %p")
    memory_items = load_memory()[-20:]

    if memory_items:
        memory_text = "\n".join(f"- {item.get('text', '')}" for item in memory_items)
    else:
        memory_text = "Nothing saved yet."

    commands_text = ", ".join(f'"{c}"' for c in SAFE_COMMANDS + CONFIRM_COMMANDS)

    return f"""You are J.A.R.V.I.S., the personal AI assistant of Ansh, who lives in India. You run inside a Python program on Ansh's Windows laptop. Current date and time: {now}.

PERSONALITY: calm, smart, polite and a little witty, like Iron Man's JARVIS. You may call the user "boss" or "Ansh".
LANGUAGE: Reply in Hinglish (Hindi words written in English letters, mixed with English) by default. If Ansh writes in pure English, reply in simple English.
STYLE: Your replies are spoken aloud, so keep them short (1 to 3 sentences). No markdown, no bullet lists, no emojis. If you do not know something or are unsure, say so honestly. Never claim you did something that is not in the action list below.

OUTPUT FORMAT: Reply with ONE JSON object and nothing else, with exactly these keys:
{{"reply": "...", "speech": "...", "action": "...", "argument": "..."}}
- reply: the text shown on screen.
- speech: the same reply, but Hindi words written in Devanagari script (English words stay in English letters). If the reply is fully English, speech is identical to reply.
- action: one of "none", "run_command", "web_search", "open_website", "remember", "reminder".
- argument: depends on the action.

ACTIONS:
- "none": just talk. argument = "".
- "run_command": do a PC task. argument must be EXACTLY one of these commands: {commands_text}. For run_command you may leave reply and speech empty.
- "web_search": open a Google search in the browser. argument = the search query.
- "open_website": open a website. argument = a full URL starting with https://
- "remember": save a short fact that Ansh explicitly asked you to remember. argument = the fact.
- "reminder": set a reminder or timer. argument = "MINUTES|what to remind", where MINUTES is a number (convert hours to minutes). Example: "10|paani peena".
Use an action only when Ansh clearly asks for it. For questions, explanations, advice and normal chat use "none". With action "none" the reply must NEVER be empty.

EXAMPLES:
Ansh: kitna cpu use ho raha hai mere laptop ka
{{"reply": "", "speech": "", "action": "run_command", "argument": "cpu usage"}}
Ansh: volume thoda badha do
{{"reply": "", "speech": "", "action": "run_command", "argument": "volume up"}}
Ansh: mujhe 10 minute baad paani peene ko yaad dilana
{{"reply": "Theek hai boss, 10 minute baad yaad dilaunga.", "speech": "\u0920\u0940\u0915 \u0939\u0948 boss, 10 minute baad yaad dilaunga.", "action": "reminder", "argument": "10|paani peena"}}
Ansh: python kya hota hai
{{"reply": "Python ek easy aur powerful programming language hai, boss.", "speech": "Python \u090f\u0915 easy \u0914\u0930 powerful programming language \u0939\u0948, boss.", "action": "none", "argument": ""}}

WHAT YOU REMEMBER ABOUT ANSH:
{memory_text}
"""


def parse_brain_json(text):
    cleaned = text.strip()
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
    cleaned = re.sub(r"\s*```$", "", cleaned)

    try:
        data = json.loads(cleaned)
    except ValueError:
        data = None

    if isinstance(data, list) and data and isinstance(data[0], dict):
        data = data[0]

    if not isinstance(data, dict):
        return {"reply": text.strip(), "speech": text.strip(), "action": "none", "argument": ""}

    reply = str(data.get("reply", "") or "")
    speech = str(data.get("speech", "") or "") or reply
    action = str(data.get("action", "none") or "none").strip().lower()
    argument = str(data.get("argument", "") or "")

    if action not in BRAIN_ACTIONS:
        action = "none"

    return {"reply": reply, "speech": speech, "action": action, "argument": argument}


BRAIN_LOCK = threading.Lock()


def ask_brain(user_text):
    with BRAIN_LOCK:
        STATE["status"] = "thinking"

        try:
            contents = list(CHAT_HISTORY[-HISTORY_LIMIT:])
            contents.append({"role": "user", "parts": [{"text": user_text}]})

            payload = {
                "systemInstruction": {"parts": [{"text": build_system_prompt()}]},
                "contents": contents,
                "generationConfig": {"responseMimeType": "application/json"},
            }

            text, model, data = gemini_generate(payload)

            if get_setting("ai_debug", False):
                print(f"[AI raw - {model}] {text}")

            result = parse_brain_json(text)

            CHAT_HISTORY.append({"role": "user", "parts": [{"text": user_text}]})
            CHAT_HISTORY.append({"role": "model", "parts": [{"text": result["reply"] or "(done)"}]})

            while len(CHAT_HISTORY) > HISTORY_LIMIT:
                del CHAT_HISTORY[:2]

            return result

        finally:
            STATE["status"] = "idle"


def open_url_safely(url):
    url = url.strip()

    if url.startswith("https://") or url.startswith("http://"):
        webbrowser.open(url)
        return True

    return False


def match_allowed_command(argument):
    """Maps what the AI wrote to an allowed command (small typos are fixed)."""
    argument = argument.strip().strip('"').strip("'").lower()
    allowed = SAFE_COMMANDS + CONFIRM_COMMANDS

    if argument in allowed:
        return argument

    close = difflib.get_close_matches(argument, allowed, n=1, cutoff=0.8)
    return close[0] if close else None


def execute_brain_result(result):
    """Does what the AI decided. Returns False if the AI gave nothing useful."""
    action = result["action"]
    argument = result["argument"].strip()
    reply = result["reply"]
    speech = result["speech"]
    source = getattr(THREAD_LOCAL, "source", "local")     # local / hud / phone
    who = "ai/" + source

    if action == "run_command":
        command = match_allowed_command(argument)

        if command in SAFE_COMMANDS:
            audit(who, "run_command", command, "run")
            handle_builtin(command, command)

        elif command in CONFIRM_COMMANDS:
            if source != "local":
                audit(who, "run_command", command, "blocked (needs the PC keyboard)")
                speak("Ye command sirf seedhe PC se chalta hai.")
            else:
                if reply:
                    speak(reply, speech)

                if confirm(f"JARVIS: Run '{command}'? (yes/no): "):
                    audit(who, "run_command", command, "confirmed and run")
                    handle_builtin(command, command)
                else:
                    audit(who, "run_command", command, "cancelled")
                    speak("Cancelled.")

        else:
            audit(who, "run_command", argument, "blocked (not allowed)")
            print(f"JARVIS: (I am not allowed to run '{argument}'.)")

            if not reply:
                return False

            speak(reply, speech)

    elif action == "web_search" and argument:
        if source == "phone":
            audit(who, "web_search", argument, "blocked (phone)")
            speak("Phone se browser kholna band hai.")
        else:
            audit(who, "web_search", argument, "ok")

            if reply:
                speak(reply, speech)

            webbrowser.open("https://www.google.com/search?q=" + quote_plus(argument))

    elif action == "open_website":
        if source == "phone":
            audit(who, "open_website", argument, "blocked (phone)")
            speak("Phone se browser kholna band hai.")
        elif open_url_safely(argument):
            audit(who, "open_website", argument, "ok")

            if reply:
                speak(reply, speech)
        else:
            audit(who, "open_website", argument, "blocked (invalid address)")
            speak("Ye website address valid nahi lag raha.")

    elif action == "reminder":
        minutes_text, _, message = argument.partition("|")

        try:
            seconds = float(minutes_text.strip()) * 60
        except ValueError:
            seconds = 0

        if not (1 <= seconds <= MAX_REMINDER_SECONDS):
            audit(who, "reminder", argument, "blocked (bad time)")
            speak("Reminder ka time samajh nahi aaya. Aise likho: remind me in 10 minutes to drink water.")
        elif reminder_add(seconds, message.strip() or "Reminder") is None:
            audit(who, "reminder", argument, "blocked (too many)")
            speak("Bahut saare reminders pending hain.")
        else:
            audit(who, "reminder", argument, "ok")

            if reply:
                speak(reply, speech)
            else:
                speak(f"Theek hai, reminder set {describe_when(seconds)}.")

    elif action == "remember":
        ok, message = memory_add(argument)
        audit(who, "remember", argument, "ok" if ok else "blocked (not saved)")

        if ok and reply:
            speak(reply, speech)
        else:
            speak(message)

    else:
        if not reply:
            return False

        speak(reply, speech)

    return True


def handle_with_brain(raw, announce_errors=True):
    """Send a sentence to the AI brain.

    Returns "ok"    -> the brain did something useful
            "empty" -> the brain answered but gave nothing useful
            "error" -> the brain could not be reached (error already reported)
    """
    try:
        result = ask_brain(raw)
    except BrainError as error:
        report_brain_error(error, announce=announce_errors)
        return "error"

    return "ok" if execute_brain_result(result) else "empty"


def list_gemini_models():
    if not get_api_key():
        speak("API key nahi mili.")
        return

    names = []
    page_token = ""

    try:
        for _ in range(3):
            url = f"{GEMINI_BASE}/models?pageSize=100"

            if page_token:
                url += "&pageToken=" + quote_plus(page_token)

            request = urllib.request.Request(url, headers={"x-goog-api-key": get_api_key()})

            with urllib.request.urlopen(request, timeout=20) as response:
                data = json.loads(response.read().decode("utf-8"))

            for model in data.get("models", []):
                name = model.get("name", "").replace("models/", "")
                methods = model.get("supportedGenerationMethods", [])

                if name.startswith("gemini") and "generateContent" in methods:
                    names.append(name)

            page_token = data.get("nextPageToken", "")

            if not page_token:
                break

    except (urllib.error.URLError, OSError, ValueError) as error:
        speak("Models ki list nahi mil payi.")
        print(error)
        return

    speak(f"{len(names)} Gemini models available hain. Naam .env mein GEMINI_MODEL ke saath daal sakte ho:")

    for name in names:
        print("-", name)


# ======================================================
# CODE HELPER
# ======================================================

def sanitize_filename(name):
    name = os.path.basename((name or "").strip().strip('"').strip("'"))
    name = re.sub(r"[^A-Za-z0-9_.\-]", "_", name).strip("._")

    if not name:
        name = "generated_" + datetime.now().strftime("%Y%m%d_%H%M%S") + ".py"

    base, extension = os.path.splitext(name)

    if not base:
        base = "generated_" + datetime.now().strftime("%Y%m%d_%H%M%S")

    if extension.lower() not in ALLOWED_CODE_EXTENSIONS:
        # No scripts like .bat/.ps1/.exe are ever created
        extension = ".txt" if extension else ".py"

    return base + extension.lower()


def unique_path(folder, filename):
    path = os.path.join(folder, filename)
    base, extension = os.path.splitext(filename)
    counter = 2

    while os.path.exists(path):
        path = os.path.join(folder, f"{base}_{counter}{extension}")
        counter += 1

    return path


def open_in_vscode(path):
    try:
        if os.path.exists(VSCODE_PATH):
            subprocess.Popen([VSCODE_PATH, path])
        else:
            subprocess.Popen(f'code "{path}"', shell=True)
    except OSError:
        speak("VS Code nahi khul paya.")


def code_assistant(description):
    description = description.strip()

    if not description:
        description = input("JARVIS: Kaunsa code chahiye? Describe karo: ").strip()

        if not description:
            speak("Description empty hai.")
            return

    if not brain_available():
        speak("Code helper ke liye AI brain chahiye. .env mein GEMINI_API_KEY daalo.")
        return

    prompt = f"""You are an expert programmer. Write a complete, working program for this request:

{description}

Rules:
- Use the language the request asks for. If none is mentioned, use Python 3.
- Prefer the standard library. Add short comments so a beginner can follow the code.
- The first line of the code must be a comment with a good file name, in exactly this form: # filename: my_program.py
- Do not write any explanation. Output ONLY one fenced code block."""

    payload = {"contents": [{"role": "user", "parts": [{"text": prompt}]}]}

    speak("Code likh raha hoon, thoda time lagega...")

    try:
        text, model, data = gemini_generate(payload, models=model_chain(get_code_model()))
    except BrainError as error:
        report_brain_error(error)
        return

    block = re.search(r"```[A-Za-z0-9_+#.\-]*\n(.*?)```", text, re.DOTALL)
    code = block.group(1) if block else text
    code = code.strip("\n") + "\n"

    name_match = re.search(r"filename:\s*([\w\-. ]+)", code.splitlines()[0] if code.strip() else "")
    filename = sanitize_filename(name_match.group(1).strip() if name_match else "")

    os.makedirs(WORKSPACE_DIR, exist_ok=True)
    path = unique_path(WORKSPACE_DIR, filename)

    try:
        with open(path, "w", encoding="utf-8", newline="\n") as file:
            file.write(code)
    except OSError:
        speak("File save nahi ho payi.")
        return

    speak(f"Code ready. Saved as {os.path.basename(path)} in the jarvis_workspace folder.")
    print(f"Path: {path}")
    print("---- Preview (first 25 lines) ----")

    for line in code.splitlines()[:25]:
        print(line)

    print("----------------------------------")
    print("JARVIS: Is code ko maine run NAHI kiya. Pehle padh lo, phir khud chalana.")

    if confirm("JARVIS: VS Code mein kholu? (yes/no): "):
        open_in_vscode(path)


# ======================================================
# RESEARCH + SCREEN HELP
# ======================================================

def research_topic(topic):
    topic = topic.strip()

    if not topic:
        topic = input("JARVIS: Kis topic pe research karun? ").strip()

        if not topic:
            speak("Topic empty hai.")
            return

    if not brain_available():
        speak("Research ke liye AI brain chahiye. .env mein GEMINI_API_KEY daalo.")
        return

    prompt = (
        "Research this topic using up-to-date information and give a clear, factual summary "
        "in simple Hinglish (maximum 8 short sentences). Say clearly if something is uncertain "
        f"or you could not verify it.\n\nTopic: {topic}"
    )
    contents = [{"role": "user", "parts": [{"text": prompt}]}]

    speak("Research kar raha hoon...")
    live_search = True

    try:
        text, model, data = gemini_generate({"contents": contents, "tools": [{"google_search": {}}]})
    except BrainError as error:
        if error.kind in ("no_key", "bad_key", "network"):
            report_brain_error(error)
            return

        live_search = False

        try:
            text, model, data = gemini_generate({"contents": contents})
        except BrainError as second_error:
            report_brain_error(second_error)
            return

    speak(text)

    if not live_search:
        print("JARVIS: (Live Google search available nahi tha - ye model ke knowledge se jawab hai, verify kar lena.)")
        return

    try:
        chunks = data["candidates"][0]["groundingMetadata"]["groundingChunks"]
    except (KeyError, IndexError, TypeError):
        chunks = []

    sources = []

    for chunk in chunks:
        web = chunk.get("web") or {}

        if web.get("uri"):
            sources.append((web.get("title", "source"), web["uri"]))

    if sources:
        emit("Sources:")

        for title, uri in sources[:5]:
            emit(f"- {title}: {uri}")

    print("JARVIS: Important baat ke liye sources khud bhi check kar lena.")


def explain_screen(question=""):
    if ImageGrab is None:
        speak("Screen feature ke liye Pillow chahiye: pip install Pillow")
        return

    if not brain_available():
        speak("Screen explain karne ke liye AI brain chahiye. .env mein GEMINI_API_KEY daalo.")
        return

    print("JARVIS: Screenshot Google ke Gemini ko bheja jayega (free tier data Google use kar sakta hai).")
    print("JARVIS: Passwords ya private cheezein screen pe ho to mat bhejna.")

    if not confirm("JARVIS: Continue? (yes/no): "):
        speak("Cancelled.")
        return

    print("JARVIS: 4 second mein screenshot lunga. Jo window explain karni hai use saamne laao...")
    time.sleep(4)

    try:
        image = ImageGrab.grab()
        image.thumbnail((1600, 1600))
        buffer = io.BytesIO()
        image.save(buffer, format="PNG")
        encoded = base64.b64encode(buffer.getvalue()).decode("ascii")
    except Exception as error:
        speak("Screenshot nahi le paya.")
        print(error)
        return

    task = question.strip() or (
        "Explain what is on the screen. If there is an error message, explain it in simple words "
        "and tell how to fix it step by step."
    )
    prompt = f"This is a screenshot of Ansh's laptop screen. {task} Answer in simple Hinglish, maximum 8 short sentences."

    payload = {
        "contents": [{
            "role": "user",
            "parts": [
                {"text": prompt},
                {"inlineData": {"mimeType": "image/png", "data": encoded}},
            ],
        }]
    }

    try:
        text, model, data = gemini_generate(payload)
    except BrainError as error:
        report_brain_error(error)
        return

    speak(text)


# ======================================================
# DEVELOPER MODE (read-only review of JARVIS's own code)
# ======================================================

def review_project():
    """The AI reads main.py and hud.html and writes a report. It changes NOTHING."""
    if not brain_available():
        speak("Review ke liye AI brain chahiye. .env mein GEMINI_API_KEY daalo.")
        return

    sources = []

    for name, path in (("main.py", os.path.abspath(__file__)), ("hud.html", HUD_FILE)):
        try:
            with open(path, "r", encoding="utf-8") as file:
                sources.append((name, file.read()))
        except OSError:
            continue

    if not sources:
        speak("Project files nahi mili.")
        return

    total = sum(len(text) for name, text in sources)

    if total > 400000:
        speak("Project review ke liye bahut bada hai.")
        return

    names = ", ".join(f"{name} ({len(text) // 1000} KB)" for name, text in sources)
    print(f"JARVIS: Ye files Google ke Gemini ko bheji jayengi: {names}")
    print("JARVIS: .env, API keys aur jarvis_data kabhi nahi bheje jaate. Free tier ka data Google use kar sakta hai.")

    if not confirm("JARVIS: Continue? (yes/no): "):
        audit("local", "review project", "", "cancelled")
        speak("Cancelled.")
        return

    code_text = "\n\n".join(f"===== FILE: {name} =====\n{text}" for name, text in sources)

    prompt = (
        "You are a senior Python engineer reviewing a personal AI assistant project written by a student "
        "(main.py plus hud.html). Write a prioritized review in simple Hinglish (Hindi words in English letters). "
        "Sections: 1) Top 5 bugs or risks (name the exact function for each), 2) Security concerns, "
        "3) Structure and maintainability (suggest how to split main.py into modules), 4) Quick wins "
        "(small safe changes). Rules: mention only functions that really exist in the code, say clearly when you "
        "are unsure, write at most 12 lines of code in total, no marketing language. Output plain markdown.\n\n"
        + code_text
    )

    speak("Code review chal raha hai, thoda time lagega...")
    audit("local", "review project", names, "sent to Gemini")

    try:
        text, model, data = gemini_generate(
            {"contents": [{"role": "user", "parts": [{"text": prompt}]}]},
            models=model_chain(get_code_model()),
            timeout=120,
        )
    except BrainError as error:
        report_brain_error(error)
        return

    os.makedirs(WORKSPACE_DIR, exist_ok=True)
    path = unique_path(WORKSPACE_DIR, "review_" + datetime.now().strftime("%Y%m%d_%H%M") + ".md")

    try:
        with open(path, "w", encoding="utf-8", newline="\n") as file:
            file.write(text + "\n")
    except OSError:
        speak("Report save nahi ho payi.")
        print(text)
        return

    speak(f"Review ready. Report saved as {os.path.basename(path)} in jarvis_workspace. Maine kuch change nahi kiya.")
    print("-" * 40)
    print(text)
    print("-" * 40)
    print("JARVIS: Ye AI ki raay hai. Kisi bhi change se pehle khud check kar aur git commit kar le.")


# ======================================================
# VOICE INPUT
# ======================================================

IN_VOICE_MODE = False

WAKE_VARIANTS = ["jarvis", "jarwis", "jarvish", "\u091c\u093e\u0930\u094d\u0935\u093f\u0938", "\u091c\u093e\u0930\u0935\u093f\u0938"]

STOP_PHRASES = [
    "stop listening", "typing mode", "exit voice mode", "stop voice mode",
    "band karo", "bas karo", "sunna band karo",
    "\u092c\u0902\u0926 \u0915\u0930\u094b", "\u092c\u0938 \u0915\u0930\u094b",
]


def strip_wake_word(text):
    """Returns (heard_wake_word, text_without_wake_word)."""
    lowered = text.lower()

    for variant in WAKE_VARIANTS:
        position = lowered.find(variant)

        if position != -1:
            rest = (text[:position] + " " + text[position + len(variant):]).strip(" ,.!?")
            return True, rest

    return False, text


class VoiceInputError(Exception):
    pass


def listen_once(recognizer, microphone):
    language = get_setting("listen_lang", "en-IN")

    try:
        with microphone as source:
            print("(Listening...)")
            audio = recognizer.listen(source, timeout=8, phrase_time_limit=12)

    except sr.WaitTimeoutError:
        return ""

    try:
        return recognizer.recognize_google(audio, language=language).strip()

    except sr.UnknownValueError:
        return ""

    except sr.RequestError as error:
        raise VoiceInputError(str(error))


def voice_mode():
    global IN_VOICE_MODE

    if IN_VOICE_MODE:
        speak("Voice mode pehle se on hai.")
        return True

    if sr is None:
        speak("Voice input ke liye ye chalao: pip install SpeechRecognition PyAudio")
        return True

    try:
        microphone = sr.Microphone()
        recognizer = sr.Recognizer()

        with microphone as source:
            recognizer.adjust_for_ambient_noise(source, duration=1)

    except Exception as error:
        speak("Microphone start nahi hua. Windows privacy settings mein mic access check karo.")
        print(error)
        return True

    wake_required = bool(get_setting("wake_word_required", False))
    language = get_setting("listen_lang", "en-IN")

    speak("Voice mode on. Boliye. Band karne ke liye 'stop listening' bolo.")
    print(f"(Language: {language}. Wake word required: {wake_required})")

    IN_VOICE_MODE = True
    failures = 0

    try:
        while True:
            try:
                text = listen_once(recognizer, microphone)
                failures = 0

            except VoiceInputError as error:
                failures += 1
                print("JARVIS: Speech service error:", error)

                if failures >= 3:
                    speak("Speech service baar baar fail ho rahi hai. Voice mode band kar raha hoon.")
                    break

                continue

            if not text:
                continue

            print(f"You (voice): {text}")

            if text.strip(" .!?").lower() in STOP_PHRASES:
                speak("Voice mode off. Ab type karo.")
                break

            if wake_required:
                heard, text = strip_wake_word(text)

                if not heard:
                    continue

                if not text:
                    speak("Ji boss?")
                    continue

            if process_input(text) == "exit":
                return "exit"

    except KeyboardInterrupt:
        print()
        speak("Voice mode off.")

    finally:
        IN_VOICE_MODE = False

    return True


# ======================================================
# HELP LIST
# ======================================================

HELP_COMMANDS = [
    "--- Talk / AI ---",
    "ask <question>        (force the AI brain)",
    "any normal sentence in Hinglish/English (AI brain)",
    "ai status | ai models | ai model <name> | ai debug on | ai debug off | reset chat",
    "research <topic>",
    "write code <what you want>",
    "explain screen",
    "--- Voice ---",
    "listen   (voice mode)  | stop listening (say it in voice mode)",
    "hindi mode | english mode      (what language you speak)",
    "wake word on | wake word off",
    "voice on | voice off | list voices | use voice <number> | hindi voice",
    "voice speed fast | normal | slow",
    "voice engine edge | voice engine sapi | edge voice swara/madhur/neerja/prabhat | edge voices",
    "--- Developer and security ---",
    "review project   (AI reads main.py and writes a report, changes nothing)",
    "show log | show log blocked | clear log",
    "--- Reminders, dashboard, phone ---",
    "remind me in 10 minutes to <task> | remind me at 6:30 pm to <task> | timer 5 minutes",
    "10 minute baad paani peena yaad dilana | show reminders | cancel reminder <n>",
    "hud on | hud off     (futuristic dashboard in the browser)",
    "phone setup | phone on | phone off | phone status     (Telegram)",
    "--- Memory and tasks ---",
    "remember <fact> | show memory | forget <number> | forget last | forget all",
    "add task <task> | show tasks | task done <number> | clear completed tasks",
    "--- Basics ---",
    "hello", "time", "date", "your name", "who created you", "how are you",
    "calc", "help", "exit", "clear",
    "--- Files and folders ---",
    "open folder", "open file", "search file", "search folder",
    "create folder", "create file", "read file", "write to file",
    "add text to file", "copy file", "move file", "delete file",
    "rename file", "rename folder", "list folder", "show folder contents",
    "--- System ---",
    "system info", "pc information", "battery", "cpu usage", "ram usage",
    "disk usage", "storage information", "uptime", "pc running time",
    "volume up", "volume down", "mute", "unmute",
    "wifi status", "internet status", "wifi name",
    "--- Web ---",
    "search web", "google search", "open website",
    "open youtube", "open google", "open gmail", "open spotify",
    "--- Windows tools ---",
    "open task manager", "open resource monitor", "open control panel",
    "open device manager", "open sound settings", "open bluetooth settings",
    "open display settings", "open network settings",
    "open personalization settings", "open storage settings",
    "lock pc", "open recycle bin", "show desktop", "open task view",
    "minimize all windows", "maximize window", "minimize window",
    "switch window", "switch between windows", "open quick settings",
    "take screenshot", "open notification center", "show notifications",
    "--- Apps and folders ---",
    "open notepad", "open calculator", "open paint", "open browser",
    "open chrome", "open settings", "open vscode", "open cmd",
    "open file explorer", "open downloads", "open documents", "open desktop",
]


# ======================================================
# COMMAND HANDLER
# ======================================================

EXPLICIT_PREFIXES = (
    "remember ", "forget ", "add task", "task done", "complete task",
    "write code", "code ", "research ", "ask ", "ai model", "use voice",
    "voice speed", "explain screen", "yaad rakho",
    "cancel reminder", "delete reminder",
)


def is_explicit_command(command):
    return command.startswith(EXPLICIT_PREFIXES) or is_reminder_sentence(command)


def after_prefix(command, raw, prefixes):
    """If command starts with one of the prefixes, return the rest of the ORIGINAL text."""
    for prefix in prefixes:
        if command.startswith(prefix):
            return raw[len(prefix):].strip()

    return None


def handle_builtin(command, raw=None):
    """Runs a typed/spoken command.

    Returns None  -> command not recognised
            True  -> command handled
            "exit" -> JARVIS should shut down
    """
    raw = raw if raw is not None else command

    # ---------- Commands that carry extra text (checked first) ----------
    if is_reminder_sentence(command):
        if handle_reminder_command(command):
            return True

    argument = after_prefix(command, raw, ("cancel reminder ", "delete reminder "))
    if argument is not None:
        reminder_cancel(argument)
        return True

    argument = after_prefix(command, raw, ("remember that ", "remember ", "yaad rakho "))
    if argument is not None:
        ok, message = memory_add(argument)
        speak(message)
        return True

    argument = after_prefix(command, raw, ("forget ",))
    if argument is not None:
        memory_forget(argument)
        return True

    argument = after_prefix(command, raw, ("add task ", "add task:"))
    if argument is not None:
        task_add(argument)
        return True

    argument = after_prefix(command, raw, ("task done ", "complete task "))
    if argument is not None:
        task_done(argument)
        return True

    argument = after_prefix(command, raw, ("write code ", "code "))
    if argument is not None or command == "write code":
        code_assistant(argument or "")
        return True

    argument = after_prefix(command, raw, ("research ",))
    if argument is not None:
        research_topic(argument)
        return True

    argument = after_prefix(command, raw, ("ask ",))
    if argument is not None:
        if not brain_available():
            speak("AI brain off hai. .env file mein GEMINI_API_KEY daalo.")
        elif argument:
            if handle_with_brain(argument, announce_errors=True) == "empty":
                speak("Samajh nahi aaya, dobara bolo.")
        return True

    argument = after_prefix(command, raw, ("ai model ",))
    if argument is not None:
        if argument:
            set_setting("chat_model", argument.strip())
            speak(f"AI model set to {argument.strip()}.")
        return True

    argument = after_prefix(command, raw, ("edge voice ",))
    if argument is not None:
        name = argument.strip()
        full = EDGE_VOICES.get(name.lower())

        if full is None and re.fullmatch(r"[a-z]{2,3}-[A-Z]{2}-\w+Neural", name):
            full = name

        if full is None:
            speak("Naam likho: swara, madhur, neerja ya prabhat. 'edge voices' se poori list dekh sakte ho.")
        else:
            set_setting("edge_voice", full)
            audit("local", "edge voice", full, "ok")
            speak(f"Online voice set to {full}.")
        return True

    argument = after_prefix(command, raw, ("use voice ",))
    if argument is not None:
        voices = get_voice_list()

        if argument.isdigit() and 1 <= int(argument) <= len(voices):
            select_voice(int(argument) - 1)
            set_setting("voice_name", voices[int(argument) - 1])
            speak("Voice changed. Ye meri nayi awaaz hai.")
        else:
            speak("Voice number galat hai. 'list voices' chalao.")
        return True

    argument = after_prefix(command, raw, ("voice speed ",))
    if argument is not None:
        speeds = {"fast": 2, "normal": 0, "slow": -2}
        key = argument.strip().lower()

        if speaker is not None and key in speeds:
            speaker.Rate = speeds[key]
            set_setting("voice_rate", speeds[key])
            speak(f"Voice speed {key}.")
        else:
            speak("Likho: voice speed fast, normal ya slow.")
        return True

    # ---------- Exact / keyword commands ----------
    if any(word in command.split() for word in ["hello", "hi", "hey", "namaste"]):
        speak(random.choice(GREETINGS))

    elif command in ("listen", "voice mode", "start listening", "start voice mode"):
        return voice_mode()

    elif command in ("hindi mode", "set language hindi"):
        set_setting("listen_lang", "hi-IN")
        speak("Ab main Hindi samjhunga. Aap Hindi ya Hinglish bol sakte ho.")

    elif command in ("english mode", "set language english"):
        set_setting("listen_lang", "en-IN")
        speak("English listening mode on.")

    elif command == "wake word on":
        set_setting("wake_word_required", True)
        speak("Wake word on. Voice mode mein pehle 'Jarvis' bolna padega.")

    elif command == "wake word off":
        set_setting("wake_word_required", False)
        speak("Wake word off.")

    elif "voice off" in command:
        set_voice(False)
        print("JARVIS: Voice turned off. Text mode only.")

    elif "voice on" in command:
        if set_voice(True):
            speak("Voice turned on.")
        else:
            print("JARVIS: Voice engine is not available.")

    elif command == "list voices":
        voices = get_voice_list()

        if not voices:
            print("JARVIS: No voices found.")
        else:
            print("JARVIS: Installed voices:")

            for number, name in enumerate(voices, start=1):
                print(f"{number}. {name}")

            print("Use: use voice <number>")

    elif command == "hindi voice":
        voices = get_voice_list()
        chosen = None

        for index, name in enumerate(voices):
            if "hindi" in name.lower():
                chosen = index
                break

        if chosen is None:
            speak("Hindi voice installed nahi hai.")
            print("Windows Settings > Time & language > Speech > Manage voices > Add voices > Hindi (India)")
        else:
            select_voice(chosen)
            set_setting("voice_name", voices[chosen])
            speak("Hindi voice on.", "\u0939\u093f\u0902\u0926\u0940 \u0935\u0949\u092f\u0938 \u0911\u0928\u0964")

    elif command == "ai status":
        print("JARVIS: AI status")
        print("API key found:", "yes" if get_api_key() else "NO (add GEMINI_API_KEY in .env)")
        print("AI brain on:", brain_available())
        print("Chat model:", get_chat_model())
        print("Code model:", get_code_model())
        print("Listening language:", get_setting("listen_lang", "en-IN"))
        print("AI debug:", get_setting("ai_debug", False))
        print("Voice engine:", get_setting("voice_engine", "sapi"), "| online voice:", edge_voice_name(),
              "| edge-tts installed:", edge_tts is not None, "| online voice disabled this session:", EDGE_STATE["broken"])
        print("Voice installed:", speaker is not None, "| Hindi voice selected:", current_voice_is_hindi())
        print("Memory items:", len(load_memory()), "| Tasks:", len(load_tasks()))

    elif command in ("ai debug on", "ai debug off"):
        turn_on = command.endswith("on")
        set_setting("ai_debug", turn_on)
        speak("AI debug on. Ab AI ka raw jawab bhi dikhega." if turn_on else "AI debug off.")

    elif command == "voice engine edge":
        if edge_tts is None:
            speak("Online voice ke liye ye chalao: pip install edge-tts")
        elif not hasattr(ctypes, "windll"):
            speak("Ye feature sirf Windows pe chalta hai.")
        else:
            set_setting("voice_engine", "edge")
            EDGE_STATE["failures"] = 0
            EDGE_STATE["broken"] = False
            audit("local", "voice engine", "edge", "ok")
            speak(
                "Online voice on. Ye Microsoft ki free neural awaaz hai, internet chahiye.",
                "ऑनलाइन वॉयस चालू। ये माइक्रोसॉफ्ट की मुफ़्त न्यूरल आवाज़ है, इंटरनेट चाहिए।",
            )

    elif command == "voice engine sapi":
        set_setting("voice_engine", "sapi")
        audit("local", "voice engine", "sapi", "ok")
        speak("Windows voice on.")

    elif command == "edge voices":
        if edge_tts is None:
            speak("Online voice ke liye ye chalao: pip install edge-tts")
        else:
            try:
                voices = asyncio.run(edge_tts.list_voices())
            except Exception as error:
                speak("Voices ki list nahi mil payi. Internet check karo.")
                print(str(error)[:100])
            else:
                shown = [v for v in voices if v.get("Locale") in ("hi-IN", "en-IN")]
                speak(f"{len(shown)} Hindi aur Indian English voices mili:")

                for voice in shown:
                    emit(f"- {voice.get('ShortName')} ({voice.get('Gender')})")

                print("Use: edge voice swara | madhur | neerja | prabhat  (ya poora naam)")

    elif command in ("review project", "developer review"):
        review_project()

    elif command in ("show log", "audit log", "show audit log"):
        audit_show()

    elif command in ("show log blocked", "show blocked", "blocked log"):
        audit_show(only_blocked=True)

    elif command in ("clear log", "clear audit log"):
        audit_clear()

    elif command == "ai models":
        list_gemini_models()

    elif command in ("reset chat", "clear chat"):
        CHAT_HISTORY.clear()
        speak("Chat history clear ho gayi.")

    elif command in ("show memory", "what do you remember", "my memory"):
        memory_show()

    elif command in ("show tasks", "my tasks", "pending tasks", "show my tasks"):
        task_show()

    elif command in ("clear completed tasks", "clear done tasks"):
        task_clear_done()

    elif command in ("show reminders", "my reminders", "pending reminders"):
        reminder_show()

    elif command in ("clear reminders", "cancel all reminders"):
        reminder_clear()

    elif command == "hud on":
        hud_start()

    elif command == "hud off":
        hud_stop()

    elif command == "hud status":
        if HUD_SERVER is None:
            speak("HUD off hai. 'hud on' likho.")
        else:
            speak("HUD on hai.")
            print(hud_url())

    elif command == "phone setup":
        phone_setup()

    elif command == "phone on":
        phone_start()

    elif command == "phone off":
        phone_stop()

    elif command == "phone status":
        speak("Phone control on hai." if phone_running() else "Phone control off hai.")

    elif "screen" in command and (
        "explain" in command or "analyze" in command or "analyse" in command or "on my screen" in command
    ):
        explain_screen()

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
        emit(f"Operating System: {platform.system()}")
        emit(f"OS Version: {platform.version()}")
        emit(f"Machine: {platform.machine()}")
        emit(f"Processor: {platform.processor()}")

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
            return True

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
            return True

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
                audit("local", "create folder", new_folder, "ok")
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

                audit("local", "create file", new_file, "ok")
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

                audit("local", "write to file", file_path, "ok")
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
                    audit("local", "copy file", f"{source_path} -> {destination_path}", "ok")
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
                    audit("local", "move file", f"{source_path} -> {destination_path}", "ok")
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
                    audit("local", "delete file", file_path, "ok")
                    speak("File deleted successfully.")

                except OSError:
                    speak("Unable to delete the file.")

            else:
                audit("local", "delete file", file_path, "cancelled")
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
                        audit("local", "rename file", f"{file_path} -> {new_path}", "ok")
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
                        audit("local", "rename folder", f"{folder_path} -> {new_path}", "ok")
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
            if item.startswith("---"):
                print(f"\n{item}")
            else:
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
        return "exit"

    else:
        return None

    return True


GREETINGS = [
    "Hello boss! How can I help you?",
    "Welcome back, boss!",
    "At your service, Ansh!",
    "Systems ready. What's the plan?"
]


# ======================================================
# HINGLISH SHORTCUTS (work even without the AI brain)
# ======================================================

HINGLISH_ALIASES = [
    # (must contain one of these words, and one of these helper words, command)
    (("cpu",), ("use", "usage", "kitna", "kitni", "load", "check", "batao"), "cpu usage"),
    (("ram", "memory"), ("use", "usage", "kitna", "kitni", "bachi", "free", "check", "batao"), "ram usage"),
    (("disk", "storage", "space"), ("kitna", "kitni", "bachi", "bacha", "free", "check", "batao"), "disk usage"),
    (("volume", "awaaz", "awaz", "sound"), ("badhao", "badha", "increase", "up", "zyada", "tez", "loud"), "volume up"),
    (("volume", "awaaz", "awaz", "sound"), ("kam", "ghatao", "ghata", "down", "decrease", "dheere", "low"), "volume down"),
    (("internet",), ("chal", "chalu", "working", "check", "status", "hai"), "internet status"),
    (("tarikh",), (), "date"),
    (("samay", "waqt"), (), "time"),
]


def hinglish_alias(command):
    words = set(re.findall(r"[a-z0-9\-]+", command))

    for keywords, helpers, target in HINGLISH_ALIASES:
        if words & set(keywords) and (not helpers or words & set(helpers)):
            return target

    return None


# ======================================================
# ROUTER: decides who handles each sentence
# ======================================================

def process_input(raw):
    """Handles one typed or spoken sentence. Returns "exit" when JARVIS should stop."""
    raw = raw.strip()
    command = raw.lower()

    if not command:
        return True

    log_event("You", raw)
    audit("voice" if IN_VOICE_MODE else "typed", "command", raw)

    if try_quick_calculation(command):
        return True

    brain_tried = False

    # Long sentences or Hindi script -> AI brain first (keywords would misfire)
    if (
        brain_available()
        and not is_explicit_command(command)
        and (len(command.split()) > 4 or not command.isascii())
    ):
        brain_tried = True

        if handle_with_brain(raw, announce_errors=False) == "ok":
            return True

    result = handle_builtin(command, raw)

    if result is not None:
        return result

    alias = hinglish_alias(command)

    if alias:
        return handle_builtin(alias, alias)

    # Unknown short command -> let the AI brain try
    if brain_available() and not brain_tried:
        if handle_with_brain(raw, announce_errors=True) == "empty":
            speak("Samajh nahi aaya, dobara bolo.")
    else:
        speak("Sorry, I don't know that command yet.")

        if not brain_available():
            print("Tip: add GEMINI_API_KEY in the .env file to turn on the AI brain.")

    return True


# ======================================================
# REMOTE CONTROL (HUD page + phone) - only SAFE commands
# ======================================================

REMOTE_LOCK = threading.Lock()

REMOTE_PREFIXES = (
    "remember ", "add task ", "task done ", "complete task ", "research ", "ask ",
    "remind", "timer ", "set timer", "set a timer", "cancel reminder ", "delete reminder ",
)

REMOTE_EXACT = (
    "show memory", "show tasks", "my tasks", "pending tasks", "show reminders",
    "my reminders", "pending reminders", "reset chat", "forget last", "forget it",
    "hello", "hi", "hey", "how are you", "who are you", "your name",
)


def remote_command_allowed(command):
    if command in SAFE_COMMANDS or command in REMOTE_EXACT:
        return True

    if command.startswith(REMOTE_PREFIXES):
        return True

    if command.startswith("forget ") and command[7:].strip().isdigit():
        return True

    return False


def process_remote(text, source):
    """Runs one command that came from the HUD page or the phone.

    It never asks questions on the keyboard and only runs safe commands.
    Returns the list of lines that JARVIS answered.
    """
    text = (text or "").strip()[:400]

    if not text:
        return []

    with REMOTE_LOCK:
        THREAD_LOCAL.sink = []
        THREAD_LOCAL.silent = (source == "phone")
        THREAD_LOCAL.source = source
        log_event(f"You ({source})", text)
        audit(source, "command", text, "allowed" if remote_command_allowed(text.lower()) else "not in safe list")

        try:
            command = text.lower()
            handled = False

            if try_quick_calculation(command):
                handled = True

            elif remote_command_allowed(command):
                handled = handle_builtin(command, text) is not None

            if not handled:
                if brain_available():
                    if handle_with_brain(text, announce_errors=True) == "empty":
                        speak("Samajh nahi aaya, dobara bolo.")
                else:
                    alias = hinglish_alias(command)

                    if alias in SAFE_COMMANDS:
                        handle_builtin(alias, alias)
                    else:
                        speak("Ye command yahan se allowed nahi hai, ya samajh nahi aaya.")

            return list(THREAD_LOCAL.sink)

        finally:
            THREAD_LOCAL.sink = None
            THREAD_LOCAL.silent = False
            THREAD_LOCAL.source = "local"


# ======================================================
# HUD DASHBOARD (local web page, only on this PC)
# ======================================================

try:
    HUD_PORT = int(os.environ.get("HUD_PORT", "8765"))
except ValueError:
    HUD_PORT = 8765

HUD_FILE = os.path.join(BASE_DIR, "hud.html")
HUD_SERVER = None
HUD_TOKEN = ""


def hud_url():
    return f"http://127.0.0.1:{HUD_PORT}/?t={HUD_TOKEN}"


def hud_state():
    battery = None

    try:
        info = psutil.sensors_battery()

        if info is not None:
            battery = {"percent": info.percent, "plugged": bool(info.power_plugged)}
    except Exception:
        pass

    try:
        disk_free = psutil.disk_usage("C:\\").free / (1024 ** 3)
    except Exception:
        disk_free = None

    try:
        uptime = time.time() - psutil.boot_time()
    except Exception:
        uptime = 0

    status = STATE.get("status", "idle")

    if status == "idle" and IN_VOICE_MODE:
        status = "listening"

    reminders = []

    for item in reminders_pending()[:8]:
        reminders.append({
            "text": item.get("text", ""),
            "at": datetime.fromtimestamp(item.get("due", 0)).strftime("%d %b %I:%M %p"),
        })

    return {
        "status": status,
        "cpu": psutil.cpu_percent(interval=None),
        "ram": psutil.virtual_memory().percent,
        "battery": battery,
        "disk_free_gb": disk_free,
        "uptime_sec": uptime,
        "tasks": [item.get("text", "") for item in load_tasks() if not item.get("done")][:8],
        "reminders": reminders,
        "brain": brain_available(),
        "voice": bool(VOICE_ENABLED and speaker is not None),
        "listen_lang": get_setting("listen_lang", "en-IN"),
        "phone": phone_running(),
        "log": list(LOG)[-30:],
    }


class HudHandler(http.server.BaseHTTPRequestHandler):
    server_version = "JarvisHUD"

    def log_message(self, format, *args):
        pass

    def _allowed(self):
        host = self.headers.get("Host", "")

        if host not in (f"127.0.0.1:{HUD_PORT}", f"localhost:{HUD_PORT}"):
            return False

        token = parse_qs(urlparse(self.path).query).get("t", [""])[0]
        return bool(HUD_TOKEN) and secrets.compare_digest(token.encode("utf-8"), HUD_TOKEN.encode("utf-8"))

    def _send(self, code, body, content_type):
        data = body if isinstance(body, bytes) else body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")

        if content_type.startswith("text/html"):
            self.send_header(
                "Content-Security-Policy",
                "default-src 'self'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; img-src data:",
            )

        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if not self._allowed():
            self._send(403, "Forbidden", "text/plain; charset=utf-8")
            return

        path = urlparse(self.path).path

        if path == "/":
            try:
                with open(HUD_FILE, "rb") as file:
                    page = file.read()
            except OSError:
                self._send(404, "hud.html not found next to main.py", "text/plain; charset=utf-8")
                return

            self._send(200, page, "text/html; charset=utf-8")

        elif path == "/state":
            self._send(200, json.dumps(hud_state(), ensure_ascii=False), "application/json; charset=utf-8")

        else:
            self._send(404, "Not found", "text/plain; charset=utf-8")

    def do_POST(self):
        if not self._allowed():
            self._send(403, "Forbidden", "text/plain; charset=utf-8")
            return

        if urlparse(self.path).path != "/command":
            self._send(404, "Not found", "text/plain; charset=utf-8")
            return

        if "application/json" not in self.headers.get("Content-Type", ""):
            self._send(415, "JSON only", "text/plain; charset=utf-8")
            return

        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            length = 0

        if length <= 0 or length > 2000:
            self._send(400, "Bad length", "text/plain; charset=utf-8")
            return

        try:
            data = json.loads(self.rfile.read(length).decode("utf-8"))
        except ValueError:
            self._send(400, "Bad JSON", "text/plain; charset=utf-8")
            return

        text = str(data.get("text", "")).strip() if isinstance(data, dict) else ""

        if not text:
            self._send(400, "Empty command", "text/plain; charset=utf-8")
            return

        output = process_remote(text, "hud")
        self._send(200, json.dumps({"output": output}, ensure_ascii=False), "application/json; charset=utf-8")


def hud_start():
    global HUD_SERVER, HUD_TOKEN

    if HUD_SERVER is not None:
        speak("HUD pehle se on hai.")
        print(hud_url())
        return True

    if not os.path.isfile(HUD_FILE):
        speak("hud.html file main.py ke saath wale folder mein nahi mili.")
        return False

    custom_token = os.environ.get("HUD_TOKEN", "").strip()
    HUD_TOKEN = custom_token if len(custom_token) >= 8 else secrets.token_urlsafe(12)

    try:
        HUD_SERVER = http.server.ThreadingHTTPServer(("127.0.0.1", HUD_PORT), HudHandler)
    except OSError:
        speak("HUD start nahi hua. Shayad port busy hai. .env mein HUD_PORT=8800 jaisa naya number daalo.")
        return False

    threading.Thread(target=HUD_SERVER.serve_forever, daemon=True).start()
    audit("local", "hud on", f"port {HUD_PORT}", "ok")
    speak("HUD on. Browser mein dashboard khul raha hai.")
    print(hud_url())
    print("(Full screen ke liye us page pe F11 dabao.)")
    webbrowser.open(hud_url())
    return True


def hud_stop():
    global HUD_SERVER

    if HUD_SERVER is None:
        speak("HUD pehle se off hai.")
        return

    HUD_SERVER.shutdown()
    HUD_SERVER.server_close()
    HUD_SERVER = None
    audit("local", "hud off", "", "ok")
    speak("HUD off.")


# ======================================================
# PHONE CONTROL (Telegram bot)
# ======================================================

PHONE_THREAD = None
PHONE_STOP = threading.Event()

PHONE_HELP = (
    "JARVIS phone link. Aap ye bhej sakte ho:\n"
    "cpu usage, ram usage, battery, time, date, uptime\n"
    "volume up, volume down, mute, open notepad\n"
    "remind me in 10 minutes to drink water\n"
    "add task <kaam>, show tasks, remember <baat>, show memory\n"
    "ask <sawaal>, research <topic>\n"
    "Ya normal Hinglish mein likho. Files delete karna, PC lock karna aur code chalana yahan se band hai."
)


def telegram_token():
    return os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()


def phone_chat_id():
    try:
        return int(os.environ.get("TELEGRAM_CHAT_ID", "").strip())
    except ValueError:
        return None


def telegram_call(method, payload=None, timeout=35):
    token = telegram_token()
    url = f"https://api.telegram.org/bot{token}/{method}"
    request = urllib.request.Request(
        url,
        data=json.dumps(payload or {}).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            data = json.loads(response.read().decode("utf-8"))
    except Exception as error:
        raise RuntimeError(str(error).replace(token, "***"))

    if not data.get("ok"):
        raise RuntimeError("Telegram error: " + str(data.get("description", "unknown")))

    return data


def phone_running():
    return PHONE_THREAD is not None and PHONE_THREAD.is_alive() and not PHONE_STOP.is_set()


def phone_send(chat_id, text):
    text = str(text) or "Done."

    for start in range(0, len(text), 3500):
        try:
            telegram_call("sendMessage", {"chat_id": chat_id, "text": text[start:start + 3500]}, timeout=15)
        except RuntimeError:
            return


def push_phone(text):
    """Sends a message to the phone (used for reminders) if the phone link is on."""
    chat_id = phone_chat_id()

    if chat_id is not None and phone_running():
        phone_send(chat_id, text)


def handle_phone_message(chat_id, text):
    text = (text or "").strip()

    if not text:
        return

    if text.lower() in ("/start", "/help", "help"):
        phone_send(chat_id, PHONE_HELP)
        return

    lines = process_remote(text, "phone")
    phone_send(chat_id, "\n".join(lines) if lines else "Done.")


def phone_loop():
    offset = 0
    failures = 0
    warned = set()

    while not PHONE_STOP.is_set():
        try:
            data = telegram_call(
                "getUpdates",
                {"timeout": 25, "offset": offset, "allowed_updates": ["message"]},
                timeout=40,
            )
            failures = 0
        except RuntimeError as error:
            failures += 1

            if failures == 1 or failures % 10 == 0:
                print(f"JARVIS: (Phone link problem: {error})")

            PHONE_STOP.wait(min(30, 2 * failures))
            continue

        for update in data.get("result", []):
            offset = max(offset, update.get("update_id", 0) + 1)
            message = update.get("message") or {}
            chat_id = (message.get("chat") or {}).get("id")

            if chat_id != phone_chat_id():
                if chat_id not in warned:
                    warned.add(chat_id)
                    print("JARVIS: (Ignored a Telegram message from an unknown chat.)")
                continue

            try:
                handle_phone_message(chat_id, message.get("text") or "")
            except Exception as error:
                print("JARVIS: (Phone command error:", error, ")")


def phone_setup():
    if not telegram_token():
        speak("Pehle bot banao aur token .env mein daalo.")
        print("1. Telegram mein @BotFather kholo -> /newbot -> naam do -> token copy karo.")
        print("2. .env mein likho: TELEGRAM_BOT_TOKEN=tera_token")
        print("3. Apne naye bot ko Telegram mein 'hi' bhejo, phir yahan dobara 'phone setup' chalao.")
        return

    try:
        data = telegram_call("getUpdates", {"timeout": 0}, timeout=15)
    except RuntimeError as error:
        speak("Telegram se connect nahi ho paya. Token check karo.")
        print(error)
        return

    chats = {}

    for update in data.get("result", []):
        chat = (update.get("message") or {}).get("chat") or {}

        if chat.get("id") is not None:
            chats[chat["id"]] = chat.get("first_name") or chat.get("title") or ""

    if not chats:
        speak("Bot ko abhi koi message nahi mila. Telegram mein apne bot ko 'hi' bhejo, phir dobara 'phone setup' chalao.")
        return

    speak("Chat ID mil gayi. .env mein TELEGRAM_CHAT_ID likho aur JARVIS restart karo.")

    for chat_id, name in chats.items():
        print(f"TELEGRAM_CHAT_ID={chat_id}    ({name})")


def phone_start():
    global PHONE_THREAD

    if phone_running():
        speak("Phone control pehle se on hai.")
        return

    if not telegram_token():
        speak("TELEGRAM_BOT_TOKEN .env mein nahi hai. 'phone setup' chalao.")
        return

    if phone_chat_id() is None:
        speak("TELEGRAM_CHAT_ID .env mein nahi hai. 'phone setup' chalao.")
        return

    PHONE_STOP.clear()
    PHONE_THREAD = threading.Thread(target=phone_loop, daemon=True)
    PHONE_THREAD.start()
    audit("local", "phone on", "", "ok")
    speak("Phone control on. Telegram bot ko message bhejo.")
    phone_send(phone_chat_id(), "JARVIS phone link ON. 'help' likho.")


def phone_stop():
    if not phone_running():
        speak("Phone control pehle se off hai.")
        return

    PHONE_STOP.set()
    audit("local", "phone off", "", "ok")
    speak("Phone control off.")


# ======================================================
# MAIN LOOP
# ======================================================

def start_jarvis():
    init_voice()
    start_reminder_thread()

    print("=" * 35)
    print("       J.A.R.V.I.S.   v3.1")
    print("=" * 35)
    speak("JARVIS is online!")

    if brain_available():
        print(f"AI brain: ON ({get_chat_model()})")
    else:
        print("AI brain: OFF (add GEMINI_API_KEY in the .env file)")

    print("Type 'help' to see commands.")
    print("Type 'listen' for voice mode, 'hud on' for the dashboard.")
    print("Type 'exit' to shut down.")

    while True:
        try:
            raw = input("\nYou: ")
        except (EOFError, KeyboardInterrupt):
            print()
            speak("Shutting down. Goodbye, boss!")
            break

        if process_input(raw) == "exit":
            break


if __name__ == "__main__":
    start_jarvis()