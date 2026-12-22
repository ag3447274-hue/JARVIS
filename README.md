# J.A.R.V.I.S. — Just A Rather Very Intelligent System

A personal AI assistant for Windows, written in Python by Ansh.
It understands typed and spoken commands (Hindi, Hinglish, English), controls the PC,
remembers things, sets reminders, talks to an AI model, and can be reached from a
local dashboard and from a phone (Telegram).

> Honest status of every feature (tested / new / planned): see [STATUS.md](STATUS.md).

## Requirements

- Windows 10/11, **64-bit Python 3.13**
- A free Gemini API key (for the AI brain) from Google AI Studio
- Optional: a Telegram bot (phone link), a microphone (voice mode)

## Install

```
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Create a file named `.env` (copy `.env.example`) and put your key in it:

```
GOOGLE_API_KEY=your_api_key_here
```

`.env` and `jarvis_data/` are private. They are listed in `.gitignore` and must never be committed or shared.

## Run

```
python main.py
```

Type at the `You:` prompt. Type `help` to see all commands, `listen` for voice mode, `hud on` for the dashboard.

## What it can do

| Area | Examples |
|---|---|
| Talk (AI brain) | `ask python kya hota hai`, or any normal Hinglish sentence |
| PC control | `open notepad`, `volume up`, `cpu usage`, `lock pc` |
| Files (typed only) | `create folder`, `read file`, `move file`, `delete file` (asks first) |
| Memory | `remember ...`, `show memory`, `forget last` |
| Tasks and reminders | `add task ...`, `remind me in 10 minutes to ...`, `timer 5 minutes` |
| Voice | `listen`, `hindi mode`, `wake word on`, `voice engine edge` |
| Code helper | `write code <idea>` (saved in `jarvis_workspace/`, never run automatically) |
| Research and screen | `research <topic>`, `explain screen` |
| Dashboard | `hud on` (needs `hud.html` next to `main.py`) |
| Phone | `phone setup`, `phone on` (Telegram) |
| Developer and security | `review project`, `show log`, `show log blocked` |

## Safety design

- The AI may only run commands from a fixed allow-list. Anything else is refused and logged.
- Phone and dashboard commands are limited to safe actions. No file operations, no code execution, no PC lock from remote.
- Generated code is saved to a file and shown to you. It is never executed by JARVIS.
- `audit.log` records what was attempted, who asked, and whether it was allowed or blocked. Passwords, OTPs and long ID numbers are never written.
- The dashboard listens on `127.0.0.1` only and needs a private token in its URL.
- Free-tier AI requests, speech recognition and the online voice send data to Google or Microsoft. Do not say or type private information.

## Files

| File | Purpose |
|---|---|
| `main.py` | the whole assistant |
| `hud.html` | dashboard page served by `hud on` |
| `requirements.txt` | Python packages |
| `.env.example` | template for your private `.env` |
| `jarvis_data/` | memory, tasks, reminders, settings, audit log (private) |
| `jarvis_workspace/` | generated code and review reports |

## Troubleshooting

- **AI brain OFF:** check `.env` has `GEMINI_API_KEY=...` (no quotes, no spaces), then restart.
- **Model not found:** run `ai models`, then put a listed name in `.env` as `GEMINI_MODEL=...`.
- **Free limit reached:** wait a while; JARVIS tries other free models automatically.
- **No Hindi Windows voice:** run `pip install edge-tts`, then `voice engine edge` (online, free).
- **Microphone not working:** Windows Settings → Privacy and security → Microphone → allow desktop apps.
- **Phone bot silent:** run `phone status`; make sure `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID` are in `.env`, then restart JARVIS.

## Roadmap

The long-term vision (context-aware assistant, memory knowledge graph, multi-agent system, visual control,
3D AI core interface, Android companion) lives in the vision documents. Features are added one verified step at a time.