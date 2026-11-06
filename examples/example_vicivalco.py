from pylabdrivers.vicivalco import VICI, ValcoValveError
from config.config import load_config
import time

if __name__ == "__main__":
    # Initialize the VICI valve controller with the correct COM port

    config = load_config()
    vicivalco_conf = config["devices"]["vicivalco"]

    valve = VICI(
        port=vicivalco_conf["port"],
    )

    try:
        # Connect to the valve
        print("Connecting to the valve...")
        valve.connect()
        print("Connected successfully.")

        # Switch to position 1
        print("Switching to position 1...")
        valve.switch(1)
        print("Position switched to 1.")

        # Wait for 2 seconds
        time.sleep(5)

        # Switch to position 2
        print("Switching to position 2...")
        valve.switch(2)
        print("Position switched to 2.")
    except ValcoValveError as e:
        print(f"An error occurred: {str(e)}")
    finally:
        # Disconnect from the valve
        print("Disconnecting from the valve...")
        valve.disconnect()
        print("Disconnected successfully.")