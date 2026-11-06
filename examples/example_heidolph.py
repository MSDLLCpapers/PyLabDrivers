from pylabdrivers.heidolph import HeidolphStirrer, HeidolphError
from config.config import load_config
import time

if __name__ == "__main__":

    config = load_config()
    heidolph_conf = config["devices"]["heidolph"]

    stirrer = HeidolphStirrer(
        port=heidolph_conf["port"],
    )
    try:
        stirrer.connect()
        time.sleep(1)  

        print(stirrer.get_device_info())
        time.sleep(1)

        stirrer.set_speed(50)
        time.sleep(10)
        
        print(stirrer.get_actual_speed())
        time.sleep(1)

        stirrer.stop_stirrer()
        time.sleep(1)

        stirrer.disable_remote()
        time.sleep(1)
        
        
    finally:
        stirrer.disconnect()