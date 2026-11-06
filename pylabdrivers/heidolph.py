import serial
import time

class HeidolphStirrerError(Exception):
    """Custom exception class for Heidolph stirrer errors."""
    pass

class HeidolphStirrer:
    def __init__(self, port):
        """
        Initializes the Heidolph stirrer instance.
        
        Parameters:
            port (str): The serial port to connect to.
        """
        self.port = port
        self.ser = None

    def connect(self):
        """
        Establishes a serial connection to the Heidolph stirrer.
        
        Raises:
            HeidolphStirrerError: If there is an error opening the serial port.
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
            print("Successfully connected to the stirrer.")
        except serial.SerialException as e:
            raise HeidolphStirrerError(f"Error opening serial port {self.port}: {e}")

    def disconnect(self):
        """
        Closes the serial connection to the stirrer if it is open.
        
        Raises:
            HeidolphStirrerError: If there is an error closing the serial port.
        """
        if self.ser and self.ser.is_open:
            try:
                self.ser.close()
                print(f"Serial port {self.port} closed successfully.")
            except serial.SerialException as e:
                raise HeidolphStirrerError(f"Error closing serial port {self.port}: {e}")
            finally:
                self.ser = None
        else:
            print(f"Serial port {self.port} is already closed or was not opened.")

    def write_command(self, command):
        """
        Sends a command to the stirrer without reading its response.
        A carriage return and newline are appended to indicate the end-of-command.
        
        Parameters:
            command (str): The command string to send.
            
        Raises:
            HeidolphStirrerError: If the serial port is not open or a communication error occurs.
        """
        full_command = command + "\r\n"
        if self.ser and self.ser.is_open:
            try:
                self.ser.write(full_command.encode())
                # Allow time for the stirrer to process the command.
                time.sleep(0.1)
            except serial.SerialTimeoutException:
                raise HeidolphStirrerError("Timeout occurred while sending command.")
            except serial.SerialException as e:
                raise HeidolphStirrerError(f"Serial communication error: {e}")
        else:
            raise HeidolphStirrerError("Serial port is not open.")

    def read_response(self):
        """
        Reads the stirrer's response from the serial port.
        
        Returns:
            str: The decoded stirrer response.
            
        Raises:
            HeidolphStirrerError: If a communication error occurs.
        """
        if self.ser and self.ser.is_open:
            try:
                response = self.ser.readline()
                response_str = response.decode().strip()
                return response_str
            except serial.SerialException as e:
                raise HeidolphStirrerError(f"Serial communication error: {e}")
        else:
            raise HeidolphStirrerError("Serial port is not open.")

    def query_command(self, command):
        """
        Combines writing a command and then reading the stirrer's response.
        
        Parameters:
            command (str): The command string to send.
            
        Returns:
            str: The stirrer's response.
        """
        self.write_command(command)
        return self.read_response()

    # ---------------------------
    # Stirrer command methods below.
    # ---------------------------

    def get_actual_speed(self):
        """
        Retrieves the actual speed value (rpm).
        
        Command: r
        Expected Response: RPM: xxxx
        
        Returns:
            str: The stirrer's response.
        """
        return self.query_command("r")

    def get_set_speed(self):
        """
        Retrieves the set speed value (rpm).
        
        Command: s
        Expected Response: SET: xxxx
        
        Returns:
            str: The stirrer's response.
        """
        return self.query_command("s")

    def get_torque(self):
        """
        Retrieves the torque value (Nmm).
        
        Command: m
        Expected Response: NCM: xxxx
        
        Returns:
            str: The stirrer's response.
        """
        return self.query_command("m")

    def get_fault(self):
        """
        Retrieves the fault status.
        
        Command: f
        Expected Response: FLT: <status>
        
        Returns:
            str: The stirrer's response.
        """
        return self.query_command("f")

    def get_device_info(self):
        """
        Retrieves the device information.
        
        Command: T
        Expected Response: HT:100P
        
        Returns:
            str: The stirrer's response.
        """
        return self.query_command("T")

    def set_speed(self, speed_value):
        """
        Sets the stirrer's speed (rpm).
        
        Command: Rxxxx (where xxxx is the speed value)
        Expected Response: SET:xxxx
        
        Parameters:
            speed_value (int): Desired speed value.
        """
        speed_str = f"{speed_value:04d}"
        return self.query_command("R" + speed_str)

    def clear_error(self):
        """
        Clears the error status.
        
        Command: C
        Expected Response: Clear Error
        """
        return self.query_command("C")

    def disable_remote(self):
        """
        Disables remote operation.
        
        Command: D
        Expected Response: Direct control
        """
        return self.query_command("D")

    def calibrate_torque(self):
        """
        Calibrates the torque to zero.
        
        Command: N
        Expected Response: Null reference
        """
        return self.query_command("N")

    def switch_on_gear_stage_II(self):
        """
        Switches on gear stage II.
        
        Command: A
        Expected Response: A direction
        """
        return self.query_command("A")

    def switch_on_gear_stage_I(self):
        """
        Switches on gear stage I.
        
        Command: B
        Expected Response: B direction
        """
        return self.query_command("B")

    def stop_stirrer(self):
        """
        Stops the stirrer.
        
        Command: R0000
        Expected Response: R0000\r\nSet:0
        """
        return self.query_command("R0000")
    