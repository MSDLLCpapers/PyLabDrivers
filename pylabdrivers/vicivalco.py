import serial
import time

class ValcoValveError(Exception):
    """Custom exception for handling errors related to the Valco Valve operations."""
    pass

class VICI:
    def __init__(self, port: str):
        """
        Initialize the VICI Valco Valve instance with the specified serial port.

        Parameters:
            port (str): The serial port (e.g., 'COM6') to which the valve controller is connected.
        """
        self.port = port
        self.ser = None

    def connect(self):
        """
        Establishes a serial connection to the VICI Valco Valve using the specified port.

        Raises:
            ValcoValveError: If there is an issue opening the serial port.
        """
        try:
            self.ser = serial.Serial(self.port, baudrate=9600, bytesize=serial.EIGHTBITS,
                                     parity=serial.PARITY_NONE, stopbits=serial.STOPBITS_ONE, timeout=1)
        except serial.SerialException as e:
            raise ValcoValveError(f"Error opening serial port {self.port}: {str(e)}")

    def send_command(self, command: str):
        """
        Sends a command to the VICI Valco Valve over the established serial connection.

        Parameters:
            command (str): The command string to send to the valve.

        Raises:
            ValcoValveError: If there is a timeout or serial communication error.
        """
        full_command = f"{command}\r"
        if self.ser and self.ser.is_open:
            try:
                self.ser.write(full_command.encode())
                time.sleep(0.2) # Adjust based on device's response time
            except (serial.SerialTimeoutException, serial.SerialException) as e:
                self.disconnect()
                raise ValcoValveError(f"Error while sending command to the device: {str(e)}")
        else:
            raise ValcoValveError("Serial port is not open. Thus it cannot send the command")

    def _read_response(self) -> str:
        """
        Internal method to read a response from the valve after sending a command.

        Returns:
            str: The response from the valve.

        Raises:
            ValcoValveError: If invalid data is received or there's an error reading from the device.
        """
        try:
            response = self.ser.readline().decode().strip()
            return response
        except (ValueError, serial.SerialException) as e:
            self.disconnect()
            raise ValcoValveError(f"Error reading the requested value from the device: {str(e)}")

    def switch(self, position: int):
        """
        Moves the valve to a specified position.

        Parameters:
            position (int): The position number to move to.
        """
        self.send_command(f"GO{position}")

    def home(self):
        """Moves the valve to the first position."""
        self.send_command("HM")

    def move_clockwise(self, position: int):
        """
        Moves the valve clockwise to a specified position.

        Parameters:
            position (int): The position number to move to.
        """
        self.send_command(f"CW{position}")

    def move_counter_clockwise(self, position: int):
        """
        Moves the valve counter-clockwise to a specified position.

        Parameters:
            position (int): The position number to move to.
        """
        self.send_command(f"CC{position}")

    def toggle(self):
        """Toggles the valve position to the opposite state."""
        self.send_command("TO")

    def learn(self):
        """Initiates the valve's learn stops location process."""
        self.send_command("LRN")

    def get_status(self) -> str:
        """
        Fetches the current status of the valve.

        Returns:
            str: The status of the actuator.

        Raises:
            ValcoValveError: If invalid data is received or there's an error reading from the device.
        """
        self.send_command("STAT")
        return self._read_response()

    def get_current_position(self) -> str:
        """
        Fetches the current position of the valve.

        Returns:
            str: The current position.

        Raises:
            ValcoValveError: If invalid data is received or there's an error reading from the device.
        """
        self.send_command("CP")
        return self._read_response().lstrip("CP0")

    def get_number_of_positions(self) -> str:
        """
        Retrieves the number of positions the actuator is currently set to.

        Returns:
            str: The number of positions.

        Raises:
            ValcoValveError: If invalid data is received or there's an error reading from the device.
        """
        self.send_command("NP")
        return self._read_response()

    def set_number_of_positions(self, number: int):
        """
        Sets the number of positions for the valve.

        Parameters:
            number (int): The number of positions to set.
        """
        self.send_command(f"NP{number}")

    def disconnect(self):
        if self.ser and self.ser.is_open:
            try:
                self.ser.close()
                self.ser = None  # Set to None after closing
            except serial.SerialException as e:
                raise ValcoValveError(f"Error in closing serial port {self.port}: {str(e)}")
        else:
            print(f"Serial port {self.port} is already closed or wasn't opened.")
            self.ser = None  # Also set to None if it wasn't opened