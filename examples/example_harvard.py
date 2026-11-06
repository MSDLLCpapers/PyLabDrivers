from pylabdrivers.harvard import HarvardSyringePump, HarvardError
from config.config import load_config
import time

if __name__ == "__main__":
    try:

        config = load_config()
        harvard_conf = config["devices"]["harvard"]
        
        # Initialize the pump
        pump = HarvardSyringePump(
            port=harvard_conf["port"],
            address=harvard_conf["address"],
        )  
        pump.connect()

        # Set syringe diameter
        pump.set_syringe_diameter(10.0)  # Example diameter in mm

        # Set infusion rate
        pump.set_infusion_rate(10, 'ml/min')

        # Run the pump
        pump.run_infuse()

        # Run for 20 seconds and get the flow rate every second
        start_time = time.time()
        while time.time() - start_time < 20:
            current_rate = pump.get_current_rate()
            print(f"Current rate: {current_rate} ml/min")
            time.sleep(1)

        # Stop the pump
        pump.stop_pump()

    except HarvardError as e:
        print(f"An error occurred: {e}")

    finally:
        pump.disconnect()