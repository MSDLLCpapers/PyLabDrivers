from pylabdrivers.alicatmfc import AlicatMFC, AlicatError
from config.config import load_config
import time

if __name__ == "__main__":
    mfc = None  # Initialize mfc to None
    try:
        # Load the configuration from the YAML file
        config = load_config()
        alicat_conf = config["devices"]["alicatmfc"]

        # Use the configuration values to initialize the driver
        mfc = AlicatMFC(
            port=alicat_conf["port"],
            unit_id=alicat_conf["unit_id"],
            baudrate=alicat_conf["baudrate"],
        )

        mfc.connect()
        mfc.set_setpoint(0)
        time.sleep(5)
        data = mfc.get_status()
        print(f"Actual flowrate: {data} sccm")
        time.sleep(5)
    except FileNotFoundError as fnf_error:
        print(f"File not found: {fnf_error}")
    except AlicatError as alicat_error:
        print(f"An error occurred: {str(alicat_error)}")
    finally:
        if mfc:
            mfc.disconnect()
