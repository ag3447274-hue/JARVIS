# JARVIS — Feature Status

Last updated: 2026-12-19 (v3.1)

Labels used here:

- **Tested** = passed my simulated test suite AND Ansh's manual 11-round test marathon on his own PC (2026-12-19).
- **New, not yet run on the real PC** = passed simulated tests only.
- **Partial** = works with known limits.
- **Planned** = only an idea so far. Nothing is built.
- **Blocked** = not possible with the current tools or hardware.

## Tested

| Feature | Notes |
|---|---|
| Basic commands, safe calculator | greeting, time, date, uptime, math |
| System information | CPU, RAM, battery, disk, Wi-Fi, internet |
| PC control | apps, Windows settings pages, volume, window shortcuts, lock PC |
| Files and folders | create, read, write, copy, move, rename, delete (asks first), search, list |
| AI brain (Gemini) | Hinglish chat, runs allow-listed commands, model fallback, free-limit message |
| Hinglish shortcuts | work even without the AI brain |
| Memory | remember, show, forget; refuses passwords, OTPs, ID numbers |
| Tasks | add, show, done, clear completed |
| Reminders and timers | English and Hinglish, saved across restarts |
| Voice output | Windows voice (David, Zira) |
| Voice input | Google speech recognition, Hindi and English modes, optional wake word |
| Code helper | saves code to a file, never runs it, never creates script files like .bat |
| Research | Gemini with Google Search, shows sources |
| Screen explain | only after confirmation |
| HUD dashboard | local page, private token, safe commands only |
| Phone link (Telegram) | only your chat ID, safe commands only |

## New in v3.1, not yet run on the real PC

| Feature | What to check |
|---|---|
| Audit log | `show log`, `show log blocked`, `clear log` |
| Online Hindi voice (edge-tts) | `pip install edge-tts`, `voice engine edge`, `edge voices` |
| Developer review | `review project` writes a report and changes nothing |

## Partial and known limits

| Item | Limit |
|---|---|
| Windows Hindi voice | Windows voices installed from Settings are not visible to this app (only David and Zira). Online voice is the workaround. |
| Wake word | it is a text match after Google speech recognition, not an offline hot-word. JARVIS listens continuously in voice mode and audio goes to Google. |
| Voice mode confirmations | commands that ask yes or no still need the keyboard |
| Free AI tier | rate limits change without notice; data may be used by Google |
| Single file | `main.py` is large; splitting it into modules is planned |

## Planned (from the vision documents)

- 3D AI core wallpaper and interface (concept written, waiting for Ansh's approval)
- Structured and semantic memory, knowledge graph, memory editor
- Task planner with approvals, multi-agent system
- Model routing, cost tracking, local models
- Visual computer control, OCR
- Permission levels as a configurable policy, sandboxed code execution
- Self-diagnostics and recovery
- Plugin system
- Android companion app, secure pairing
- Offline-first hybrid mode

## Blocked or limited by hardware

- Movie-quality 3D at 60 fps on integrated Intel graphics. The wallpaper will be stylized and adaptive.
- Exact audio-synced waveform with the Windows voice (it does not expose audio levels).