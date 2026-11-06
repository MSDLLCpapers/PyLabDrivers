from pylabdrivers.equilibarpc import Equilibar, EquilibarError
from config.config import load_config
import time

if __name__ == "__main__":
    try:
        config = load_config()
        equilibar_conf = config["devices"]["equilibarpc"]
        eq = Equilibar(
            port=equilibar_conf["port"],
            unit_id=equilibar_conf["unit_id"],
            baudrate=equilibar_conf["baudrate"],
        )
        eq.connect()
        time.sleep(2)
        print('It is connected')
        
        
        eq.set_setpoint(10)
        time.sleep(2)
        
        response = eq.get_response()
        print(f"Raw Pressure Response: {response}")
        
        pressure = eq.get_pressure(response)
        print(f"Current Pressure: {pressure} psi")
        
        time.sleep(2)
        
    except EquilibarError as e:
        print(f"An error occurred: {str(e)}")
        
    finally:
        # Ensure the Equilibar connection is closed
        eq.disconnect()
        print('It is disconnected')