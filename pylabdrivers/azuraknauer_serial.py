import serial 
import time

class AzuraKnauerPumpError(Exception):
    """Custom exception class for Azura Knauer pump errors."""
    pass

class AzuraKnauerPump:
    """
    Class to control an Azura Knauer pump via a serial (RS-232) interface.

    Communication specifications:
        - Baud rate: 9600
        - 8 data bits
        - 1 stop bit
        - No parity

    Commands are sent as a string with a colon separating the command and its parameter (if any)
    and terminated with a carriage return (\\r).

    Example:
        To set the flow to 100 μl/min, the driver sends: "FLOW:100\\r"
    """

    def __init__(self, port, baudrate=9600, timeout=0.1, rtscts=False, xonxoff=True):
        """
        Initializes the pump instance.

        Parameters:
            port (str): The serial port to connect to.
            baudrate (int): The baud rate for communication (default is 9600).
            timeout (float): The read timeout in seconds (default is 1).
            rtscts (bool): Enable RTS/CTS hardware flow control (default is False).
            xonxoff (bool): Enable XON/XOFF software flow control (default is False).
        """
        self.port = port
        self.baudrate = baudrate
        self.timeout = timeout
        self.rtscts = rtscts
        self.xonxoff = xonxoff
        self.ser = None

    def connect(self):
        """
        Opens the serial connection to the pump.

        Raises:
            AzuraKnauerPumpError: If the port cannot be opened.
        """
        try:
            self.ser = serial.Serial(
                self.port,
                baudrate=self.baudrate,
                bytesize=8,
                parity='N',
                stopbits=1,
                timeout=self.timeout,
                rtscts=self.rtscts,
                xonxoff=self.xonxoff
            )
        except serial.SerialException as e:
            raise AzuraKnauerPumpError(f"Error opening serial port {self.port}: {str(e)}")

    def disconnect(self):
        """
        Closes the serial connection to the pump.

        Raises:
            AzuraKnauerPumpError: If an error occurs while closing the port.
        """
        if self.ser and self.ser.is_open:
            try:
                self.ser.close()
            except serial.SerialException as e:
                raise AzuraKnauerPumpError(f"Error closing serial port {self.port}: {str(e)}")
            finally:
                self.ser = None
        else:
            print(f"Serial port {self.port} is already closed or was never opened.")

    def send_command(self, command):
        """
        Sends a command to the pump.

        Parameters:
            command (str): The command string (with or without a parameter).
                           For write commands with a parameter, include the colon and value,
                           e.g. "FLOW:100". For read commands, use the command followed by a colon,
                           e.g. "FLOW:".

        Raises:
            AzuraKnauerPumpError: If the command cannot be sent.
        """
        if self.ser and self.ser.is_open:
            try:
                full_command = f"{command}\r"
                self.ser.write(full_command.encode())
                # A small delay to allow the pump to process the command
                time.sleep(0.2)
            except serial.SerialTimeoutException:
                self.disconnect()
                raise AzuraKnauerPumpError("Timeout occurred while sending command to the pump")
            except serial.SerialException as e:
                self.disconnect()
                raise AzuraKnauerPumpError(f"Error while sending command: {str(e)}")
            except Exception as e:
                self.disconnect()
                raise AzuraKnauerPumpError(f"Unexpected error while sending command: {str(e)}")
        else:
            raise AzuraKnauerPumpError("Serial port is not open. Cannot send the command.")

    def read_response(self):
        """
        Reads the response from the pump.

        Returns:
            str: The response string from the pump.

        Raises:
            AzuraKnauerPumpError: If an error occurs while reading the response.
        """
        try:
            response = self.ser.readline().decode().strip()
            return response
        except serial.SerialException as e:
            self.disconnect()
            raise AzuraKnauerPumpError(f"Error reading response: {str(e)}")

    # ----- Pump-specific commands below -----

    # FLOW command (read/write)
    def set_flow(self, flow_value):
        """
        Sets the flow rate in μl/min.

        Parameters:
            flow_value (int or float): The desired flow rate (range: 0 to 5000).

        Raises:
            ValueError: If flow_value is outside the allowed range.
        """
        if not (0 <= flow_value <= 50000):
            raise ValueError("Flow value must be between 0 and 5000 μl/min.")
        self.send_command(f"FLOW:{flow_value}")

    def get_flow(self):
        """
        Reads the current flow rate from the pump.

        Returns:
            float: The current flow rate in μl/min.

        Raises:
            AzuraKnauerPumpError: If the response cannot be parsed.
        """
        self.send_command("FLOW:")
        response = self.read_response()
        try:
            return float(response)
        except ValueError:
            raise AzuraKnauerPumpError(f"Invalid response for FLOW: {response}")

    # PRESSURE command (read only)
    def get_pressure(self):
        """
        Reads the pressure from the pump.

        Returns:
            float: The current pressure in 0.1 MPa.

        Raises:
            AzuraKnauerPumpError: If the response cannot be parsed.
        """
        self.send_command("PRESSURE:")
        response = self.read_response()
        try:
            return float(response)
        except ValueError:
            raise AzuraKnauerPumpError(f"Invalid response for PRESSURE: {response}")

    # HEADTYPE command (read/write)
    def set_head_type(self, head_type):
        """
        Sets the pump-head type.

        Parameters:
            head_type (int): The pump-head type (allowed values: 10 or 50).

        Raises:
            ValueError: If head_type is not one of the allowed values.
        """
        if head_type not in [10, 50]:
            raise ValueError("Head type must be either 10 or 50.")
        self.send_command(f"HEADTYPE:{head_type}")

    def get_head_type(self):
        """
        Reads the current pump-head type.

        Returns:
            int: The pump-head type.

        Raises:
            AzuraKnauerPumpError: If the response cannot be parsed.
        """
        self.send_command("HEADTYPE:")
        response = self.read_response()
        try:
            return int(response)
        except ValueError:
            raise AzuraKnauerPumpError(f"Invalid response for HEADTYPE: {response}")

    # REMOTE and LOCAL commands (write only)
    def set_remote(self):
        """
        Disables manual parameter input (except for the START/STOP button).
        """
        self.send_command("REMOTE")

    def set_local(self):
        """
        Re-enables manual parameter input.
        """
        self.send_command("LOCAL")

    # ON and OFF commands (write only)
    def start(self):
        """
        Starts the pump.
        """
        self.send_command("ON")

    def stop(self):
        """
        Stops the pump.
        """
        self.send_command("OFF")

    # PMIN and PMAX commands for 10 ml pump head (read/write)
    def set_pmin10(self, value):
        """
        Sets the minimum pressure for a 10 ml pump head (in 0.1 MPa).

        Parameters:
            value (int): Allowed range is 0 to 400.
        """
        if not (0 <= value <= 400):
            raise ValueError("PMIN10 value must be between 0 and 400 (in 0.1 MPa).")
        self.send_command(f"PMIN10:{value}")

    def get_pmin10(self):
        """
        Reads the minimum pressure setting for a 10 ml pump head.

        Returns:
            int: The minimum pressure (in 0.1 MPa).

        Raises:
            AzuraKnauerPumpError: If the response cannot be parsed.
        """
        self.send_command("PMIN10:")
        response = self.read_response()
        try:
            return int(response)
        except ValueError:
            raise AzuraKnauerPumpError(f"Invalid response for PMIN10: {response}")

    def set_pmax10(self, value):
        """
        Sets the maximum pressure for a 10 ml pump head (in 0.1 MPa).

        Parameters:
            value (int): Allowed range is 0 to 400.
        """
        if not (0 <= value <= 400):
            raise ValueError("PMAX10 value must be between 0 and 400 (in 0.1 MPa).")
        self.send_command(f"PMAX10:{value}")

    def get_pmax10(self):
        """
        Reads the maximum pressure setting for a 10 ml pump head.

        Returns:
            int: The maximum pressure (in 0.1 MPa).

        Raises:
            AzuraKnauerPumpError: If the response cannot be parsed.
        """
        self.send_command("PMAX10:")
        response = self.read_response()
        try:
            return int(response)
        except ValueError:
            raise AzuraKnauerPumpError(f"Invalid response for PMAX10: {response}")

    # PMIN and PMAX commands for 50 ml pump head (read/write)
    def set_pmin50(self, value):
        """
        Sets the minimum pressure for a 50 ml pump head (in 0.1 MPa).

        Parameters:
            value (int): Allowed range is 0 to 150.
        """
        if not (0 <= value <= 150):
            raise ValueError("PMIN50 value must be between 0 and 150 (in 0.1 MPa).")
        # Note: The documentation lists this command as "PMIN%):". Adjust if necessary.
        self.send_command(f"PMIN50:{value}")

    def get_pmin50(self):
        """
        Reads the minimum pressure setting for a 50 ml pump head.

        Returns:
            int: The minimum pressure (in 0.1 MPa).

        Raises:
            AzuraKnauerPumpError: If the response cannot be parsed.
        """
        self.send_command("PMIN50:")
        response = self.read_response()
        try:
            return int(response)
        except ValueError:
            raise AzuraKnauerPumpError(f"Invalid response for PMIN50: {response}")

    def set_pmax50(self, value):
        """
        Sets the maximum pressure for a 50 ml pump head (in 0.1 MPa).

        Parameters:
            value (int): Allowed range is 0 to 150.
        """
        if not (0 <= value <= 150):
            raise ValueError("PMAX50 value must be between 0 and 150 (in 0.1 MPa).")
        # Note: The documentation lists this command as "PMAX%):". Adjust if necessary.
        self.send_command(f"PMAX50:{value}")

    def get_pmax50(self):
        """
        Reads the maximum pressure setting for a 50 ml pump head.

        Returns:
            int: The maximum pressure (in 0.1 MPa).

        Raises:
            AzuraKnauerPumpError: If the response cannot be parsed.
        """
        self.send_command("PMAX50:")
        response = self.read_response()
        try:
            return int(response)
        except ValueError:
            raise AzuraKnauerPumpError(f"Invalid response for PMAX50: {response}")
