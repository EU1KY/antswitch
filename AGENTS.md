# AGENTS.md

## Project overview

This repository contains antenna-switch firmware for an **ESP32-S3 running MicroPython**. It combines Wi-Fi startup, an open access-point setup mode for initially unconfigured devices, a background FTP server during normal operation, an asynchronous HTTP/WebSocket server, and browser-based web interfaces.

The antenna-switch application has eight configurable antenna buttons whose WebSocket handlers select one GPIO output, turn off every other output, and record and log the selected button.

The application code uses MicroPython Python, HTML, CSS, and inline browser JavaScript. The root project is released under the **Unlicense**; bundled third-party Python modules carry their own MIT license notices.

## Technology stack and configuration

- **Hardware/runtime:** ESP32-S3 and MicroPython, using `machine`, `network`, `esp`, `micropython`, and `uasyncio` APIs.
- **HTTP server:** the vendored Microdot asyncio implementation in `lib/microdot_asyncio.py` and `lib/microdot.py`.
- **WebSockets:** `lib/microdot_asyncio_websocket.py` with the shared implementation in `lib/microdot_websocket.py`.
- **Templates:** Microdot's `utemplate` integration and the vendored `lib/utemplate/` package.
- **Frontend:** `templates/index.html`, `templates/config.html`, vanilla JavaScript, and `static/static.css`. There is no JavaScript framework or frontend build step.
- **File transfer:** the vendored `uftpd.py` FTP server, started only during normal station-mode operation.

`config.py` is the only application configuration module. Its `Config` class defines:

- `WIFI_SSID` and `WIFI_PASSWD`, currently placeholder values. `Config.is_configured()` returns false for an empty or placeholder SSID and for the placeholder password; an empty password is accepted for an open station network.
- `HOSTNAME = 'antswitch'`, passed to the station interface as its **DHCP hostname**. The repository contains no separate mDNS responder setup.
- `ANTENNA_NAMES`, an eight-item tuple of button labels defaulting to `'1'` through `'8'`. Each name must be nonempty and at most 32 UTF-8 bytes after trimming.
- `BUTTON_PINS`, an eight-item tuple of output GPIO numbers for buttons 1 through 8, defaulting to `(4, 5, 13, 14, 16, 17, 18, 21)`. The defaults target ESP32-WROOM and ESP32-S3 boards and avoid input-only, console UART, S3 flash, and S3 native USB pins. GPIO5 is a classic ESP32 strapping pin and must remain high during boot. On classic ESP32-WROVER boards, GPIO16 and GPIO17 are reserved for PSRAM and must be replaced. Web setup validates that all eight pins are integers from 0 through 48 and are distinct; the user must choose output-capable pins supported by the board. `save_settings()` persists the tuple, and `reset_settings()` restores the defaults.
- `SOUND_ENABLED = True`, controls whether the normal-mode page plays its click sound. It is persisted by `save_settings()` and changed from the checkbox above the footer on `index.html` (or over WebSocket), not from `config.html`.
- `SETUP_AP_IP = '10.10.10.1'`, used as the setup AP address, gateway, and DHCP-advertised DNS server. The captive portal and reset confirmation use the same address.

`save_settings()` in `config.py` updates the six `Config` assignments in place in the Python source, using `repr()` to produce valid Python literals. It writes a temporary file and renames it into place, with a backup-based rename fallback for filesystems that cannot replace an existing file directly. `reset_settings()` saves the built-in placeholder Wi-Fi credentials, default hostname, numeric antenna names, default button GPIO pins, and `SOUND_ENABLED = True`.

The HTTP server listens on port 80 in both modes. Setup mode also runs a UDP DNS server on port 53 for the captive portal. FTP uses command port 21 and passive-data port 13333 by default and is not started in setup mode.

There is no `pyproject.toml`, `requirements.txt`, `package.json`, lockfile, or other dependency/build manifest. Dependencies are checked into `lib/`; their source files are the authoritative versions. `boot.py` reverses `sys.path` during startup, so preserve the expected MicroPython filesystem layout and startup order.

## Repository layout

- `boot.py` — MicroPython boot entry point. Selects station mode or the initial open-AP setup mode based on `Config.is_configured()`.
- `main.py` — application entry point. Declares mode-specific HTTP/WebSocket routes, validates and tests setup submissions, and runs the web server plus the setup-mode captive DNS server with `uasyncio`.
- `config.py` — Wi-Fi, hostname, antenna-name, and button-GPIO configuration, plus configuration-state detection and persistent source-file updates.
- `uftpd.py` — third-party FTP server with project-specific behavior. Importing it calls `start(splash=True)` automatically.
- `templates/index.html` — normal-mode root web page and all current browser-side WebSocket logic.
- `templates/config.html` — setup-mode form, validation errors, and save/reboot confirmation.
- `static/static.css` — static stylesheet, currently empty; page-specific styles are inline in the templates.
- `static/favicon.svg` — antenna-switch favicon linked from both HTML pages.
- `static/favicon.ico` — 32×32 ICO favicon served at `/favicon.ico` and linked from both HTML pages.
- `static/apple-touch-icon.png` — 180×180 PNG Apple touch icon linked from both HTML pages.
- `static/sound.mp3` — click sound played once per antenna button press.
- `.kimi-code/skills/antswitch-firmware/SKILL.md` — project-specific development and verification guidance for Kimi Code.
- `lib/microdot.py` — core Microdot request, response, routing, and server functionality.
- `lib/microdot_asyncio.py` — asyncio Microdot implementation used by the application.
- `lib/microdot_websocket.py` and `lib/microdot_asyncio_websocket.py` — synchronous and asynchronous WebSocket support.
- `lib/microdot_utemplate.py` — template loader integration; defaults to the `templates/` directory.
- `lib/utemplate/` — template compiler and loaders used by Microdot.
- `LICENSE` — the root project's Unlicense text.

## Boot and runtime architecture

MicroPython executes `boot.py` and then `main.py` after a board reset.

### Initial setup mode

1. When `Config.is_configured()` is false, `boot.py` activates `network.WLAN(network.AP_IF)` as the open AP `antswitch-setup` using `network.AUTH_OPEN`.
2. It configures `CFG.SETUP_AP_IP` as the AP address, gateway, and DHCP-advertised DNS server, enables garbage collection, and prints the AP network details.
3. `main.py` sets `SETUP_MODE` and registers the setup and static-file routes plus a 404 handler that redirects to `PORTAL_URL`. FTP and the WebSocket route are not started.
4. `GET /` renders `templates/config.html`. `POST /configure` validates the SSID, password, DHCP hostname, all eight antenna names, and eight distinct integer button GPIO pins in the range 0 through 48. Each GPIO number field is displayed beside its antenna-name field.
5. A nonblocking UDP DNS task answers A queries with the setup AP address so client connectivity checks resolve to the device. Their unmatched HTTP probe paths receive a 302 redirect to the configuration page. The DNS task shares the event loop with the HTTP server.
6. After field validation, the configure handler activates the station interface alongside the AP and tries the submitted hostname, SSID, and password for up to 20 seconds, yielding to the event loop while waiting. It disconnects and deactivates the station interface afterward. Invalid fields or a failed connection redisplay the form without saving.
7. After a successful test, `save_settings()` updates `config.py`. A coroutine waits three seconds so the confirmation response can be sent and then calls `machine.reset()`. The next boot uses normal station mode.

### Normal station mode

1. When `Config.is_configured()` is true, `boot.py` activates the station interface, sets the DHCP hostname, and starts the Wi-Fi connection.
2. It busy-waits until `station.isconnected()` becomes true. There is no connection timeout, retry delay, access-point fallback, or error path for configured credentials that can no longer connect, so `main.py` is not reached while Wi-Fi remains disconnected.
3. It prints `station.ifconfig()`, enables garbage collection, and imports `uftpd`, which immediately starts FTP listeners on active network interfaces.
4. `main.py` initializes the eight `CFG.BUTTON_PINS` GPIOs as outputs with button 1 active and every other output off, then registers the normal HTTP and WebSocket routes. `Response.default_content_type` is `text/html`.
5. `asyncio.run(__main())` runs `server_main()`. The server listens on port 80 with Microdot debugging disabled.

The HTTP application and setup-mode DNS task share the `uasyncio` event loop. Long hardware operations added to async handlers or tasks must therefore cooperate with that loop. FTP runs independently through socket callback handlers installed by `uftpd.py`.

### HTTP and WebSocket routes

- `GET /` renders `templates/config.html` in setup mode and `templates/index.html` in normal mode. The normal route supplies eight button records containing numeric identifiers, HTML-escaped names from `CFG.ANTENNA_NAMES`, and selected-state flags from the shared `selected_button` variable, plus the HTML-escaped `CFG.HOSTNAME` and current station IP address for the page footer and `CFG.SOUND_ENABLED` for the sound checkbox.
- `POST /configure` exists only in setup mode. It validates and tests the submitted settings, writes `config.py` only after a successful Wi-Fi connection (preserving the current `CFG.SOUND_ENABLED`), and schedules a reset after saving.
- `GET /favicon.ico` serves `static/favicon.ico` in both modes.
- `GET /static/<path:path>` serves files beneath `static/` in both modes; paths containing `..` are rejected with a 404 response.
- Unmatched setup-mode HTTP paths receive a 302 redirect to `PORTAL_URL`. This handles common operating-system captive-portal probes without maintaining a list of vendor-specific paths.
- `WebSocket /ws` exists only in normal mode. The shared `selected_button` variable starts at `1`, retains the selection across connections, and is sent to each WebSocket client when it connects along with `sound:0` or `sound:1` for the current `CFG.SOUND_ENABLED`. Text messages `1` through `8` invoke their corresponding button handlers, which turn all button GPIOs off, turn on the GPIO assigned to the selected button, update `selected_button`, and log the selection. Other ordinary messages are converted with `str(data)` and sent back as acknowledgments. Rename requests use `rename:<number>:<name>`, reuse the setup name validation, save all current settings to `config.py`, update `CFG.ANTENNA_NAMES`, and broadcast `name:<number>:<name>` to connected clients after a successful save. Validation and save failures return `name-error:<number>:<message>` to the requesting client without changing the name. Sound requests use `sound:0` or `sound:1`, save all current settings with `SOUND_ENABLED` to `config.py`, update `CFG.SOUND_ENABLED`, and broadcast `sound:0` or `sound:1` to connected clients after a successful save; invalid or failed saves return `sound-error:<message>` to the requesting client without changing the setting.
- `GET /reset_config` exists only in normal mode. It restores the default Wi-Fi, hostname, numeric antenna names, button GPIO pins, and enabled sound in `config.py`, returns a confirmation page, and schedules a reboot into setup mode. A save failure returns an error without scheduling a reboot.

The template loader compiles templates on demand. It generates `templates/index_html.py` and `templates/config_html.py`, and its recompiling loader replaces generated modules when their HTML sources are newer. Edit the HTML files, not the generated modules. The device filesystem must permit this generation unless up-to-date compiled templates are deployed.

The normal-mode browser builds a plain `ws://` URL from the current hostname and optional port. After loading the page, it opens `/ws`, applies the server-provided selection, sends the text message `ping` every 500 ms, logs received events, and schedules reconnection two seconds after a disconnect. The eight antenna buttons display their configured names but send their numeric identifiers as text messages. Pressing a connected button gives it a green `selected` background and restores the default color on every other button. Numeric WebSocket replies also update the selected button. The buttons are disabled while disconnected and enabled when the WebSocket opens. Clicking an antenna button plays `static/sound.mp3` once (served with `audio/mpeg`) when sound is enabled, independently of WebSocket selection echoes. The Sound checkbox in the row above the footer toggles sound playback and sends `sound:0` or `sound:1` over WebSocket; the checkbox state is applied on confirmation broadcasts from the device (and reverted with a status error on `sound-error:` or while disconnected). Right-clicking a button opens its in-place Rename editor with Save and Cancel controls; Enter saves and Escape cancels. The browser checks the nonempty and 32-UTF-8-byte rules, sends the rename over WebSocket, and applies the trimmed name only after the device confirms that `config.py` was saved. Confirmed renames also update other connected pages, while errors leave the editor open for correction.

## Build, test, and deployment

There are no repository-defined build, test, lint, formatting, or CI commands, and no automated test files. The full application cannot be run as an ordinary CPython program because its entry points depend on MicroPython hardware and networking modules.

Deployment is manual to an ESP32-S3 board using `deploy.sh`. Run `bash deploy.sh` to copy the application with `mpremote`, remove generated template modules, and reset the board. No firmware version is specified in the repository. Preserve this runtime layout when copying files to the board:

- `boot.py`, `main.py`, `config.py`, and `uftpd.py` at the filesystem root.
- The vendored modules under `lib/`.
- Both HTML sources under `templates/` and assets under `static/`.

With the placeholder credentials, connect a client to the open `antswitch-setup` AP. Its captive-portal detection should open the configuration page automatically; otherwise open the printed HTTP address. Submit valid settings to test them, save them, and reboot. Alternatively, set the Wi-Fi values directly in `config.py` before booting. During normal operation, use the station IP address printed on the serial console to reach the HTTP and FTP services.

Full verification requires the target board, network, and attached hardware. Exercise both boot paths: confirm the open AP, DNS responses, automatic captive-portal opening on the intended client operating systems, and setup page with placeholder credentials; verify malformed fields and incorrect Wi-Fi credentials do not modify `config.py`; confirm valid credentials save and cause a reboot; then check normal Wi-Fi and FTP startup, static-file loading, all eight antenna button messages, GPIO states, and acknowledgments, WebSocket `ping` echoes, and reconnection. For in-place renaming, verify trimming, empty and oversized UTF-8 name rejection, persistence after reset, save-failure handling, Enter/Escape and Save/Cancel behavior, and updates on a second connected page. A syntax-only host check does not validate MicroPython compatibility, network behavior, DNS and HTTP concurrency, automatic portal detection, file replacement on the device filesystem, or hardware operation.

## Development conventions

- Follow the existing Python style: four-space indentation, `snake_case` functions, `CapWords` classes, and uppercase configuration constants. No automatic formatter or linter is configured.
- Keep board-specific values in `config.py`.
- Use the existing Microdot decorators for routes and `@with_websocket` for WebSocket handlers. Async application code uses MicroPython's `uasyncio` imported as `asyncio`.
- Preserve the setup and normal startup paths and the root/lib/templates/static directory names expected by imports and loaders.
- Treat `lib/` and `uftpd.py` as vendored third-party code. Keep application changes in the application files where practical, and retain upstream copyright and MIT license notices when modifying or copying those sources.
- Keep generated `templates/*_html.py` modules out of source edits; change the HTML sources and allow the loader to regenerate them.

## Security and operational considerations

- `config.py` is intended to hold real Wi-Fi credentials after manual or web-based configuration. Do not commit those credentials; the checked-in values are placeholders.
- The initial setup AP is open, and its configuration form submits the station credentials over unencrypted HTTP. Perform initial setup in a controlled location.
- Normal HTTP and WebSocket traffic is also unencrypted and has no authentication or authorization layer. Any client that can reach the normal-mode HTTP server can request `GET /reset_config` to erase the configured settings and reboot the device into setup mode.
- FTP is started only after normal station-mode Wi-Fi connects. It accepts any `USER` and `PASS` values and supports uploads, deletion, renaming, and directory changes. Its `SITE` command executes the supplied payload with `exec`, so an FTP client can run arbitrary Python on the device.
- Keep the device on a trusted network and account for the FTP command port 21 and passive-data port 13333 when configuring client access or firewall rules.
- Closing an FTP client connection calls `stop()` and then `machine.reset()`. An FTP disconnect therefore restarts the entire device, including the web application and any future switch-control state.
- If configured credentials later stop working, the board remains in the station-mode busy-wait in `boot.py`; recovery requires correcting `config.py` or restoring the placeholder values through filesystem access and resetting the board.
