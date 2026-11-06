from pylabdrivers.omega_dp9800 import DP9800
from config.config import load_config
import time

if __name__ == "__main__":
    # Load the configuration
    config = load_config()
    omega_conf = config["devices"]["omega_dp9800"]

    # Create an instance of the DP9800 device
    dp9800 = DP9800(
        port=omega_conf["port"],
        baudrate=omega_conf.get("baudrate", 38400), 
        timeout=omega_conf.get("timeout", 2.0),      
    )

    try:
        # Connect to the Omega DP9800 device
        dp9800.connect()

        # Read and print temperatures for channels 1 to 8
        for ch in range(1, 9):
            temp = dp9800.read_temperature(ch)
            print(f"Channel {ch}: {temp:.2f} °C")

        # Optionally, read all temperatures at once
        all_temperatures = dp9800.read_all_temperatures()
        print(f"All Channels Temperature Readings: {all_temperatures}")

    except ConnectionError as e:
        print(f'Error while connecting to DP9800: {e}')
    except ValueError as e:
        print(f'Error reading temperature: {e}')
    finally:
        # Ensure the connection is closed
        try:
            dp9800.disconnect()
        except ConnectionError as e:
            print(f'Error disconnecting from DP9800: {e}')
