from config.config import load_config
from pylabdrivers.azuraknauer_serial import AzuraKnauerPump, AzuraKnauerPumpError
import time

def main():
    try:
        config = load_config()
        pump_conf = config["devices"]["azuraknauer_serial"]
        pump = AzuraKnauerPump(
            port=pump_conf["port"],
            baudrate=pump_conf["baudrate"],
            timeout=pump_conf["timeout"],
            rtscts=pump_conf["rtscts"],
            xonxoff=pump_conf["xonxoff"]
        )
        pump.connect()
        pump.set_remote()
        pump.set_head_type(50)
        pump.set_flow(25000)  # Set flow rate to 25000 μl/min (i.e. 25 mL/min)
        pump.start()
        time.sleep(5)
        current_flow = pump.get_flow()
        print(f"Current Flow: {current_flow} μl/min")
        pump.stop()
        pump.set_local()
    except AzuraKnauerPumpError as e:
        print("Pump error:", e)
    finally:
        pump.disconnect()

if __name__ == "__main__":
    main()
