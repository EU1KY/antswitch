from machine import reset, Pin
import sys
sys.path.reverse()
import esp
esp.osdebug(None)
import network
import gc
import time
from config import Config as CFG

if CFG.is_configured():
    station = network.WLAN(network.STA_IF)
    station.active(True)
    station.config(dhcp_hostname=CFG.HOSTNAME)
    station.connect(CFG.WIFI_SSID, CFG.WIFI_PASSWD)
    while not station.isconnected():
        pass
    print(station.ifconfig())
    gc.enable()
    # Enable background FTP server
    import uftpd
else:
    ap = network.WLAN(network.AP_IF)
    ap.active(False)
    time.sleep(0.2)
    ap.config(essid='antswitch-setup', password='', authmode=network.AUTH_OPEN)
    ap.ifconfig(('10.10.10.1', '255.255.255.0', '10.10.10.1', '8.8.8.8'))
    ap.active(True)
    while not ap.active():
        time.sleep(0.1)
    gc.enable()
    print('WiFi is not configured. Connect to "antswitch-setup" and open http://{}/'.format(ap.ifconfig()[0]))
    print(ap.ifconfig())
