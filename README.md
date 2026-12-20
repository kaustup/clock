# TimeSuite 4.0

![Today dashboard](docs/screenshot-today.png)

A personal time desk for Windows — today's classes, clocks, timers, alarms,
focus sessions, a weekly timetable and sticky notes in one app.

Originally built by Kaustup Dhakal. v4 is a complete rebuild of v3 on
PySide6 (Python 3.12): real autosave, wall-clock timers that survive
restarts, working dark/light themes with selectable accent colors, a system
tray, and a `Ctrl+K` command palette.

## Features

- **Today** — up-next class or alarm with live countdown, day timeline, focus progress
- **Clock** — digital + smooth analog clock, 6-day weather for any city, world clocks
- **Timers & alarms** — multiple timers (persist across restarts), stopwatch with laps and splits, repeating/snoozable alarms
- **Focus** — Pomodoro, Deep Work, Reading and custom sessions with real streaks, history and tasks
- **Timetable** — week view with today highlighted, overlap detection, class alerts, import/export
- **Notes** — searchable, pinnable cards that can pop out into floating windows

Shortcuts: `Ctrl+K` command palette · `Ctrl+1–7` switch page · `Ctrl+N` new note · `Ctrl+Q` quit

## Run from source

```powershell
py -3.12 -m pip install -r requirements.txt
py -3.12 timetable.py
```

## Build the exe

```powershell
py -3.12 -m pip install pyinstaller
py -3.12 -m PyInstaller timetable.spec --noconfirm
# output: dist\timetable.exe
```

## Data

Everything autosaves to `~/.timesuite/data.json`. If a v3 file
(`~/timesuite3.json`) exists, it is migrated automatically on first launch.

Weather via Open-Meteo (no API key). No account, no tracking.
