#!/bin/bash
mpremote rm :boot.py
mpremote fs cp -r lib :
mpremote fs cp -r static :
mpremote fs cp -r templates :
mpremote rm templates/index_html.py > nul 2>&1
mpremote rm templates/config_html.py > nul 2>&1
#mpremote fs cp config.py :
mpremote fs cp main.py :
mpremote fs cp uftpd.py :
mpremote fs cp boot.py :
mpremote reset
