from pylabdrivers.flodx import FloDxPressureSensor, FloDxError
from config.config import load_config
import time

try:
    config = load_config()
    flodx_conf = config["devices"]["flodx"]

    sensor = FloDxPressureSensor(
        port=flodx_conf["port"],
    )
    sensor.connect()
    time.sleep(1)
    pressure = sensor.read_pressure()
    print(f"Pressure: {pressure}")
except FloDxError as e:
    print(f"An error occurred: {e}")
finally:
    sensor.disconnect()