import serial
import time

class FloDxError(Exception):
    """Custom exception class for Global FIA FloDx pressure sensor errors."""
    pass

class FloDxPressureSensor:
    """
    A class for controlling a Global FIA FloDx Pressure Sensor via RS-232 or USB using the pySerial library.

    Attributes:
        port (str): The serial port connected to the sensor (e.g., 'COM7').
        ser (serial.Serial): The serial connection to the sensor.
    """

    def __init__(self, port):
        """
        Initializes the pressure sensor object with a serial connection.

        Args:
            port (str): The serial port connected to the sensor (e.g., 'COM7').
        """
        self.port = port
        self.ser = None

    def connect(self):
        """
        Establishes a serial connection to the pressure sensor.

        Raises:
            FloDxError: If there is an issue opening the serial port.
        """
        try:
            self.ser = serial.Serial(self.port, baudrate=9600, bytesize=8, parity='N', stopbits=1, timeout=1)
            print("Connection successful")
        except serial.SerialException as e:
            raise FloDxError(f"Error opening serial port {self.port}: {str(e)}")
            self.ser = None

    def send_command(self, command):
        """
        Sends a command to the pressure sensor.

        Args:
            command (str): The command string to be sent to the sensor.

        Raises:
            FloDxError: If there is an issue sending the command, including timeout or serial exceptions.
        """
        if self.ser and self.ser.is_open:
            try:
                self.ser.write((command + '\r').encode())
            except serial.SerialTimeoutException:
                self.disconnect()
                raise FloDxError("Timeout occurred while sending command to the device")
            except serial.SerialException as e:
                self.disconnect()
                raise FloDxError(f"Error while sending command to the device: {str(e)}")
        else:
            raise FloDxError("Serial port is not open. Cannot send the command.")

    def read_pressure(self):
        """
        Sends the command to read pressure and returns the pressure value.

        Returns:
            float: The pressure value read from the sensor.

        Raises:
            FloDxError: If the response from the device is invalid or cannot be parsed.
        """
        self.send_command('1,8')
        time.sleep(1)
        try:
            response = self.ser.readline().decode().strip().split(", ")[2]
            pressure_value = float(response)
            return pressure_value
        except (IndexError, ValueError) as e:
            self.disconnect()
            raise FloDxError(f"Invalid response received: {response}")

    def disconnect(self):
        """
        Closes the serial connection to the pressure sensor.
        """
        if self.ser and self.ser.is_open:
            try:
                self.ser.close()
                print("Disconnection successful")
            except serial.SerialException as e:
                raise FloDxError(f"Error in closing serial port {self.port}: {str(e)}")
            finally:
                self.ser = None
        else:
            print(f"Serial port {self.port} is already closed or wasn't opened.")