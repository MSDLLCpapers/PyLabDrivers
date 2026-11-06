from pylabdrivers.azuraknauer_analog import KnauerAzuraPump
from config.config import load_config
import time

if __name__ == "__main__":
    try:
        # Load the configuration from the YAML file
        config = load_config()
        azura_conf = config["devices"]["azuraknauer_analog"]

        # Initialize the pump with values from the configuration
        pump = KnauerAzuraPump(
            device_name=azura_conf["device_name"],
            ttl_port=azura_conf["ttl_port"],
            ttl_line=azura_conf["ttl_line"],
            analog_out_channel=azura_conf["analog_out_channel"],
            pump_head_type=azura_conf["pump_head_type"]
        )

        # Set the flow rate to 3 ml/min
        time.sleep(1)

        # Start the pump by setting the direction to output (direction = 1)
        pump.start_pump()
        time.sleep(10)

        # Stop the pump by setting the direction to input (direction = 0)
        pump.stop_pump()
        time.sleep(1)

        # Close the tasks when done
        pump.close()

    except KeyError as e:
        print(f"Missing configuration for: {str(e)}")
    except Exception as e:
        print(f"An error occurred: {str(e)}")
