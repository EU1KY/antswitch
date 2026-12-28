from machine import Pin
import machine
from microdot_asyncio import Microdot, Response, redirect, send_file
from microdot_utemplate import render_template
from microdot_asyncio_websocket import with_websocket
import network
import socket
import uasyncio as asyncio
import gc
from config import Config as CFG, reset_settings, save_settings

SETUP_MODE = not CFG.is_configured()
PORTAL_URL = 'http://{}/'.format(CFG.SETUP_AP_IP)

# Initialize MicroDot
app = Microdot()
Response.default_content_type = 'text/html'

selected_button = 1


def current_settings():
    ssid = CFG.WIFI_SSID
    password = CFG.WIFI_PASSWD
    if ssid == 'Your_WiFi_SSID':
        ssid = ''
    if password == 'Your_WiFi_password':
        password = ''
    return {
        'WIFI_SSID': ssid,
        'WIFI_PASSWD': password,
        'HOSTNAME': CFG.HOSTNAME,
        'ANTENNA_NAMES': tuple(CFG.ANTENNA_NAMES),
        'BUTTON_PINS': tuple(CFG.BUTTON_PINS),
        'SOUND_ENABLED': bool(CFG.SOUND_ENABLED),
    }


def html_escape(value):
    return str(value).replace('&', '&amp;').replace('<', '&lt;').replace(
        '>', '&gt;').replace('"', '&quot;').replace("'", '&#39;')


def render_configuration(values, errors=None, saved=False):
    escaped_values = {}
    for name, value in values.items():
        if isinstance(value, (tuple, list)):
            escaped_values[name] = [html_escape(item) for item in value]
        else:
            escaped_values[name] = html_escape(value)
        print(name, escaped_values[name])
    escaped_errors = [html_escape(error) for error in (errors or [])]
    return render_template('config.html', values=escaped_values,
                           errors=escaped_errors, saved=saved)


def validate_antenna_name(number, name):
    name = name.strip()
    if not name:
        return name, 'Enter a name for antenna {}.'.format(number)
    if len(name.encode('utf-8')) > 32:
        return name, ('The antenna {} name must be at most 32 UTF-8 '
                      'bytes.'.format(number))
    return name, None


def validate_settings(values):
    errors = []
    ssid = values['WIFI_SSID']
    password = values['WIFI_PASSWD']
    hostname = values['HOSTNAME'].strip()
    values['HOSTNAME'] = hostname

    if ssid in ('', 'Your_WiFi_SSID'):
        errors.append('Enter the WiFi network name.')
    elif len(ssid.encode('utf-8')) > 32:
        errors.append('The WiFi network name must be at most 32 UTF-8 bytes.')

    if password == 'Your_WiFi_password':
        errors.append('Enter the WiFi password, or leave it blank for an open network.')
    elif password:
        password_bytes = password.encode('utf-8')
        is_hex_key = len(password) == 64 and all(
            char in '0123456789abcdefABCDEF' for char in password)
        is_passphrase = 8 <= len(password_bytes) <= 63 and all(
            32 <= ord(char) <= 126 for char in password)
        if not is_hex_key and not is_passphrase:
            errors.append('The WiFi password must be blank, 8-63 ASCII '
                          'characters, or a 64-character hexadecimal key.')

    hostname_valid = 0 < len(hostname) <= 63 and \
        hostname[0] != '-' and hostname[-1] != '-' and all(
            'a' <= char.lower() <= 'z' or '0' <= char <= '9' or char == '-'
            for char in hostname)
    if not hostname_valid:
        errors.append('The hostname must be 1-63 letters, digits, or hyphens '
                      'and cannot start or end with a hyphen.')

    antenna_names = values['ANTENNA_NAMES']
    if len(antenna_names) != 8:
        errors.append('Exactly eight antenna names are required.')
    else:
        normalized_names = []
        for number, name in enumerate(antenna_names, 1):
            name, error = validate_antenna_name(number, name)
            normalized_names.append(name)
            if error:
                errors.append(error)
        values['ANTENNA_NAMES'] = tuple(normalized_names)

    button_pins = values['BUTTON_PINS']
    if len(button_pins) != 8:
        errors.append('Exactly eight button GPIO pins are required.')
    else:
        normalized_pins = []
        pins_are_integers = True
        for number, pin in enumerate(button_pins, 1):
            try:
                pin = int(pin)
                if pin < 0 or pin > 48:
                    errors.append('The GPIO pin for button {} must be between '
                                  '0 and 48.'.format(number))
            except (TypeError, ValueError):
                errors.append('The GPIO pin for button {} must be an '
                              'integer.'.format(number))
                normalized_pins.append(pin)
                pins_are_integers = False
                continue
            normalized_pins.append(pin)
        values['BUTTON_PINS'] = tuple(normalized_pins)
        if pins_are_integers and len(set(normalized_pins)) != 8:
            errors.append('Each button must use a different GPIO pin.')

    return errors


async def verify_wifi(values):
    station = network.WLAN(network.STA_IF)
    try:
        station.active(True)
        station.config(dhcp_hostname=values['HOSTNAME'])
        station.connect(values['WIFI_SSID'], values['WIFI_PASSWD'])
        for _ in range(40):
            if station.isconnected():
                return True
            await asyncio.sleep(0.5)
        return False
    finally:
        try:
            station.disconnect()
        except OSError:
            pass
        station.active(False)


async def reboot_device():
    await asyncio.sleep(3)
    machine.reset()


def make_dns_response(query, ip_address):
    if len(query) < 17 or query[2] & 0xfc or query[4:6] != b'\x00\x01':
        return None

    position = 12
    while True:
        if position >= len(query):
            return None
        label_length = query[position]
        position += 1
        if label_length == 0:
            break
        if label_length & 0xc0 or position + label_length > len(query) - 4:
            return None
        position += label_length

    question_end = position + 4
    if question_end > len(query):
        return None

    query_type = (query[position] << 8) | query[position + 1]
    query_class = (query[position + 2] << 8) | query[position + 3]
    has_answer = query_type == 1 and query_class == 1
    response = query[:2] + b'\x81\x80\x00\x01'
    response += b'\x00\x01' if has_answer else b'\x00\x00'
    response += b'\x00\x00\x00\x00' + query[12:question_end]
    if has_answer:
        response += b'\xc0\x0c\x00\x01\x00\x01\x00\x00\x00\x3c\x00\x04'
        response += bytes([int(part) for part in ip_address.split('.')])
    return response


async def dns_server_task():
    dns_socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    dns_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    dns_socket.bind(('0.0.0.0', 53))
    dns_socket.setblocking(False)
    try:
        while True:
            try:
                query, client_address = dns_socket.recvfrom(512)
            except OSError:
                await asyncio.sleep(0.01)
                continue

            response = make_dns_response(query, CFG.SETUP_AP_IP)
            if response is not None:
                try:
                    dns_socket.sendto(response, client_address)
                except OSError:
                    pass
            await asyncio.sleep(0)
    finally:
        dns_socket.close()


if SETUP_MODE:
    @app.route('/')
    async def index(request):
        print(request)
        return render_configuration(current_settings())

    @app.errorhandler(404)
    def captive_portal(request):
        return redirect(PORTAL_URL)

    @app.route('/configure', methods=['POST'])
    async def configure(request):
        form = request.form
        if form is None:
            return render_configuration(current_settings(),
                                        ['Invalid form submission.']), 400

        values = {
            'WIFI_SSID': form.get('wifi_ssid', ''),
            'WIFI_PASSWD': form.get('wifi_password', ''),
            'HOSTNAME': form.get('hostname', ''),
            'ANTENNA_NAMES': tuple(
                form.get('antenna_name_{}'.format(number), '')
                for number in range(1, 9)),
            'BUTTON_PINS': tuple(
                form.get('button_pin_{}'.format(number), '').strip()
                for number in range(1, 9)),
            'SOUND_ENABLED': bool(CFG.SOUND_ENABLED),
        }
        errors = validate_settings(values)
        if errors:
            return render_configuration(values, errors), 400

        try:
            connected = await verify_wifi(values)
        except Exception as exc:
            errors.append('WiFi verification failed: {}'.format(exc))
            connected = False
        if not connected:
            errors.append('Could not connect to the WiFi network. Check the '
                          'SSID, password, and signal, then try again.')
            return render_configuration(values, errors), 400

        try:
            save_settings(values)
        except (OSError, ValueError) as exc:
            return render_configuration(
                values, ['Could not save config.py: {}'.format(exc)]), 500

        asyncio.create_task(reboot_device())
        return render_configuration(values, saved=True)
else:
    button_pins = [Pin(pin, Pin.OUT, value=0) for pin in CFG.BUTTON_PINS]

    # root route
    @app.route('/')
    async def index(request):
        buttons = []
        for number, name in enumerate(CFG.ANTENNA_NAMES, 1):
            buttons.append({'number': number, 'name': html_escape(name),
                            'selected': number == selected_button})
        station = network.WLAN(network.STA_IF)
        return render_template(
            'index.html', buttons=buttons,
            hostname=html_escape(CFG.HOSTNAME),
            ip_address=html_escape(station.ifconfig()[0]),
            sound_enabled=bool(CFG.SOUND_ENABLED))

    @app.route('/reset_config')
    async def reset_config(request):
        try:
            reset_settings()
        except (OSError, ValueError) as exc:
            return 'Could not reset config.py: {}'.format(html_escape(exc)), 500

        asyncio.create_task(reboot_device())
        return ('<h1>Configuration reset</h1>'
                '<p>Default settings were saved. The device will reboot in '
                'setup mode in a few seconds.</p>'
                '<p>Connect to the <strong>antswitch-setup</strong> WiFi '
                'network and open <a href="{0}">{0}</a> to configure the '
                'device.</p>'.format(PORTAL_URL))

    def set_selected_button(number):
        global selected_button
        for pin in button_pins:
            pin.value(0)
        button_pins[number - 1].value(1)
        selected_button = number

    set_selected_button(selected_button)

    async def button_1_handler():
        set_selected_button(1)
        print('Button 1 pressed')

    async def button_2_handler():
        set_selected_button(2)
        print('Button 2 pressed')

    async def button_3_handler():
        set_selected_button(3)
        print('Button 3 pressed')

    async def button_4_handler():
        set_selected_button(4)
        print('Button 4 pressed')

    async def button_5_handler():
        set_selected_button(5)
        print('Button 5 pressed')

    async def button_6_handler():
        set_selected_button(6)
        print('Button 6 pressed')

    async def button_7_handler():
        set_selected_button(7)
        print('Button 7 pressed')

    async def button_8_handler():
        set_selected_button(8)
        print('Button 8 pressed')

    button_handlers = {
        '1': button_1_handler,
        '2': button_2_handler,
        '3': button_3_handler,
        '4': button_4_handler,
        '5': button_5_handler,
        '6': button_6_handler,
        '7': button_7_handler,
        '8': button_8_handler,
    }

    websocket_clients = set()

    def save_antenna_name(number, name):
        names = list(CFG.ANTENNA_NAMES)
        names[number - 1] = name
        values = current_settings()
        values['ANTENNA_NAMES'] = tuple(names)
        save_settings(values)
        CFG.ANTENNA_NAMES = tuple(names)

    async def rename_antenna(message, ws):
        parts = message.split(':', 2)
        number = 0
        try:
            number = int(parts[1])
            if number < 1 or number > 8 or len(parts) != 3:
                raise ValueError
        except (IndexError, ValueError):
            await ws.send('name-error:0:Invalid antenna rename request.')
            return

        name, error = validate_antenna_name(number, parts[2])
        if error is None:
            try:
                save_antenna_name(number, name)
            except (OSError, ValueError) as exc:
                error = 'Could not save config.py: {}'.format(exc)
        if error is not None:
            await ws.send('name-error:{}:{}'.format(number, error))
            return

        response = 'name:{}:{}'.format(number, name)
        for client in list(websocket_clients):
            try:
                await client.send(response)
            except OSError:
                websocket_clients.discard(client)

    async def change_sound(message, ws):
        if message not in ('sound:0', 'sound:1'):
            await ws.send('sound-error:Invalid sound setting request.')
            return
        enabled = message == 'sound:1'
        values = current_settings()
        values['SOUND_ENABLED'] = enabled
        try:
            save_settings(values)
        except (OSError, ValueError) as exc:
            await ws.send('sound-error:Could not save config.py: {}'.format(exc))
            return
        CFG.SOUND_ENABLED = enabled

        response = 'sound:1' if enabled else 'sound:0'
        for client in list(websocket_clients):
            try:
                await client.send(response)
            except OSError:
                websocket_clients.discard(client)

    # WebSocket request handler
    @app.route('/ws')
    @with_websocket
    async def ws_request_handler(request, ws):
        websocket_clients.add(ws)
        try:
            await ws.send(str(selected_button))
            await ws.send('sound:1' if CFG.SOUND_ENABLED else 'sound:0')
            while True:
                data = await ws.receive()
                message = str(data)
                if message.startswith('rename:'):
                    await rename_antenna(message, ws)
                    continue
                if message.startswith('sound:'):
                    await change_sound(message, ws)
                    continue
                handler = button_handlers.get(message)
                if handler is not None:
                    await handler()
                await ws.send(message)
        finally:
            websocket_clients.discard(ws)


@app.route('/favicon.ico')
def favicon(request):
    return send_file('static/favicon.ico')


# Static CSS/JS
@app.route("/static/<path:path>")
def static(request, path):
    if ".." in path:
        # directory traversal is not allowed
        return "Not found", 404
    if path.endswith(".mp3"):
        return send_file("static/" + path, content_type="audio/mpeg")
    return send_file("static/" + path)


async def server_main():
    await app.start_server(port=80, debug=False)


async def __main():
    tasks = [server_main()]
    if SETUP_MODE:
        tasks.append(dns_server_task())
    await asyncio.gather(*tasks)


if __name__ == "__main__":
    try:
        asyncio.run(__main())
    except KeyboardInterrupt:
        pass
    gc.collect()
    print("Exit main.py")
