import os


class Config:
    WIFI_SSID = 'Your_WiFi_SSID'
    WIFI_PASSWD = 'Your_WiFi_password'
    HOSTNAME = 'antswitch'
    I2C_SCL_PIN = 22
    I2C_SDA_PIN = 21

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
        config_file.writelines(lines)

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
