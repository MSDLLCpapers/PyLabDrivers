import serial 
import time

class TeledyneM1ReaxusError(Exception):
    """Custom exception class for Teledyne M1 Reaxus errors."""
    pass

class TeledyneM1Reaxus:
    def __init__(self, port):
        """
        Initializes the Teledyne M1 Reaxus pump instance.
        
        Parameters:
            port (str): The serial port to connect to.
        """
        self.port = port
        self.ser = None

    def connect(self):
        """
        Establishes a serial connection to the Teledyne M1 Reaxus pump.
        
        Raises:
            TeledyneM1ReaxusError: If there is an error opening the serial port.
        """
        try:
            self.ser = serial.Serial(
                self.port,
                baudrate=9600,
                bytesize=8,
                parity='N',
                stopbits=1,
                timeout=1
            )
            print("Successfully connected to the pump.")
        except serial.SerialException as e:
            raise TeledyneM1ReaxusError(f"Error opening serial port {self.port}: {e}")

    def disconnect(self):
        """
        Closes the serial connection to the pump if it is open.
        
        Raises:
            TeledyneM1ReaxusError: If there is an error closing the serial port.
        """
        if self.ser and self.ser.is_open:
            try:
                self.ser.close()
                print(f"Serial port {self.port} closed successfully.")
            except serial.SerialException as e:
                raise TeledyneM1ReaxusError(f"Error closing serial port {self.port}: {e}")
            finally:
                self.ser = None
        else:
            print(f"Serial port {self.port} is already closed or was not opened.")

    def write_command(self, command):
        """
        Sends a command to the pump without reading its response.
        A carriage return is appended to indicate the end-of-command.
        
        Parameters:
            command (str): The command string to send.
            
        Raises:
            TeledyneM1ReaxusError: If the serial port is not open or a communication error occurs.
        """
        full_command = command + "\r"
        if self.ser and self.ser.is_open:
            try:
                self.ser.write(full_command.encode())
                # Allow time for the pump to process the command.
                time.sleep(0.2)
            except serial.SerialTimeoutException:
                raise TeledyneM1ReaxusError("Timeout occurred while sending command.")
            except serial.SerialException as e:
                raise TeledyneM1ReaxusError(f"Serial communication error: {e}")
        else:
            raise TeledyneM1ReaxusError("Serial port is not open.")

    def read_response(self):
        """
        Reads the pump's response from the serial port until the termination character '/' is encountered.
        
        Returns:
            str: The decoded pump response.
            
        Raises:
            TeledyneM1ReaxusError: If an error response is received or a communication error occurs.
        """
        if self.ser and self.ser.is_open:
            try:
                response = self.ser.read_until(b'/')
                response_str = response.decode().strip()
                if response_str.startswith("Er"):
                    # Clear any residual characters from the command buffer.
                    self.ser.write("#".encode())
                    raise TeledyneM1ReaxusError(f"Error response received from pump: {response_str}")
                return response_str
            except serial.SerialException as e:
                raise TeledyneM1ReaxusError(f"Serial communication error: {e}")
        else:
            raise TeledyneM1ReaxusError("Serial port is not open.")

    def query_command(self, command):
        """
        Combines writing a command and then reading the pump's response.
        
        Parameters:
            command (str): The command string to send.
            
        Returns:
            str: The pump's response.
        """
        self.write_command(command)
        return self.read_response()

    # ---------------------------
    # Pump command methods below.
    # ---------------------------

    # GET methods: Send command and read/return response.
    def get_current_conditions(self):
        """
        Retrieves current conditions: operating pressure and flow rate.
        
        Command: CC
        Expected Response: OK,<pressure>,<flow>/
        
        Returns:
            str: The pump's response.
        """
        return self.query_command("CC")

    def get_status(self):
        """
        Retrieves the current status of the pump.
        
        Command: CS
        Expected Response: OK,<flow>,<UPL>,<LPL>,<units>,0,<R/S>,0/
        
        Returns:
            str: The pump's response.
        """
        return self.query_command("CS")

    def get_seal(self):
        """
        Retrieves the seal stroke counter value.
        
        Command: GS
        Expected Response: OK,GS:<seal>/
        
        Returns:
            str: The pump's response.
        """
        return self.query_command("GS")

    def get_id(self):
        """
        Retrieves firmware version and part number information.
        
        Command: ID
        Expected Response: OK, <ID> Version <version>/
        
        Returns:
            str: The pump's response.
        """
        return self.query_command("ID")

    def get_max_flow(self):
        """
        Retrieves the maximum allowable flow rate of the pump in ml/min.
        
        Command: MF
        Expected Response: OK,MF:<max_flow>/
        
        Returns:
            str: The pump's response.
        """
        return self.query_command("MF")

    # SET methods: Only send command without reading a response.
    def clear_faults(self):
        """
        Clears any active faults.
        
        Command: CF
        Expected Response: OK/ (response is not read)
        """
        self.write_command("CF")

    def set_flow_input(self, flow_value):
        """
        Sets the pump's flow rate using a 5-digit value.
        If the entered value exceeds the pump's maximum allowable flow,
        the pump automatically adjusts to the maximum.
        
        Command: FIxxx (where xxxxx is the 5-digit flow rate)
        Expected Response: OK/ (response is not read)
        
        Parameters:
            flow_value (int): Desired flow rate (0 to 400).
            
        Raises:
            ValueError: If flow_value is out of range.
        """
        if not (0 <= flow_value <= 400):
            raise ValueError("Flow input must be between 0 and 400.")
        flow_str = f"{flow_value:05d}"
        self.write_command("FI" + flow_str)

    def keypad_disable(self):
        """
        Disables the front panel buttons.
        
        Command: KD
        Expected Response: OK/ (response is not read)
        """
        self.write_command("KD")
        
    def stop(self):
        """
        Stops the pump.
        
        Command: ST
        Expected Response: OK/ (response is not read)
        """
        self.write_command("ST")
        
    def run(self):
        """
        Runs the pump.
        
        Command: RU
        Expected Response: OK/ (response is not read)
        """
        self.write_command("RU")

    def keypad_enable(self):
        """
        Enables the front panel buttons.
        
        Command: KE
        Expected Response: OK/ (response is not read)
        """
        self.write_command("KE")
