from machine import I2C, Pin, PWM
from microdot_asyncio import Microdot, Response, send_file
from microdot_utemplate import render_template
from microdot_asyncio_websocket import with_websocket
import uasyncio as asyncio
from config import Config as CFG

# Initialize MicroDot
app = Microdot()
Response.default_content_type = 'text/html'

i2c = I2C(0, scl=Pin(CFG.I2C_SCL_PIN), sda=Pin(CFG.I2C_SDA_PIN), freq=400000)

# root route
@app.route('/')
async def index(request):
    return render_template('index.html')

# WebSocket request handler
@app.route('/ws')
@with_websocket
async def ws_request_handler(request, ws):
    #print("read /ws")
    global azimuth
    global target
    while True:
        data = await ws.receive()
        # TODO handle data here
        await ws.send(str(data))

# Static CSS/JS
@app.route("/static/<path:path>")
def static(request, path):
    if ".." in path:
        # directory traversal is not allowed
        return "Not found", 404
    return send_file("static/" + path)


async def worker_task():
    while True:
        # TODO: implement worker task
        await asyncio.sleep(0.1)


async def server_main():
    await app.start_server(port=80, debug=False)


async def __main():
    tasks = [server_main(), worker_task()]
    ret = await asyncio.gather(*tasks)


if __name__ == "__main__":
    try:
        asyncio.run(__main())
    except KeyboardInterrupt:
        pass
    gc.collect()
    print("Exit main.py")
