import os


_DEFAULT_SETTINGS = {
    'WIFI_SSID': 'Your_WiFi_SSID',
    'WIFI_PASSWD': 'Your_WiFi_password',
    'HOSTNAME': 'antswitch',
    'ANTENNA_NAMES': ('1', '2', '3', '4', '5', '6', '7', '8'),
    'BUTTON_PINS': (4, 5, 13, 14, 16, 17, 18, 21),
    'SOUND_ENABLED': True,
}


class Config:
    WIFI_SSID = _DEFAULT_SETTINGS['WIFI_SSID']
    WIFI_PASSWD = _DEFAULT_SETTINGS['WIFI_PASSWD']
    HOSTNAME = _DEFAULT_SETTINGS['HOSTNAME']
    ANTENNA_NAMES = _DEFAULT_SETTINGS['ANTENNA_NAMES']
    BUTTON_PINS = _DEFAULT_SETTINGS['BUTTON_PINS']
    SOUND_ENABLED = _DEFAULT_SETTINGS['SOUND_ENABLED']
    SETUP_AP_IP = '10.10.10.1'

    @classmethod
    def is_configured(cls):
        return cls.WIFI_SSID not in ('', 'Your_WiFi_SSID') and \
            cls.WIFI_PASSWD != 'Your_WiFi_password'


_CONFIG_FIELDS = (
    'WIFI_SSID',
    'WIFI_PASSWD',
    'HOSTNAME',
    'ANTENNA_NAMES',
    'BUTTON_PINS',
    'SOUND_ENABLED',
)


def _remove_file(filename):
    try:
        os.remove(filename)
    except OSError:
        pass


def save_settings(settings, filename='config.py'):
    with open(filename) as config_file:
        lines = config_file.readlines()

    remaining = set(_CONFIG_FIELDS)
    for index, line in enumerate(lines):
        for name in _CONFIG_FIELDS:
            if line.startswith('    ' + name + ' = '):
                lines[index] = '    {} = {}\n'.format(name, repr(settings[name]))
                remaining.discard(name)
                break

    if remaining:
        raise ValueError('Missing configuration fields: {}'.format(
            ', '.join(sorted(remaining))))

    temporary = filename + '.tmp'
    backup = filename + '.bak'
    with open(temporary, 'w') as config_file:
        for line in lines:
            config_file.write(line)

    try:
        os.rename(temporary, filename)
    except OSError:
        _remove_file(backup)
        os.rename(filename, backup)
        try:
            os.rename(temporary, filename)
        except Exception:
            os.rename(backup, filename)
            raise
        _remove_file(backup)


def reset_settings(filename='config.py'):
    save_settings(_DEFAULT_SETTINGS, filename)
