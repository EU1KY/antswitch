# EU1KY Antenna Switch

Vibe-coded it just for fun. I made this tool for myself, and could do it manually in a couple of hours - but tried AI to do the job. And it did it.

EU1KY Antenna Switch is MicroPython firmware for an ESP32-S3-based, eight-position antenna switch. It provides a browser interface for selecting an antenna, a guided first-time Wi-Fi setup, persistent antenna names, and FTP access to the device filesystem.

The web interface is dark-themed and works without a JavaScript framework or a frontend build step. The Python web server, WebSocket support, template engine, and FTP server are included in this repository.

![UI](https://github.com/user-attachments/assets/7256d177-edb5-4773-a7d6-21f7bb353529)

## Current status

The web interface and configuration workflow are implemented. Selecting a button updates the shared selection, activates its configured GPIO output, deactivates every other output, and logs the selection. The background worker is still to be implemented.

## Features

- Eight antenna buttons with a shared selection across browser connections.
- Right-click renaming, with names saved in `config.py` and synchronized to connected pages.
- First-time setup through the open `antswitch-setup` Wi-Fi access point and a captive portal.
- Wi-Fi credential testing before settings are saved.
- Configurable hostname, antenna names, and button GPIO outputs.
- HTTP and WebSocket browser interface during normal operation.
- Background FTP server during normal operation.
- Configuration reset through `GET /reset_config`.

## Hardware and configuration

The firmware targets an ESP32-S3 running MicroPython. Its default settings are in `config.py`:

| Setting | Default | Purpose |
| --- | --- | --- |
| `WIFI_SSID` | `Your_WiFi_SSID` | Station-mode Wi-Fi network name |
| `WIFI_PASSWD` | `Your_WiFi_password` | Wi-Fi password; blank is allowed for an open network |
| `HOSTNAME` | `antswitch` | DHCP hostname |
| `ANTENNA_NAMES` | `1` through `8` | Labels for the eight buttons |
| `BUTTON_PINS` | `(4, 5, 13, 14, 16, 17, 18, 21)` | Output GPIOs for buttons 1 through 8 |

The defaults target ESP32-WROOM and ESP32-S3 boards. On classic ESP32, attached circuitry must allow GPIO5 to remain high during boot. On classic ESP32-WROVER modules, replace GPIO16 and GPIO17 because they are reserved for PSRAM.

## First-time setup

1. Copy the firmware to the ESP32-S3 while preserving the repository layout: `boot.py`, `main.py`, `config.py`, and `uftpd.py` at the filesystem root, with `lib/`, `static/`, and `templates/` beside them.
2. Reset the board. With the placeholder Wi-Fi settings, it starts the open `antswitch-setup` access point.
3. Connect a phone or computer to that access point. The configuration page should open through captive-portal detection; otherwise browse to `http://10.10.10.1/`.
4. Enter the Wi-Fi settings, hostname, antenna names, and button GPIO pins. Submit the form to test the Wi-Fi connection.
5. After a successful test, the settings are saved and the board reboots into normal station mode.

The serial console prints the network address. Use that address to open the web interface after normal startup.

`deploy.bat` provides a Windows deployment example using `mpremote`. Review it before running; its `config.py` copy command is commented out to avoid replacing existing device settings.

## Using the web interface

- Left-click an antenna button to select it. The selected button is green.
- Right-click a button to rename it, then use **Save** or **Cancel**. Enter saves and Escape cancels.
- Names must be nonempty and no longer than 32 UTF-8 bytes after trimming.
- Open `http://<device-address>/reset_config` to restore the defaults and reboot into setup mode.

FTP listens on command port 21 and passive-data port 13333 after Wi-Fi connects in normal mode. Closing an FTP client connection resets the device.

If saved Wi-Fi credentials stop working, startup waits indefinitely for a connection. Restore the placeholder settings in `config.py` through filesystem access and reset the board to return to setup mode.

## Security

The setup access point is open, and setup, HTTP, and WebSocket traffic are unencrypted. The normal web interface has no authentication, including the configuration-reset endpoint.

FTP accepts any username and password, permits filesystem changes, and supports a `SITE` command that executes Python code. Use the device only on a trusted network and perform initial setup in a controlled location. Do not commit real Wi-Fi credentials saved in `config.py`.

## Project layout

- `boot.py` — selects setup or normal Wi-Fi mode.
- `main.py` — HTTP/WebSocket routes, validation, and background tasks.
- `config.py` — settings and persistent configuration updates.
- `templates/` — setup and antenna-control pages.
- `static/` — static web assets.
- `lib/` — vendored Microdot and template-engine modules.
- `uftpd.py` — vendored FTP server.

## License

The project is released under the [Unlicense](LICENSE). Vendored third-party modules retain their own license notices.
