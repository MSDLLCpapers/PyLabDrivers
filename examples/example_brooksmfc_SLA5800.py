from config.config import load_config
from pylabdrivers.brooksmfc_SLA5800 import BrooksMFC, BrooksError
import time

def main():
    try:
        config = load_config()
        mfc_conf = config["devices"]["brooksmfc"]
        mfc = BrooksMFC(tag=mfc_conf["tag"], port=mfc_conf["port"], baudrate=mfc_conf["baudrate"])
        mfc.connect()
        print("Long Address:", mfc.long_address)
        flow = mfc.read_flow()
        print(f"Flow Rate: {flow} mL/min")
        setpoint, unit = mfc.set_flow(100)
        print(f"Set Flow: {setpoint} (Unit Code: {unit})")
    except BrooksError as e:
        print("Error:", e)
    finally:
        mfc.disconnect()

if __name__ == "__main__":
    main()
