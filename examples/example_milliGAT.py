from pylabdrivers.milliGAT import MilliGAT
from config.config import load_config
import time

config = load_config()
milliGAT_conf = config["devices"]["milliGAT"]

milli_gat = MilliGAT(
    port=milliGAT_conf["port"],
    device_name=milliGAT_conf["device_name"],
    EU=milliGAT_conf["EU"],
)

milli_gat.connect()
if milli_gat.ser and milli_gat.ser.is_open:
    print("Connected to the instrument.")
milli_gat.set_flowrate_continuous(5)  # 5 mL/min
time.sleep(60)  # Run for 1 minute
milli_gat.stop()
milli_gat.disconnect()
print("Disconnected from the instrument.")