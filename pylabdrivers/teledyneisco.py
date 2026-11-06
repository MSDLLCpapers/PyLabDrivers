import serial
import time

class TeledyneISCOError(Exception):
    """Custom exception class for Teledyne ISCO syringe pump errors."""
    pass

class TeledyneISCO:
    def __init__(self, port, unit_id=6):
        """
        Initializes the Teledyne ISCO syringe pump instance with the specified parameters.

        Parameters:
            port (str): The serial port to connect to.
            unit_id (int): The unit ID of the syringe pump (default is 6).
        """
        self.port = port
        self.unit_id = unit_id
        self.ser = None

    def connect(self):
        """
        Establishes a serial connection to the Teledyne ISCO syringe pump using the specified port.

        Raises:
            TeledyneError: If there is an error opening the serial port.
        """
        try:
            self.ser = serial.Serial(self.port, baudrate=9600, bytesize=8, parity='N', stopbits=1, timeout=1)
            print("Successfully connected to the pump.")
        except serial.SerialException as e:
            raise TeledyneISCOError(f"Error opening serial port {self.port}: {str(e)}")

    def calculate_checksum(self, message):
        """
        Calculates the checksum for the command message.

        Parameters:
            message (str): The command message.

        Returns:
            str: The checksum value in hexadecimal format.
        """
        ascii_sum = sum(ord(char) for char in message)
        checksum_value = (ascii_sum % 256)
        checksum_value = 256 - checksum_value
        checksum_hex = hex(checksum_value)[2:].upper()
        if len(checksum_hex) == 1:
            checksum_hex = '0' + checksum_hex
        return checksum_hex

    def send_command(self, command):
        """
        Sends a command to the Teledyne ISCO syringe pump over the established serial connection.

        Parameters:
            command (str): The command string to send to the pump.

        Raises:
            TeledyneError: If there is a timeout or any other serial communication error.
        """
        message = f"{self.unit_id}R0{len(command):02X}{command}"
        checksum = self.calculate_checksum(message)
        full_command = f"{message}{checksum}\r"
        if self.ser and self.ser.is_open:
            try:
                self.ser.write(full_command.encode())
                time.sleep(0.2)
            except serial.SerialTimeoutException:
                self.handle_error("Timeout occurred while sending command to the device")
            except serial.SerialException as e:
                self.handle_error(f"Error while sending command to the device: {str(e)}")
        else:
            print("Serial port is not open. Thus it cannot send the command")

    def handle_error(self, message):
        """
        Handles errors by printing the message, attempting to disconnect from the serial port,
        and then raising a TeledyneError.

        Parameters:
            message (str): The error message to handle.

        Raises:
            TeledyneError: Raised with the provided error message.
        """
        print(message)
        self.disconnect()
        raise TeledyneISCOError(message)

    def initialize(self):
        """
        Initializes the Teledyne ISCO syringe pump by setting it to remote control mode.
        """
        self.send_command("REMOTE")

    def set_units(self, flowrate_unit, pressure_unit):
        """
        Sets the units for flow rate and pressure.
        Acceptable units are: ATM, BAR, KPA, PSI, ML/MIN, ML/HR, UL/MIN, UL/HR

        Parameters:
            flowrate_unit (str): The desired flow rate unit.
            pressure_unit (str): The desired pressure unit.
        """
        self.send_command(f"UNITSA={flowrate_unit}")
        self.send_command(f"UNITSA={pressure_unit}")

    def set_constantflow_mode(self):
        """
        Puts the Teledyne ISCO syringe pump in constant flow mode.
        """
        self.send_command("CONST FLOW")

    def set_constantpressure_mode(self):
        """
        Puts the Teledyne ISCO syringe pump in constant pressure mode.
        """
        self.send_command("CONST PRESS")

    def set_flowrate(self, target_flowrate):
        """
        Sets the target flow rate for the Teledyne ISCO syringe pump.

        Parameters:
            target_flowrate (float): The target flow rate.
        """
        self.send_command(f"FLOWA={target_flowrate}")

    def set_pressure(self, target_pressure):
        """
        Sets the target pressure for the Teledyne ISCO syringe pump.

        Parameters:
            target_pressure (float): The target pressure.
        """
        self.send_command(f"PRESS={target_pressure}")

    def run(self):
        """
        Starts the Teledyne ISCO syringe pump.
        """
        self.send_command("RUN")

    def stop(self):
        """
        Stops the Teledyne ISCO syringe pump.
        """
        self.send_command("STOP")

    def clearall(self):
        """
        Stops all motors and sets flow rate and pressure setpoints to zero for the Teledyne ISCO syringe pump.
        """
        self.send_command("CLEAR")
        self.send_command("LOCAL")

    def disconnect(self):
        """
        Closes the serial connection to the Teledyne ISCO syringe pump if it is open.

        Raises:
            TeledyneError: If there is an error closing the serial port.
        """
        if self.ser and self.ser.is_open:
            try:
                self.ser.close()
                print(f"Serial port {self.port} closed successfully.")
            except serial.SerialException as e:
                raise TeledyneISCOError(f"Error in closing serial port {self.port}: {str(e)}")
            finally:
                self.ser = None
        else:
            print(f"Serial port {self.port} is already closed or wasn't opened.")

    def set_max_flowrate_limit(self, max_limit):
        """
        Sets the maximum flow rate limit for the Teledyne ISCO syringe pump.

        Parameters:
            max_limit (float): The maximum flow rate limit.
        """
        self.send_command(f"MAXFLOWA={max_limit}")

    def set_min_flowrate_limit(self, min_limit):
        """
        Sets the minimum flow rate limit for the Teledyne ISCO syringe pump.

        Parameters:
            min_limit (float): The minimum flow rate limit.
        """
        self.send_command(f"MINFLOWA={min_limit}")

    def set_max_pressure_limit(self, max_limit):
        """
        Sets the maximum pressure limit for the Teledyne ISCO syringe pump.

        Parameters:
            max_limit (float): The maximum pressure limit.
        """
        self.send_command(f"MAXPRESSA={max_limit}")

    def set_min_pressure_limit(self, min_limit):
        """
        Sets the minimum pressure limit for the Teledyne ISCO syringe pump.

        Parameters:
            min_limit (float): The minimum pressure limit.
        """
        self.send_command(f"MINPRESSA={min_limit}")

    def set_refill_flowrate(self, target_refill_flowrate):
        """
        Sets the refill flow rate for the Teledyne ISCO syringe pump.

        Parameters:
            target_refill_flowrate (float): The target refill flow rate.
        """
        self.send_command(f"REFILL={target_refill_flowrate}")

    def refill(self):
        """
        Activates the refill cycle of the Teledyne ISCO syringe pump.
        """
        self.send_command("REFILL")

    def get_remaining_volume(self):
        """
        Returns the remaining volume in the syringe cylinder.

        Returns:
            str: The remaining volume.

        Raises:
            TeledyneError: If there is a serial communication error or invalid data is received.
        """
        try:
            self.send_command("VOLA")
            response = self.ser.readline().decode().strip()
            return response
        except ValueError as e:
            self.handle_error(f"Invalid data received: {str(e)}")
        except serial.SerialException as e:
            self.handle_error(f"Error reading the requested value from the device: {str(e)}")

    def get_flowrate(self):
        """
        Returns the current flow rate of the Teledyne ISCO syringe pump.

        Returns:
            str: The current flow rate.

        Raises:
            TeledyneError: If there is a serial communication error or invalid data is received.
        """
        try:
            self.send_command("FLOWA")
            response = self.ser.readline().decode().strip()
            return response
        except ValueError as e:
            self.handle_error(f"Invalid data received: {str(e)}")
        except serial.SerialException as e:
            self.handle_error(f"Error reading the requested value from the device: {str(e)}")

    def get_pressure(self):
        """
        Returns the current pressure of the Teledyne ISCO syringe pump.

        Returns:
            str: The current pressure.

        Raises:
            TeledyneError: If there is a serial communication error or invalid data is received.
        """
        try:
            self.send_command("PRESSA")
            response = self.ser.readline().decode().strip()
            return response
        except ValueError as e:
            self.handle_error(f"Invalid data received: {str(e)}")
        except serial.SerialException as e:
            self.handle_error(f"Error reading the requested value from the device: {str(e)}")