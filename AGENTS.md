# AGENTS.md

## Project overview

This is the antenna switch software for the **ESP32S3** board running micropython.

Language: **Python** (micropython), **HTML**. License: Unlicense.

## Repository layout

- `boot.py` — the initial script executed by the micropython when the board boots.
- `main.py` — main script file, executed right after boot.py.
- `uftpd.py` — third-party FTP server implementation. Instantiated in the boot.py and runs in the background.
- `static/` - directory for static stuff used by the web interface (images, css).
- `templates` - root directory of the web server.
- `lib` - third-party python libraries used by the code.

## Build and test commands

No build and test files. The files will be deployed to a ESP32S3 board manually.
