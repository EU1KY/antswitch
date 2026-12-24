---
name: antswitch-firmware
description: Develop, debug, and review the ESP32-S3 MicroPython antenna-switch firmware and its Microdot web interface
type: prompt
whenToUse: When the user asks to modify, debug, or review application code, startup behavior, web assets, or hardware interactions in this repository
---

Follow the project guidance in `AGENTS.md` and inspect the relevant source before making changes.

- Write MicroPython-compatible Python for the ESP32-S3 and use the existing vendored dependencies.
- Keep new board-specific configuration in `config.py` and preserve the startup order and deployment layout.
- Use the existing Microdot route decorators, `@with_websocket`, and `uasyncio` imported as `asyncio`.
- Keep hardware operations cooperative with the shared asynchronous event loop.
- Edit `templates/index.html` and `static/static.css`; do not edit the generated `templates/index_html.py`.
- Treat `lib/` and `uftpd.py` as vendored third-party code and retain their license notices.
- Do not commit real Wi-Fi credentials.
- Run applicable host-side checks, but rely on the target board and attached hardware to verify MicroPython compatibility, networking, WebSockets, FTP, and hardware behavior. Clearly report any hardware verification that could not be performed.
