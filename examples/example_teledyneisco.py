from pylabdrivers.teledyneisco import TeledyneISCO, TeledyneISCOError
from config.config import load_config
import time

if __name__ == "__main__":

    config = load_config()
    teledyne_conf = config["devices"]["isco_teledyne"]

    pump = TeledyneISCO(
        port=teledyne_conf["port"],
        unit_id=teledyne_conf["unit_id"],
    )
    try:
        pump.connect()
        pump.initialize()
        pump.set_units("ML/MIN", "PSI")

        # Set flow rate and pressure
        pump.set_flowrate(5.0)  # 5 ml/min

        # Start the pump
        pump.run()

        time.sleep(5)  # Run for 5 seconds

        # Print current flow rate and pressure
        print("Current flow rate:", pump.get_flowrate())
        print("Current pressure:", pump.get_pressure())

        # Stop the pump
        pump.stop()
    except TeledyneISCOError as e:
        print(f"Teledyne ISCO error: {str(e)}")
    finally:
        pump.disconnect()