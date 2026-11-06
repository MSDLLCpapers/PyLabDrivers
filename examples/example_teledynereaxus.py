from config.config import load_config
from pylabdrivers.teledynereaxus import TeledyneM1Reaxus, TeledyneM1ReaxusError
import time

def main():
    try:
        config = load_config()
        teledyne_conf = config["devices"]["reaxus_teledyne"]
        pump = TeledyneM1Reaxus(port=teledyne_conf["port"])
        pump.connect()
        pump.set_flow_input(5)
        print("Running the pump.")
        pump.run()
        time.sleep(10)  
        
        pump.set_flow_input(10)
        time.sleep(10)
        
        pump.set_flow_input(105)
        time.sleep(10)
        
        print("Stopping the pump.")
        pump.stop()
        
    except TeledyneM1ReaxusError as e:
        print(f"An error occurred: {e}")
    finally:
        
        print("Disconnecting from the pump.")
        pump.disconnect()

if __name__ == "__main__":
    main()
