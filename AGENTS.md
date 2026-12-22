# AGENTS.md

## Project overview

This repository contains antenna-switch firmware for an **ESP32-S3 running MicroPython**. It combines Wi-Fi startup, a background FTP server, an asynchronous HTTP/WebSocket server, and a browser-based web interface.

The application is currently at the scaffolding stage. The I²C bus is initialized, but no device transactions or antenna-switch control logic are implemented. The WebSocket handler echoes received data, `worker_task()` is a TODO, and the HTML page contains connection-management JavaScript but no switch controls or telemetry display.

The application code uses MicroPython Python, HTML, CSS, and inline browser JavaScript. The root project is released under the **Unlicense**; bundled third-party Python modules carry their own MIT license notices.

## Technology stack and configuration

- **Hardware/runtime:** ESP32-S3 and MicroPython, using `machine`, `network`, `esp`, `micropython`, and `uasyncio` APIs.
- **HTTP server:** the vendored Microdot asyncio implementation in `lib/microdot_asyncio.py` and `lib/microdot.py`.
- **WebSockets:** `lib/microdot_asyncio_websocket.py` with the shared implementation in `lib/microdot_websocket.py`.
- **Templates:** Microdot's `utemplate` integration and the vendored `lib/utemplate/` package.
- **Frontend:** `templates/index.html`, vanilla JavaScript, and `static/static.css`. There is no JavaScript framework or frontend build step.
- **File transfer:** the vendored `uftpd.py` FTP server.

`config.py` is the only application configuration module. Its `Config` class defines:

- `WIFI_SSID` and `WIFI_PASSWD`, currently placeholder values that must be set for the target Wi-Fi network.
- `HOSTNAME = 'antswitch'`, passed to the station interface as its **DHCP hostname**. The repository contains no separate mDNS responder setup.
- `I2C_SCL_PIN = 22` and `I2C_SDA_PIN = 21`.

The I²C frequency is set directly in `main.py` to 400000 Hz. The HTTP server listens on port 80. FTP uses command port 21 and passive-data port 13333 by default.

There is no `pyproject.toml`, `requirements.txt`, `package.json`, lockfile, or other dependency/build manifest. Dependencies are checked into `lib/`; their source files are the authoritative versions. `boot.py` reverses `sys.path` during startup, so preserve the expected MicroPython filesystem layout and startup order.

## Repository layout

- `boot.py` — MicroPython boot entry point. Configures station-mode Wi-Fi, waits for a connection, enables garbage collection, and imports `uftpd` to start FTP.
- `main.py` — application entry point. Initializes I²C, declares HTTP/WebSocket routes, and runs the web server and worker coroutine with `uasyncio`.
- `config.py` — Wi-Fi, hostname, and I²C pin configuration.
- `uftpd.py` — third-party FTP server with project-specific behavior. Importing it calls `start(splash=True)` automatically.
- `templates/index.html` — root web page and all current browser-side WebSocket logic.
- `static/static.css` — static stylesheet, currently empty.
- `lib/microdot.py` — core Microdot request, response, routing, and server functionality.
- `lib/microdot_asyncio.py` — asyncio Microdot implementation used by the application.
- `lib/microdot_websocket.py` and `lib/microdot_asyncio_websocket.py` — synchronous and asynchronous WebSocket support.
- `lib/microdot_utemplate.py` — template loader integration; defaults to the `templates/` directory.
- `lib/utemplate/` — template compiler and loaders used by Microdot.
- `LICENSE` — the root project's Unlicense text.

## Boot and runtime architecture

MicroPython executes `boot.py` and then `main.py` after a board reset.

1. `boot.py` disables ESP debug output, activates the station interface, sets the DHCP hostname, and starts the Wi-Fi connection.
2. It busy-waits until `station.isconnected()` becomes true. There is no connection timeout, retry delay, access-point fallback, or error path, so `main.py` is not reached while Wi-Fi remains disconnected.
3. It prints `station.ifconfig()`, which is where the assigned IP address can be found on the serial console, enables garbage collection, and imports `uftpd`.
4. The `uftpd` import immediately starts FTP listeners on active network interfaces.
5. `main.py` creates I²C bus 0 using the configured pins and creates the Microdot application. `Response.default_content_type` is `text/html`.
6. `asyncio.run(__main())` gathers `server_main()` and `worker_task()`. The server listens on port 80 with Microdot debugging disabled; the worker currently sleeps for 0.1 seconds in an endless loop.

The HTTP application and worker share the `uasyncio` event loop. Long hardware operations added to async handlers or tasks must therefore cooperate with that loop. FTP runs independently through socket callback handlers installed by `uftpd.py`.

### HTTP and WebSocket routes

- `GET /` renders `templates/index.html` through `render_template('index.html')` without template arguments.
- `GET /static/<path:path>` serves files beneath `static/`; paths containing `..` are rejected with a 404 response.
- `WebSocket /ws` receives messages and sends back `str(data)`. Message-based antenna control is marked TODO.

The template loader compiles templates on demand. For the current page it generates `templates/index_html.py`, and its recompiling loader replaces that generated module when the HTML source is newer. Edit `index.html`, not the generated module. The device filesystem must permit this generation unless an up-to-date compiled template is deployed.

The browser builds a plain `ws://` URL from the current hostname and optional port. After loading the page, it opens `/ws`, sends the text message `ping` every 500 ms, logs received events, and schedules reconnection two seconds after a disconnect. The page has no other user-interface behavior at present.

## Build, test, and deployment

There are no repository-defined build, test, lint, formatting, or CI commands, and no automated test files. The full application cannot be run as an ordinary CPython program because its entry points depend on MicroPython hardware and networking modules.

Deployment is manual to an ESP32-S3 board. No deployment tool, firmware version, or scripted procedure is specified in the repository. Preserve this runtime layout when copying files to the board:

- `boot.py`, `main.py`, `config.py`, and `uftpd.py` at the filesystem root.
- The vendored modules under `lib/`.
- Web assets under `templates/` and `static/`.

Set the Wi-Fi values before booting, then reset the board to exercise the real `boot.py` to `main.py` sequence. Use the IP address printed on the serial console to reach the HTTP and FTP services.

Verification currently requires the target board and network. At minimum, check Wi-Fi connection and FTP startup messages, load `http://<device-ip>/`, confirm static-file loading and WebSocket `ping` echoes in the browser console, and test reconnection. Exercise changes to I²C or future switch-control code with the actual attached hardware. A syntax-only host check does not validate MicroPython compatibility, pin availability, network behavior, concurrency, or hardware operation.

## Development conventions

- Follow the existing Python style: four-space indentation, `snake_case` functions, `CapWords` classes, and uppercase configuration constants. No automatic formatter or linter is configured.
- Keep board-specific values in `config.py`; the I²C bus frequency is currently an exception in `main.py`.
- Use the existing Microdot decorators for routes and `@with_websocket` for WebSocket handlers. Async application code uses MicroPython's `uasyncio` imported as `asyncio`.
- Preserve the `boot.py` startup sequence and the root/lib/templates/static directory names expected by imports and loaders.
- Treat `lib/` and `uftpd.py` as vendored third-party code. Keep application changes in the application files where practical, and retain upstream copyright and MIT license notices when modifying or copying those sources.
- Keep the generated `templates/index_html.py` out of source edits; change the HTML source and allow the loader to regenerate it.

## Security and operational considerations

- `config.py` is intended to hold real Wi-Fi credentials after configuration. Do not commit those credentials; the checked-in values are placeholders.
- HTTP and WebSocket traffic is unencrypted and has no authentication or authorization layer.
- FTP accepts any `USER` and `PASS` values. It supports uploads, deletion, renaming, and directory changes. Its `SITE` command executes the supplied payload with `exec`, so an FTP client can run arbitrary Python on the device.
- Keep the device on a trusted network and account for the FTP command port 21 and passive-data port 13333 when configuring client access or firewall rules.
- Closing an FTP client connection calls `stop()` and then `machine.reset()`. An FTP disconnect therefore restarts the entire device, including the web application and any future switch-control state.
- Wi-Fi connection failure currently leaves the board in the busy-wait in `boot.py`; recovery requires addressing the network/configuration or resetting the board.
