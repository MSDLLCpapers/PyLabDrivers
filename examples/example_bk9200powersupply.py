from config.config import load_config
import time
from pylabdrivers.bk9200powersupply import BK9200PowerSupply

def main():
    # Load device configurations
    config = load_config()
    
    # Initialize the BK Precision Power Supply
    bk_power_supply_config = config['devices']['bk_precision_power_supply']
    bk_power_supply = BK9200PowerSupply(device_spec=bk_power_supply_config['device_spec'])
    
    # Connect to the power supply
    try:
        bk_power_supply.connect()
        
        # Set voltage and current
        bk_power_supply.set_voltage(5)  # Set to 5V
        bk_power_supply.set_current(2)   # Set to 2A
        bk_power_supply.output_on()       # Turn the output ON

        # Wait to allow the device to stabilize (optional)
        print("Waiting for the device to stabilize...")
        time.sleep(2)

        # Measure outputs
        voltage = bk_power_supply.measure_voltage()
        current = bk_power_supply.measure_current()
        power = bk_power_supply.measure_power()

        print(f"Measured Voltage: {voltage} V")
        print(f"Measured Current: {current} A")
        print(f"Measured Power: {power} W")

    except Exception as e:
        print(f"An error occurred: {e}")
    finally:
        # Always disconnect to ensure clean exit
        bk_power_supply.disconnect()

if __name__ == "__main__":
    main()
