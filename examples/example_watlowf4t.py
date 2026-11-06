from pylabdrivers.watlowf4t import WatlowF4TController
from config.config import load_config
import time

if __name__ == "__main__":

    config = load_config()
    watlowf4t_conf = config["devices"]["watlowf4t"]

    controller = WatlowF4TController(
        host=watlowf4t_conf["host"],
        port=watlowf4t_conf["port"],
    )

    try:
        controller.connect()

        # Read the actual temperature for control loop 1
        temp = controller.read_actual_temperature(1)
        print(f"Temperature from control loop 1: {temp:.2f} °C")
        time.sleep(3)

        # Set a temperature setpoint for control loop 1 (in Celsius)
        controller.write_temperature_setpoint(1, 25.0)
        print("Setpoint updated for control loop 1")
        time.sleep(3)

        # Read the updated temperature setpoint for control loop 1
        setpoint = controller.read_temperature_setpoint(1)
        print(f"Temperature setpoint for control loop 1: {setpoint:.2f} °C")
        time.sleep(3)

    except Exception as e:
        print(f"An error occurred: {e}")
    
    finally:
        controller.disconnect()