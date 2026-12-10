# AGENTS.md

## Project Goal
- Python system monitor for USB-C/TFT displays (Turing, XuanFang, Kipye, WeAct) with 3 usage modes: main app (`main.py`), config tool (`configure.py`), and theme editor (`theme-editor.py`).
- The design clearly separates **sensor collection**, **theme rendering**, and **hardware driver** so multiple display revisions can be supported without changing business logic.

## Essential Architecture (read before coding)
- **Application entry point**: `main.py` orchestrates initialization, scheduler loop, tray icon, and OS signals.
- **Central config**: `library/config.py` loads `config.yaml`, then `res/themes/<THEME>/theme.yaml` with fallback to defaults.
- **LCD driver factory**: `library/display.py` selects the implementation via `REVISION` (`A/B/C/D/TUR_USB/WEACT_A/WEACT_B/SIMU`).
- **Hardware drivers**: `library/lcd/` contains `LcdComm*` classes (serial/USB) with a uniform API (`InitializeComm`, `DisplayBitmap`, `DisplayText`, `SetBrightness`, etc.).
- **Sensors and stats rendering**: `library/stats.py` collects metrics (CPU/GPU/RAM/disk/net/weather) and applies theme styles.
- **Scheduling**: `library/scheduler.py` uses decorators (`@schedule`, `@async_job`) plus a queue to serialize writes to the display.

## Data Flow (practical)
- `config.yaml` -> selects hardware/theme/options.
- `library/stats.py` -> retrieves values based on `HW_SENSORS` (`AUTO`, `PYTHON`, `LHM`, `STUB`).
- `library/display.py` + `LcdComm*` driver -> converts to image/text and pushes to the display.
- Dev mode without hardware: `REVISION: SIMU` writes a capture (`screencap.png`) through `library/lcd/lcd_simulated.py`.

## Critical Developer Workflows
- Install dependencies: `pip install -r requirements.txt`.
- Run app: `python main.py`.
- Configure via GUI: `python configure.py`.
- LCD API usage example: `python simple-program.py`.
- Windows packaging: `pyinstaller turing-system-monitor.spec` (bundles `main`, `configure`, `theme-editor`, `res/`, `external/`, `config.yaml`).

## Repository-Specific Conventions
- License header expected in `.py` files: `SPDX-License-Identifier: GPL-3.0-or-later` (see `main.py`).
- YAML-first configuration: avoid hardcoding; add options in `config.yaml` first, then load them in `library/config.py`.
- The project is multi-platform (Windows, macOS, Linux): new code must remain compatible across these platforms.
- Platform-specific code blocks are allowed when required, but prefer direct cross-platform implementations whenever possible.
- Hardware routing goes through `REVISION`; do not add a new revision outside the factory in `library/display.py`.
- Periodic updates go through `library/scheduler.py` (avoid ad-hoc parallel loops that write to the device).
- UI rendering depends on theme keys (example structure in `res/themes/default.yaml`): keep schema compatibility.

## PR Change Policy
- Keep pull request changes as limited and focused as possible; avoid broad refactors unless explicitly requested.
- This repository has many users, forks, and open PRs: prefer minimal diffs to reduce merge conflicts and downstream breakage.
- If changes touch different topics, split them into multiple PRs (one topic per PR).
- If a PR is large, split it into several smaller PRs that can be reviewed and merged independently.
- Assume every PR is reviewed by a human maintainer; write clear, reviewable commits and preserve existing behavior by default.
- Breaking changes are unlikely to be merged; maintain backward compatibility unless a maintainer explicitly approves a compatibility break.

## Important External Integrations
- `pyserial` for serial displays (A/B/C/D, WeAct), `pyusb` for Turing USB models.
- Advanced Windows sensors: `pythonnet` + DLLs in `external/LibreHardwareMonitor/`.
- System metrics: `psutil`, `GPUtil`, `pyamdgpuinfo`/`pyadl` depending on OS/GPU.
- UI stack: `pystray` (tray), `tkinter` + `sv-ttk` (config GUI), `Pillow`/`numpy` (images).

## Reference Files for Changes
- Runtime orchestration: `main.py`
- Config/theme loading: `library/config.py`
- Display selection and dimensions: `library/display.py`
- Scheduler/periodic jobs: `library/scheduler.py`
- Sensor collection/rendering: `library/stats.py`
- User config schema: `config.yaml`
- Low-level API example: `simple-program.py`
- Executable build spec: `turing-system-monitor.spec`

---

# Fork-specific context (Piero-Chianese fork)

This fork extends upstream with extra screens. Everything below is fork-only; the sections above still apply.
This file is the **single source of shared instructions**: Antigravity reads `AGENTS.md` natively and Claude Code reads it through `CLAUDE.md` (`@AGENTS.md`). Update it here, not in tool-specific files.

## Extra screens ("pages")
- `library/page_manager.py` is the hub: `PAGE_SYSTEM` (default monitor), `PAGE_MEDIA`, `PAGE_CLOCK`, `PAGE_AGENTS`, `PAGE_USAGE`. It exposes `toggle_*_page()`, `switch_to_page()` and `parse_hotkey_string()`.
- Each page renders with its own theme (`res/themes/Landscape*`) and is enabled through a `config.yaml` section: `media_screen`, `clock_screen`, `agent_screen`, `usage_screen`, `web_server` (each has `ENABLED`, `HOTKEY`, `INTERVAL`).
- Modules: `library/media/` (Spotify/media), `library/clock/` (Charizard clock, day-phase backgrounds + flame animation), `library/agents/` (Antigravity agent monitor + token/quota screens), `library/web/` (web mirror of the display for tablets, `VirtualLcd` + `WebServerManager`).
- Periodic refresh for each page is a job in `library/scheduler.py` (`MediaStats`, `ClockStats`, `AgentStats`, `UsageStats`) started from `main.py` only when the page is enabled. Keep following that pattern, no ad-hoc loops writing to the device.
- Global hotkeys and tray entries are wired in `main.py`. Hotkeys use `win32gui.RegisterHotKey`, so they are **Windows-only**; keep them guarded by `platform.system() == "Windows"` and never break other platforms.
- Adding a new page: new `PAGE_*` constant + `_activate_*_page` in `page_manager.py`, a scheduler job, a config section (read with `.get(..., default)` so older `config.yaml` files keep working), tray item and hotkey in `main.py`.

## Known quirks (do not "fix" unless asked)
- `library/agents/{agent_scanner,usage_scanner}.py` hardcode `C:\Users\Piero\.gemini\antigravity\...` and read Antigravity's SQLite DB (opened read-only) and `brain/` transcripts. This is user- and Windows-specific. Never write into that folder.
- `quota_scanner.py` talks to the local Antigravity language server via gRPC-Web. It fails gracefully when Antigravity is not running; keep it that way.
- `config.yaml` is tracked but holds the user's local setup (COM3, theme, etc.). CI (`do-not-commit-config-yaml.yml`) blocks PRs to upstream that modify it: keep config changes out of upstream PRs.
- `scratch/` contains throwaway scripts and preview PNGs (`temp_step*.py`, `render_*_preview.py`, ...). They are not part of the app; do not import from them. New experiments go there, never in `library/`.
- UI strings in the tray menu are in Italian; keep that language for tray/menu labels.

## Testing and verification
- Unit tests: `python -m unittest discover -s tests -t .` (pytest is not installed). Baseline: 37 tests, 10 pre-existing failures in LCD rev. A (golden-file off-by-one) and rev. C (`sub_revision` missing in the mock). They are unrelated to the extra screens; do not treat them as regressions, and do not mask them.
- CI lint: `flake8 . --count --select=E9,F63,F7,F82 --show-source --statistics` must pass.
- Visual checks without hardware: set `REVISION: SIMU` in `config.yaml` and inspect `screencap.png`, or use the `scratch/render_*_preview.py` scripts.

## Working with several AI agents on this repo (Antigravity + Claude Code)
- They share one working tree. Only one agent edits at a time: run `git status` first, and commit (or stash) before handing over to the other tool.
- Prefer small commits with a descriptive message so the other agent can read `git log` / `git diff` to catch up; this is the shared memory between tools.
- Do not commit generated or local files: `screencap.png`, `*.log`, `tmp/`, `build/`, `dist/`, `.claude/settings.local.json` (already ignored).
- Do not rename or move the extra-screen modules or config keys without updating `main.py`, `config.yaml`, `library/config.py` and the `.spec` file in the same change.
- Respect the PR Change Policy above: minimal, focused diffs, backward compatible.


