import os


_DEFAULT_SETTINGS = {
    'WIFI_SSID': 'Your_WiFi_SSID',
    'WIFI_PASSWD': 'Your_WiFi_password',
    'HOSTNAME': 'antswitch',
    'I2C_SCL_PIN': 22,
    'I2C_SDA_PIN': 21,
    'ANTENNA_NAMES': ('1', '2', '3', '4', '5', '6', '7', '8'),
}


class Config:
    WIFI_SSID = _DEFAULT_SETTINGS['WIFI_SSID']
    WIFI_PASSWD = _DEFAULT_SETTINGS['WIFI_PASSWD']
    HOSTNAME = _DEFAULT_SETTINGS['HOSTNAME']
    I2C_SCL_PIN = _DEFAULT_SETTINGS['I2C_SCL_PIN']
    I2C_SDA_PIN = _DEFAULT_SETTINGS['I2C_SDA_PIN']
    ANTENNA_NAMES = _DEFAULT_SETTINGS['ANTENNA_NAMES']
    SETUP_AP_IP = '10.10.10.1'

    @classmethod
    def is_configured(cls):
        return cls.WIFI_SSID not in ('', 'Your_WiFi_SSID') and \
            cls.WIFI_PASSWD != 'Your_WiFi_password'


_CONFIG_FIELDS = (
    'WIFI_SSID',
    'WIFI_PASSWD',
    'HOSTNAME',
    'I2C_SCL_PIN',
    'I2C_SDA_PIN',
    'ANTENNA_NAMES',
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
