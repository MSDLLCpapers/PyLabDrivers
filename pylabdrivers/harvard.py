import serial 
import time
import re

class HarvardError(Exception):
    """Custom exception class for Harvard pump errors."""
    pass

class HarvardSyringePump:
    """
    A class for controlling a Harvard PHD Ultra Syringe Pump via RS-232 or USB using the pySerial library.
    
    Attributes:
        serial.Serial: The serial connection to the pump.
    """
    def __init__(self, port, address=0):
        """
        Initializes the HarvardSyringePump object.
        
        Args:
            port (str): The serial port connected to the pump (e.g., 'COM3').
            address (int, optional): The address of the pump. Default is 0.
        """
        self.port = port
        self.address = '{0:02.0f}'.format(address)
        self.ser = None
    
    def connect(self):
        """
        Initializes the syringe pump object with a serial connection.
        
        Raises:
            HarvardError: If there is an error opening the serial port.
        """
        try:
            self.ser = serial.Serial(self.port, baudrate=9600, bytesize=8, parity='N', stopbits=1, timeout=1)
            print("Connection successful")
        except serial.SerialException as e:
            raise HarvardError(f"Error opening serial port {self.port}: {str(e)}")
            self.ser = None
    
    def send_command(self, command):
        """
        Sends a command to the syringe pump and reads the response.
        
        Args:
            command (str): The command string to be sent to the pump.
        
        Raises:
            HarvardError: If there is an error while sending the command or if there is a timeout.
        """
        if self.ser and self.ser.is_open:
            try:
                self.ser.write((self.address + command + '\r\n').encode())
                time.sleep(0.1)  # Adding a brief pause to ensure the command is processed properly
            except serial.SerialTimeoutException:
                self.disconnect()
                raise HarvardError("Timeout occurred while sending command to the device. Connection closed.")
            except serial.SerialException as e:
                self.disconnect()
                raise HarvardError(f"Error while sending command to the device: {str(e)}. Connection closed.")
        else:
            print("Serial port is not open. Thus, it cannot send the command")
            self.disconnect()
    
    def set_polling_mode(self, mode):
        """
        Sets the polling mode state of the pump.
        
        Args:
            mode (str): Polling mode to set ('on', 'off', or 'remote').
        """
        self.send_command(f'poll {mode}')
    
    def get_polling_mode(self):
        """
        Displays the current polling mode state of the pump.
        
        Returns:
            str: The current polling mode state.
        """
        self.send_command('poll')
        response = self.ser.read(25).decode().strip()
        response_after_colon = response.split(":", 1)[-1].strip()
        match = re.search(r"\d+\.\d+", response_after_colon)
        if match:
            return float(match.group())
        else:
            return response 
    
    def run_infuse(self):
        """
        Runs the pump in the infuse direction.
        """
        self.send_command('irun')
    
    def run_withdraw(self):
        """
        Runs the pump in the opposite (withdraw) direction.
        """
        self.send_command('rrun')
    
    def stop_pump(self):
        """
        Stops the pump.
        """
        self.send_command('stop')
    
    def get_current_rate(self):
        """
        Displays the current rate at which the motor is running.
        
        Returns:
            float: The current motor rate.
        """
        self.send_command('crate')
        response = self.ser.read(30).decode().strip()
        response_after_colon = response.split(":", 1)[-1].strip()
        match = re.search(r"\d+", response_after_colon)
        if match:
            return float(match.group())
        else:
            return response
    
    def set_syringe_diameter(self, diameter):
        """
        Sets the syringe diameter in mm.
        
        Args:
            diameter (float): The diameter of the syringe in millimeters.
        """
        self.send_command(f'diameter {diameter}')
    
    def get_syringe_diameter(self):
        """
        Displays the syringe diameter in mm.
        
        Returns:
            float: The syringe diameter.
        """
        self.send_command('diameter')
        response = self.ser.read(25).decode().strip()
        response_after_colon = response.split(":", 1)[-1].strip()
        match = re.search(r"\d+\.\d+", response_after_colon)
        if match:
            return float(match.group())
        else:
            return response 
    
    def set_infusion_rates_ramping(self, start_rate, start_units, end_rate, end_units, ramp_time):
        """
        Sets the infusion rates with ramping.
        
        Args:
            start_rate (float): Start rate for ramping.
            start_units (str): Units for start rate.
            end_rate (float): End rate for ramping.
            end_units (str): Units for end rate.
            ramp_time (float): Time for ramping.
        """
        self.send_command(f'iramp {start_rate} {start_units} {end_rate} {end_units} {ramp_time}')
    
    def get_infusion_rates_ramping(self):
        """
        Gets the current infusion rates with ramping.
        
        Returns:
            float: The infusion rates ramping.
        """
        self.send_command('iramp')
        response = self.ser.read(25).decode().strip()
        response_after_colon = response.split(":", 1)[-1].strip()
        match = re.search(r"\d+\.\d+", response_after_colon)
        if match:
            return float(match.group())
        else:
            return response
    
    def set_infusion_rate(self, rate, units):
        """
        Sets the infusion rate.
        
        Args:
            rate (float): The infusion rate.
            units (str): The units for the infusion rate.
        """
        self.send_command(f'irate {rate} {units}')
    
    def get_infusion_rate(self):
        """
        Gets the current infusion rate.
        
        Returns:
            float: The infusion rate.
        """
        self.send_command('irate')
        response = self.ser.read(25).decode().strip()
        response_after_colon = response.split(":", 1)[-1].strip()
        match = re.search(r"\d+\.\d+", response_after_colon)
        if match:
            return float(match.group())
        else:
            return response
    
    def set_withdraw_rates_ramping(self, start_rate, start_units, end_rate, end_units, ramp_time):
        """
        Sets the withdraw rates with ramping.
        
        Args:
            start_rate (float): Start rate for ramping.
            start_units (str): Units for start rate.
            end_rate (float): End rate for ramping.
            end_units (str): Units for end rate.
            ramp_time (float): Time for ramping.
        """
        self.send_command(f'wramp {start_rate} {start_units} {end_rate} {end_units} {ramp_time}')
    
    def get_withdraw_rates_ramping(self):
        """
        Gets the current withdraw rates with ramping.
        
        Returns:
            float: The withdraw rates ramping.
        """
        self.send_command('wramp')
        response = self.ser.read(25).decode().strip()
        response_after_colon = response.split(":", 1)[-1].strip()
        match = re.search(r"\d+\.\d+", response_after_colon)
        if match:
            return float(match.group())
        else:
            return response
    
    def set_withdraw_rate(self, rate, units):
        """
        Sets the withdraw rate.
        
        Args:
            rate (float): The withdraw rate.
            units (str): The units for the withdraw rate.
        """
        self.send_command(f'wrate {rate} {units}')
    
    def get_withdraw_rate(self):
        """
        Gets the current withdraw rate.
        
        Returns:
            float: The withdraw rate.
        """
        self.send_command('wrate')
        response = self.ser.read(25).decode().strip()
        response_after_colon = response.split(":", 1)[-1].strip()
        match = re.search(r"\d+\.\d+", response_after_colon)
        if match:
            return float(match.group())
        else:
            return response
    
    def clear_infused_volume(self):
        """Clears the infused volume."""
        self.send_command('civolume')
    
    def clear_target_volume(self):
        """Clears the target volume."""
        self.send_command('ctvolume')
    
    def clear_volumes(self):
        """Clears all volumes."""
        self.send_command('cvolume')
    
    def clear_withdrawn_volume(self):
        """Clears the withdrawn volume."""
        self.send_command('cwvolume')
    
    def get_infused_volume(self):
        """
        Gets the infused volume.
        
        Returns:
            float: The infused volume.
        """
        self.send_command('ivolume')
        response = self.ser.read(25).decode().strip()
        response_after_colon = response.split(":", 1)[-1].strip()
        match = re.search(r"\d+\.\d+", response_after_colon)
        if match:
            return float(match.group())
        else:
            return response
    
    def set_syringe_volume(self, volume, units):
        """
        Sets the syringe volume.
        
        Args:
            volume (float): The syringe volume.
            units (str): The units of the syringe volume.
        """
        self.send_command(f'svolume {volume} {units}')
    
    def get_syringe_volume(self):
        """
        Gets the current syringe volume.
        
        Returns:
            float: The syringe volume.
        """
        self.send_command('svolume')
        response = self.ser.read(25).decode().strip()
        response_after_colon = response.split(":", 1)[-1].strip()
        match = re.search(r"\d+\.\d+", response_after_colon)
        if match:
            return float(match.group())
        else:
            return response
    
    def set_target_volume(self, volume, units):
        """
        Sets the target volume.
        
        Args:
            volume (float): The target volume.
            units (str): The units of the target volume.
        """
        self.send_command(f'tvolume {volume} {units}')
    
    def get_target_volume(self):
        """
        Gets the current target volume.
        
        Returns:
            float: The target volume.
        """
        self.send_command('tvolume')
        response = self.ser.read(25).decode().strip()
        response_after_colon = response.split(":", 1)[-1].strip()
        match = re.search(r"\d+\.\d+", response_after_colon)
        if match:
            return float(match.group())
        else:
            return response
    
    def get_withdrawn_volume(self):
        """
        Gets the withdrawn volume.
        
        Returns:
            float: The withdrawn volume.
        """
        self.send_command('wvolume')
        response = self.ser.read(25).decode().strip()
        response_after_colon = response.split(":", 1)[-1].strip()
        match = re.search(r"\d+\.\d+", response_after_colon)
        if match:
            return float(match.group())
        else:
            return response
    
    def clear_infused_time(self):
        """Clears the infused time."""
        self.send_command('citime')
    
    def clear_times(self):
        """Clears all times."""
        self.send_command('ctime')
    
    def clear_target_time(self):
        """Clears the target time."""
        self.send_command('cttime')
    
    def clear_withdrawn_time(self):
        """Clears the withdrawn time."""
        self.send_command('cwtime')
    
    def get_infused_time(self):
        """
        Gets the infused time.
        
        Returns:
            float: The infused time.
        """
        self.send_command('itime')
        response = self.ser.read(25).decode().strip()
        response_after_colon = response.split(":", 1)[-1].strip()
        match = re.search(r"\d+\.\d+", response_after_colon)
        if match:
            return float(match.group())
        else:
            return response
    
    def set_target_time(self, target_time):
        """
        Sets the target time.
        
        Args:
            target_time (float): The target time.
        """
        self.send_command(f'ttime {target_time}')
    
    def get_target_time(self):
        """
        Gets the target time.
        
        Returns:
            float: The target time.
        """
        self.send_command('ttime')
        response = self.ser.read(25).decode().strip()
        response_after_colon = response.split(":", 1)[-1].strip()
        match = re.search(r"\d+\.\d+", response_after_colon)
        if match:
            return float(match.group())
        else:
            return response
    
    def get_withdrawn_time(self):
        """
        Gets the withdrawn time.
        
        Returns:
            float: The withdrawn time.
        """
        self.send_command('wtime')
        response = self.ser.read(25).decode().strip()
        response_after_colon = response.split(":", 1)[-1].strip()
        match = re.search(r"\d+\.\d+", response_after_colon)
        if match:
            return float(match.group())
        else:
            return response
    
    def check_status(self):
        """
        Checks the status of the pump to determine if it is infusing, withdrawing, idle, running, has hit limits, or is stalled.
        
        Returns:
            str: The status of the pump with detailed information.
        """
        self.send_command('status')
        response = self.ser.read(25).decode().strip()
        response_after_colon = response.split(":", 1)[-1].strip()
        match = re.search(r"\d+\.\d+", response_after_colon)
        if match:
            return float(match.group())
        else:
            return response
    
    def disconnect(self):
        """
        Closes the serial connection to the pump.
        
        Raises:
            HarvardError: If there is an error closing the serial port.
        """
        if self.ser and self.ser.is_open:
            try:
                self.ser.close()
            except serial.SerialException as e:
                raise HarvardError(f"Error in closing serial port {self.port}: {str(e)}")
            finally:
                self.ser = None
        else:
            print(f"Serial port {self.port} is already closed or wasn't opened.")