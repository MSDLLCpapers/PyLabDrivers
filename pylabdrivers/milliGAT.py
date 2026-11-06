import serial
import time

class MilliGAT:
    """
    A class to represent the MilliGAT pump from Global FIA.
    
    Attributes:
    -----------
    port : str
        Serial port name (e.g., 'COM4').
    device_name : str
        Name of the device (e.g., 'A').
    ser : serial.Serial
        Serial connection object. Initialized to None.
    EU : float
        Correction factor value for converting accurate flow rate and volume values.
    """

    def __init__(self, port, device_name, EU):
        """
        Initializes the MilliGAT pump object with specified port, device name, and correction factor.

        Parameters:
        -----------
        port : str
            Serial port name (e.g., 'COM4').
        device_name : str
            Name of the device (e.g., 'A').
        EU : float
            Correction factor value for converting accurate flow rate and volume values.
        """
        self.port = port
        self.device_name = device_name
        self.ser = None
        self.EU = EU
    
    def connect(self):
        """
        Establishes a serial connection to the MilliGAT pump.
        
        Raises:
        -------
        serial.SerialException
            If the connection to the serial port fails.
        """
        try:
            self.ser = serial.Serial(self.port, baudrate=9600, parity=serial.PARITY_NONE, stopbits=serial.STOPBITS_ONE, bytesize=serial.EIGHTBITS)
        except serial.SerialException as e:
            print(f"Error opening serial port {self.port}: {str(e)}")
            self.ser = None
        
    def send_command(self, command):
        """
        Sends a command to the MilliGAT pump via the serial connection.

        Parameters:
        -----------
        command : str
            The command to be sent to the pump.

        Raises:
        -------
        serial.SerialException
            If there's an error in sending the command.
        """
        if self.ser and self.ser.is_open:
            try:
                self.ser.write((command + '\r\n').encode())
                time.sleep(0.1)  # Wait for command to be processed by the pump
            except serial.SerialException as e:
                print(f"Error in sending the command: {str(e)}")
                self.disconnect()  # Disconnect the serial connection
        else:
            print("Serial port is not open. Thus it cannot send the command")
        
    def set_flowrate_continuous(self, target_flowrate):
        """
        Sets the pump to run continuously at the specified flow rate.

        Parameters:
        -----------
        target_flowrate : float
            The target flow rate in mL/min.
        """
        eu_flowrate = target_flowrate * self.EU
        self.send_command(f"{self.device_name}SL={eu_flowrate}")
        print('Running continuously at', target_flowrate, 'mL/min')
    
    def set_volume_continuous_aspirate(self, target_volume, target_flowrate):
        """
        Sets the pump to aspirate a specific volume continuously at the specified flow rate.

        Parameters:
        -----------
        target_volume : float
            The target volume in mL.
        target_flowrate : float
            The target flow rate in mL/min.
        """
        eu_flowrate = target_flowrate * self.EU
        eu_volume = target_volume * self.EU
        self.send_command(f"{self.device_name}VM={eu_flowrate}")
        self.send_command(f"{self.device_name}MR=-{eu_volume}")
    
    def set_volume_continuous_dispense(self, target_volume, target_flowrate):
        """
        Sets the pump to dispense a specific volume continuously at the specified flow rate.

        Parameters:
        -----------
        target_volume : float
            The target volume in mL.
        target_flowrate : float
            The target flow rate in mL/min.
        """
        eu_flowrate = target_flowrate * self.EU
        eu_volume = target_volume * self.EU
        self.send_command(f"{self.device_name}VM={eu_flowrate}")
        self.send_command(f"{self.device_name}MR={eu_volume}")
    
    def stop(self):
        """
        Stops the pump.
        """
        self.send_command(f"{self.device_name}SL=0")
        
    def disconnect(self):
        """
        Closes the serial connection to the MilliGAT pump.

        Raises:
        -------
        serial.SerialException
            If there's an error in closing the serial port.
        """
        if self.ser:
            try:
                self.ser.close()
            except serial.SerialException as e:
                print(f"Error in closing the serial port {self.port}: {str(e)}")
            finally:
                self.ser = None
        else:
            print(f"Serial port {self.port} is already closed or wasn't opened.")