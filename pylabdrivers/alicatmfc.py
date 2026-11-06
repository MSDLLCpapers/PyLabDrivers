import serial
import time

class AlicatError(Exception):
    """Custom exception class for Alicat errors."""
    pass

class AlicatMFC:
    """
    Class to control an Alicat mass flow controller (MFC).
    
    Attributes:
        port (str): The serial port to connect to.
        unit_id (str): The unit ID of the MFC (default is 'A').
        baudrate (int): The baud rate for serial communication (default is 19200).
        ser (serial.Serial): The serial connection object.
    """
    
    def __init__(self, port, unit_id='A', baudrate=19200):
        """
        Initializes the Alicat MFC instance with the specified parameters.
        
        Parameters:
            port (str): The serial port to connect to.
            unit_id (str): The unit ID of the MFC (default is 'A').
            baudrate (int): The baud rate for serial communication (default is 19200).
        """
        self.port = port
        self.unit_id = unit_id
        self.baudrate = baudrate
        self.ser = None

    def connect(self):
        """
        Establishes a serial connection to the Alicat MFC using the specified port.
        
        Raises:
            AlicatError: If the serial port cannot be opened.
        """
        try:
            self.ser = serial.Serial(self.port, baudrate=self.baudrate, bytesize=8, parity='N', stopbits=1, timeout=1)
        except serial.SerialException as e:
            raise AlicatError(f"Error opening serial port {self.port}: {str(e)}")
            
    def disconnect(self):
        """
        Closes the serial connection to the Alicat MFC if it is open.
        
        Raises:
            AlicatError: If an error occurs while closing the serial port.
        """
        if self.ser and self.ser.is_open:
            try:
                self.ser.close()
            except serial.SerialException as e:
                raise AlicatError(f"Error closing serial port {self.port}: {str(e)}")
            finally:
                self.ser = None
        else:
            print(f"Serial port {self.port} is already closed or wasn't opened.")
            
    def send_command(self, command):
        """
        Sends a command to the Alicat MFC over the established serial connection.
    
        Parameters:
        command (str): The command string to send to the MFC.
    
        Raises:
        AlicatError: If the serial port is not open, or if an error occurs while sending the command.
     """
        if self.ser and self.ser.is_open:
            try:
                full_command = f"{self.unit_id}{command}\r"
                self.ser.write(full_command.encode())
                time.sleep(0.2)  # Small delay to ensure proper communication
            except serial.SerialTimeoutException:
                self.disconnect()
                raise AlicatError("Timeout occurred while sending command to the device")
            except serial.SerialException as e:
                self.disconnect()
                raise AlicatError(f"Error while sending command to the device: {str(e)}")
            except Exception as e:  # Catch any unforeseen exceptions
                self.disconnect()
                raise AlicatError(f"Unexpected error while sending command: {str(e)}")
        else:
            raise AlicatError("Serial port is not open. Cannot send the command.")
            
    def read_response(self):
        """
        Reads the response from the Alicat MFC.
        
        Returns:
            str: The response from the MFC.
            
        Raises:
            AlicatError: If an error occurs while reading the response.
        """
        try:
            response = self.ser.readline().decode().strip()
            return response
        except serial.SerialException as e:
            self.disconnect()
            raise AlicatError(f"Error reading response from the device: {str(e)}")
            
    def poll_data(self):
        """
        Polls the device for its current measurements.
        
        Returns:
            float: The actual flow rate from the device.
            
        Raises:
            AlicatError: If an error occurs while polling the data.
        """
        try:
            self.send_command("")
            response = self.read_response()
            
            # Split the response by whitespace and isolate the fourth element which is the actual flow rate
            data_parts = response.split()
            actual_flow_rate = float(data_parts[3])  # The fourth element is the actual flow rate in sccm or ml/min
            return actual_flow_rate
        except (IndexError, ValueError) as e:
            self.disconnect()
            raise AlicatError(f"Error extracting the actual flow rate from the data frame: {str(e)}")
            
    def start_streaming(self):
        """
        Puts the Alicat MFC into streaming mode.
        
        Raises:
            AlicatError: If an error occurs while sending the command.
        """
        self.send_command("@ @")
        
    def get_available_gases(self):
        """
        Returns the list of available gases for the Alicat MFC.
        
        Returns:
            str: A list of available gases.
            
        Raises:
            AlicatError: If an error occurs while sending the command or reading the response.
        """
        self.send_command("??G*")
        return self.read_response()
        
    def set_gas(self, gas_id):
        """
        Sets the gas for the Alicat MFC.
        
        Parameters:
            gas_id (int): The gas ID to set.
            
        Raises:
            AlicatError: If an error occurs while sending the command.
        """
        self.send_command(f"G{gas_id}")
        
    def set_setpoint(self, setpoint_value):
        """
        Sets the setpoint for the Alicat MFC.
        
        Parameters:
            setpoint_value (float): The new setpoint value.
            
        Raises:
            AlicatError: If an error occurs while sending the command.
        """
        self.send_command(f"S{setpoint_value}")
        
    def get_status(self):
        """
        Gets the current status of the Alicat MFC.
        
        Returns:
            float: The actual flow rate from the device.
            
        Raises:
            AlicatError: If an error occurs while polling the data.
        """
        return self.poll_data()