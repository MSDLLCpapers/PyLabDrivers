import struct
from pyModbusTCP.client import ModbusClient
import time

class WatlowF4TController:
    """
    A class to interface with the Watlow F4T temperature controller using Modbus TCP.
    
    Attributes:
        host (str): The IP address of the Modbus TCP server.
        port (int): The port for the Modbus TCP server. Defaults to 502.
        client (ModbusClient): An instance of the ModbusClient to manage the Modbus TCP connection.
    """
    
    def __init__(self, host, port=502):
        """
        Initialize the Watlow F4T controller with the specified IP and port.
        
        Args:
            host (str): The IP address of the Modbus TCP server.
            port (int): The port for the Modbus TCP server. Defaults to 502.
        """
        self.host = host
        self.port = port
        self.client = ModbusClient(host=self.host, port=self.port)
    
    def connect(self):
        """
        Connect to the Modbus TCP server.
        
        Raises:
            ConnectionError: If unable to connect to the Modbus server.
        """
        try:
            if not self.client.open():
                raise ConnectionError("Failed to connect to the Modbus server.")
        except Exception as e:
            print(f"Connection error: {e}")
            raise
    
    def disconnect(self):
        """
        Disconnect from the Modbus TCP server.
        """
        self.client.close()
    
    def combine_and_convert_to_float(self, value1, value2):
        """
        Combines two 16-bit values into a 32-bit float.
        
        Args:
            value1 (int): The first 16-bit register value.
            value2 (int): The second 16-bit register value.
        
        Returns:
            float: The combined 32-bit floating-point value.
        
        Raises:
            ValueError: If there is an error in the conversion process.
        """
        try:
            combined_int = (value2 << 16) | value1
            combined_bytes = struct.pack('<I', combined_int)
            float_value = struct.unpack('<f', combined_bytes)[0]
            return float_value
        except Exception as e:
            print(f"Error in converting values: {e}")
            raise ValueError("Error in converting values.")
    
    def celsius_to_fahrenheit(self, celsius):
        """
        Convert temperature from Celsius to Fahrenheit.
        
        Args:
            celsius (float): Temperature in Celsius.
        
        Returns:
            float: Temperature in Fahrenheit.
        """
        return celsius * 9.0 / 5.0 + 32.0
    
    def fahrenheit_to_celsius(self, fahrenheit):
        """
        Convert temperature from Fahrenheit to Celsius.
        
        Args:
            fahrenheit (float): Temperature in Fahrenheit.
        
        Returns:
            float: Temperature in Celsius.
        """
        return (fahrenheit - 32.0) * 5.0 / 9.0

    def float_to_two_16bit_registers(self, float_value):
        """
        Converts a 32-bit float value into two 16-bit integer registers.
        
        Args:
            float_value (float): The 32-bit floating-point value.
        
        Returns:
            tuple: A tuple with two 16-bit integer values.
        
        Raises:
            ValueError: If there is an error in the conversion process.
        """
        try:
            float_bytes = struct.pack('<f', float_value)
            combined_int = struct.unpack('<I', float_bytes)[0]
            reg1 = combined_int & 0xFFFF
            reg2 = (combined_int >> 16) & 0xFFFF
            return reg1, reg2
        except Exception as e:
            print(f"Error converting float to 16-bit registers: {e}")
            raise ValueError("Error converting float to 16-bit registers.")

    def write_temperature_setpoint(self, loop, celsius_setpoint):
        """
        Set the temperature setpoint for the specified control loop.
        
        Args:
            loop (int): The control loop number (1 to 4).
            celsius_setpoint (float): The desired setpoint temperature in Celsius.
        
        Raises:
            ValueError: If the control loop number is invalid or if there is an error writing the setpoint.
        """
        loop_address_map = {
            1: 2782,
            2: 2942,
            3: 3102,
            4: 3262
        }
        
        if loop not in loop_address_map:
            raise ValueError("Invalid control loop. Must be between 1 and 4.")
        
        fahrenheit_setpoint = self.celsius_to_fahrenheit(celsius_setpoint)
        reg1, reg2 = self.float_to_two_16bit_registers(fahrenheit_setpoint)
        
        try:
            write_success = self.client.write_multiple_registers(loop_address_map[loop], [reg1, reg2])
            if not write_success:
                raise ValueError(f"Failed to write temperature setpoint for control loop {loop}.")
        except Exception as e:
            print(f"Error writing temperature setpoint for control loop {loop}: {e}")
            raise

    def read_temperature_setpoint(self, loop):
        """
        Read the temperature setpoint for the specified control loop.
        
        Args:
            loop (int): The control loop number (1 to 4).
        
        Returns:
            float: The setpoint temperature in Celsius.
        
        Raises:
            ValueError: If the control loop number is invalid or if there is an error reading the setpoint.
        """
        loop_address_map = {
            1: 2782,
            2: 2942,
            3: 3102,
            4: 3262
        }
        
        if loop not in loop_address_map:
            raise ValueError("Invalid control loop. Must be between 1 and 4.")
        
        try:
            regs = self.client.read_holding_registers(loop_address_map[loop], 2)
            if regs:
                fahrenheit_setpoint = self.combine_and_convert_to_float(regs[0], regs[1])
                return self.fahrenheit_to_celsius(fahrenheit_setpoint)
            else:
                raise ValueError(f"Failed to read temperature setpoint for control loop {loop}.")
        except Exception as e:
            print(f"Error reading temperature setpoint for control loop {loop}: {e}")
            raise
            
    def read_actual_temperature(self, loop):
        """
        Read the actual temperature for the specified control loop.
        
        Args:
            loop (int): The control loop number (1 to 4).
        
        Returns:
            float: The actual temperature in Celsius.
        
        Raises:
            ValueError: If the control loop number is invalid or if there is an error reading the temperature.
        """
        loop_address_map = {
            1: 2820,
            2: 2980,
            3: 3140,
            4: 3300
        }
        
        if loop not in loop_address_map:
            raise ValueError("Invalid control loop. Must be between 1 and 4.")
        
        try:
            regs = self.client.read_holding_registers(loop_address_map[loop], 2)
            if regs:
                actual_temperature = self.combine_and_convert_to_float(regs[0], regs[1])
                return self.fahrenheit_to_celsius(actual_temperature)
            else:
                raise ValueError(f"Failed to read actual temperature for control loop {loop}.")
        except Exception as e:
            print(f"Error reading actual temperature for control loop {loop}: {e}")
            raise