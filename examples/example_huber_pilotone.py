from pylabdrivers.huber_pilotone import HuberPilotOne, HuberPilotOneError
from config.config import load_config
import time

if __name__ == "__main__":

    config = load_config()
    huber_conf = config["devices"]["huber_pilotone"]

    chiller = HuberPilotOne(
        port=huber_conf["port"],
        baudrate=huber_conf.get("baudrate", 9600),
        address=huber_conf.get("address", 1),
    )

    try:
        chiller.connect()

        # Set temperature setpoint
        confirmed = chiller.set_temperature(25.0)
        print(f"Setpoint confirmed: {confirmed} C")

        # Monitor temperature
        for i in range(5):
            time.sleep(2)
            actual = chiller.get_temperature()
            setpoint = chiller.get_setpoint()
            print(f"  Setpoint: {setpoint} C | Actual: {actual} C")

    except HuberPilotOneError as e:
        print(f"Huber Pilot ONE error: {e}")
    finally:
        chiller.disconnect()
