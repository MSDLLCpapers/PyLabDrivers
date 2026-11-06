from pylabdrivers.masterflex import Masterflex, MasterflexConnectionError
from config.config import load_config
import time

if __name__ == "__main__":


    config = load_config()
    masterflex_conf = config["devices"]["masterflex"]

    pump = Masterflex(
        ao_channel=masterflex_conf["ao_channel"],
        dio_channel=masterflex_conf["dio_channel"],
        max_flowrate=masterflex_conf["max_flowrate"],
    )

    try:
        # Connect to the NI DAQ device
        pump.connect()

        # Set a flowrate and run the pump
        pump.set_flowrate(500.0)
        pump.run_pump()
        time.sleep(10)  # Run the pump for 10 seconds

        # Stop the pump
        pump.stop_pump()

    except MasterflexConnectionError as e:
        print(f'Error: {e}')
    except ValueError as e:
        print(f'Error: {e}')
    finally:
        # Ensure the pump is stopped and disconnected
        try:
            pump.stop_pump()
        except MasterflexConnectionError as e:
            print(f'Error stopping pump: {e}')

        pump.disconnect()
