import pyvisa as visa
import time

class BK9200PowerSupply:
    """A Python driver class for remote control of the BK Precision 9200 Series Power Supply."""

    def __init__(self, device_spec=None):
        """Initialize the power supply driver with an optional device specification."""
        self.resource_manager = visa.ResourceManager()
        self.device = None
        self.device_spec = device_spec # e.g., 'ASRL6::INSTR'
        self.timeout = 2000 # Default timeout in milliseconds

    def connect(self):
        """Establish a serial connection to the power supply using the specified device."""
        try:
            if not self.device_spec:
                resources = self.resource_manager.list_resources()
                if not resources:
                    raise ValueError("No devices found.")
                print("Available devices:")
                for i, res in enumerate(resources):
                    print(f"{i} - {res}")
                self.device_spec = resources[int(input("Select device index: "))]

            self.device = self.resource_manager.open_resource(self.device_spec)
            self.device.timeout = self.timeout
            self.device.write_termination = '\r\n' # Carriage return and linefeed
            self.device.read_termination = '\n'
            print(f"Connected to {self.device_spec}")

            # Verify device identity
            idn = self.read_response("*IDN?")
            print(f"Device ID: {idn}")
        except Exception as e:
            print(f"Connection error: {e}")
            self.device = None

    def disconnect(self):
        """Disconnect from the power supply."""
        if self.device:
            self.device.close()
            print("Disconnected from the power supply.")
            self.device = None
        else:
            print("No active connection to disconnect.")

    def send_command(self, command):
        """Send a serial command to the power supply."""
        if not self.device:
            raise ConnectionError("Not connected to the power supply.")
        try:
            self.device.write(command)
            time.sleep(0.1) # Small delay to ensure command is processed
        except Exception as e:
            print(f"Error sending command '{command}': {e}")

    def read_response(self, command=None):
        """Read the response from the power supply after sending a command."""
        if not self.device:
            raise ConnectionError("Not connected to the power supply.")
        try:
            if command:
                self.send_command(command)
            response = self.device.read()
            return response.strip()
        except Exception as e:
            print(f"Error reading response: {e}")
            return None

    def set_local_mode(self):
        """Set the power supply to local mode (front panel control)."""
        self.send_command("SYST:LOC")
        print("Power supply set to local mode.")

    def set_remote_mode(self):
        """Set the power supply to remote mode (PC control)."""
        self.send_command("SYST:REM")
        print("Remote mode enabled.")

    def output_on(self):
        """Turn the output on and start the device."""
        self.send_command("OUTP:STATE ON")
        print("Output turned ON.")

    def output_off(self):
        """Turn the output off and stop the device."""
        self.send_command("OUTP:STATE OFF")
        print("Output turned OFF.")

    def set_current_protection_value(self, current):
        """Set the software-current protection value."""
        if 0 <= current <= 16.1: # 9202B max current is 15A, allowing slight buffer
            self.send_command(f"CURRent:PROTection:LEVel {current}")
            print(f"Current protection value set to {current} A.")
        else:
            raise ValueError("Current protection value must be between 0 and 16.1 A for 9202B.")

    def enable_current_protection(self):
        """Turn on the current protection."""
        self.send_command("CURRent:PROTection:STATe ON")
        print("Current protection enabled.")

    def disable_current_protection(self):
        """Turn off the current protection."""
        self.send_command("CURRent:PROTection:STATe OFF")
        print("Current protection disabled.")

    def set_voltage_protection_value(self, voltage):
        """Set the software-voltage protection value."""
        if 0 <= voltage <= 61: # 9202B max voltage is 60V, allowing slight buffer
            self.send_command(f"VOLTage:PROTection:LEVel {voltage}")
            print(f"Voltage protection value set to {voltage} V.")
        else:
            raise ValueError("Voltage protection value must be between 0 and 61 V for 9202B.")

    def enable_voltage_protection(self):
        """Turn on the voltage protection."""
        self.send_command("VOLTage:PROTection:STATe ON")
        print("Voltage protection enabled.")

    def disable_voltage_protection(self):
        """Turn off the voltage protection."""
        self.send_command("VOLTage:PROTection:STATe OFF")
        print("Voltage protection disabled.")

    def measure_voltage(self):
        """Measure the actual output voltage."""
        response = self.read_response("MEAS:VOLT?")
        return float(response) if response else None

    def measure_current(self):
        """Measure the actual output current."""
        response = self.read_response("MEAS:CURR?")
        return float(response) if response else None

    def measure_power(self):
        """Measure the actual output power."""
        response = self.read_response("MEAS:POWer?")
        return float(response) if response else None

    # Retained methods for completeness
    def measure_output(self):
        """Measure the current voltage, current, and power at the output."""
        voltage = self.measure_voltage()
        current = self.measure_current()
        power = self.measure_power()
        return {"voltage": voltage, "current": current, "power": power}

    def set_voltage(self, voltage):
        """Set the output voltage."""
        if 0 <= voltage <= 60: # 9202B max voltage is 60V
            self.send_command(f"VOLTage:LEVel {voltage}")
            print(f"Output voltage set to {voltage} V.")
        else:
            raise ValueError("Voltage must be between 0 and 60 V for 9202B.")

    def set_current(self, current):
        """Set the output current."""
        if 0 <= current <= 15: # 9202B max current is 15A
            self.send_command(f"CURRent:LEVel {current}")
            print(f"Output current set to {current} A.")
        else:
            raise ValueError("Current must be between 0 and 15 A for 9202B.")

    def __del__(self):
        """Destructor to ensure disconnection when object is deleted."""
        self.disconnect()
    
    def clear_voltage_protection(self):
        """Clear the voltage protection."""
        self.send_command("VOLTage:PROTection:CLEar")
        print("Voltage protection cleared.")