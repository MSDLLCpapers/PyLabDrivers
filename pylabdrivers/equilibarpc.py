import serial
import time
import re

class EquilibarError(Exception):
    """Custom exception class for Equilibar errors."""
    pass

class Equilibar:
    """
    Class to control an Equilibar pressure regulator.
    
    Attributes:
        port (str): The serial port to connect to.
        unit_id (str): The unit ID of the pressure regulator (default is 'A').
        baudrate (int): The communication speed (default is 19200).
        ser (serial.Serial): The serial connection object.
    """
    
    def __init__(self, port, unit_id='A', baudrate=19200):
        """
        Initializes the Equilibar pressure regulator instance.

        Parameters:
            port (str): The serial port to connect to.
            unit_id (str): The unit ID of the pressure regulator (default is 'A').
            baudrate (int): The communication speed (default is 19200).
        """
        self.port = port
        self.unit_id = unit_id
        self.baudrate = baudrate
        self.ser = None

    def connect(self):
        """
        Establishes a serial connection to the Equilibar pressure regulator.
        
        Raises:
            EquilibarError: If the serial port cannot be opened.
        """
        try:
            self.ser = serial.Serial(
                self.port,
                baudrate=self.baudrate,
                bytesize=8,
                parity='N',
                stopbits=1,
                timeout=1
            )
        except serial.SerialException as e:
            raise EquilibarError(f"Error opening serial port {self.port}: {str(e)}")

    def disconnect(self):
        """
        Closes the serial connection to the Equilibar pressure regulator.
        
        Raises:
            EquilibarError: If an error occurs while closing the serial port.
        """
        if self.ser and self.ser.is_open:
            try:
                self.ser.close()
            except serial.SerialException as e:
                raise EquilibarError(f"Error closing serial port: {str(e)}")
            finally:
                self.ser = None

    def send_command(self, command):
        """
        Sends a command to the Equilibar pressure regulator.

        Parameters:
            command (str): The command string to send to the regulator.
        
        Raises:
            EquilibarError: If the serial port is not open, or if an error occurs while sending the command.
        """
        full_command = f"{command}\r"
        if self.ser and self.ser.is_open:
            try:
                self.ser.write(full_command.encode())
                time.sleep(0.1)  # Small delay for processing
            except serial.SerialException as e:
                self.disconnect()
                raise EquilibarError(f"Error sending command: {str(e)}")
        else:
            raise EquilibarError("Serial port is not open. Cannot send the command.")

    def read_response(self):
        """
        Reads the response from the Equilibar pressure regulator.
        
        Returns:
            str: The response from the regulator.
        
        Raises:
            EquilibarError: If an error occurs while reading the response.
        """
        if self.ser and self.ser.is_open:
            try:
                response = self.ser.readline().decode().strip()
                return response
            except serial.SerialException as e:
                self.disconnect()
                raise EquilibarError(f"Error reading response: {str(e)}")
        return None

    def set_setpoint(self, setpoint_value):
        """
        Sets the pressure setpoint for the Equilibar pressure regulator.

        Parameters:
            setpoint_value (float): The desired pressure setpoint in psi.
        
        Raises:
            EquilibarError: If an error occurs while sending the command.
        """
        command = f"{self.unit_id}S{setpoint_value:.2f}"
        self.send_command(command)

    def get_response(self):
        """
        Polls the current pressure value from the Equilibar pressure regulator.

        Returns:
            str: The current pressure reading.
        
        Raises:
            EquilibarError: If an error occurs while sending the command or reading the response.
        """
        self.send_command(self.unit_id)
        return self.read_response()

    def set_streaming_mode(self):
        """
        Enables streaming mode on the Equilibar pressure regulator.
        
        Raises:
            EquilibarError: If an error occurs while sending the command.
        """
        self.send_command("*@=@")

    def set_polling_mode(self):
        """
        Disables streaming mode and sets the device to polling mode.
        
        Raises:
            EquilibarError: If an error occurs while sending the command.
        """
        self.send_command(f"*{self.unit_id}=@")
    
    def get_pressure(self, response):
        """
        Parses the pressure response to extract the first float number after 'A'.

        Parameters:
            response (str): The response string from the pressure regulator.

        Returns:
            float: The extracted pressure reading.
        
        Raises:
            EquilibarError: If no valid pressure reading is found in the response.
        """
        match = re.search(r'A\s*([+-]?\d+\.\d+)', response)
        if match:
            return float(match.group(1))
        else:
            raise EquilibarError("No valid pressure reading found in the response.")
            