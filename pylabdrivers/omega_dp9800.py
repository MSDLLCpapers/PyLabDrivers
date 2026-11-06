import serial
import time
from typing import Dict, Any
from datetime import datetime

class DP9800:
    """Class to interface with Omega DP9800 Temperature Monitor"""
   
    # Communication control characters
    # For temperature reading, we use the raw byte command [EOT, 'T', ENQ]
    EOT = 4 # End of Transmission (as integer)
    ENQ = 5 # Enquiry (as integer)
    # For other commands we use character framing:
    STX = chr(2) # Start of Text
    ETX = chr(3) # End of Text
    ACK = chr(6) # Acknowledgement
    NAK = chr(21) # Negative Acknowledgement
   
    def __init__(self, port: str, baudrate: int = 38400, timeout: float = 2.0):
        """
        Initialize DP9800 connection.
        
        Args:
            port: Serial port (e.g., 'COM6')
            baudrate: Communication speed (default: 38400)
            timeout: Serial timeout in seconds
        """
        self.port = port
        self.baudrate = baudrate
        self.timeout = timeout
        self.serial = None
       
    def connect(self) -> None:
        """Establish serial connection."""
        try:
            self.serial = serial.Serial(
                port=self.port,
                baudrate=self.baudrate,
                parity=serial.PARITY_NONE,
                bytesize=serial.EIGHTBITS,
                stopbits=serial.STOPBITS_ONE,
                timeout=self.timeout
            )
        except serial.SerialException as e:
            raise ConnectionError(f"Failed to connect to DP9800: {e}")
       
    def disconnect(self) -> None:
        """Close serial connection."""
        if self.serial and self.serial.is_open:
            self.serial.close()
       
    def _send_command(self, command: str, data: str = "") -> str:
        """
        Send a command (for non-temperature requests) with framing and receive response.
        
        The message is built using STX, ETX and includes a Block Check Character (BCC).
        """
        if data:
            msg = f"{self.STX}{command}{data}{self.ETX}"
        else:
            msg = f"{command}"
        bcc = self._calculate_bcc(msg)
        # For these commands, prepend EOT (converted to character) and append BCC
        full_msg = f"{chr(self.EOT)}{msg}{bcc}"
       
        print(f"Sending: {repr(full_msg)}") # Debug: show the exact command
        self.serial.write(full_msg.encode())
        time.sleep(0.5) # Allow time for device response
       
        response = self.serial.read(100).decode(errors='replace')
        print(f"Raw response: {repr(response)}") # Debug: show the raw response
        return response
       
    def _calculate_bcc(self, message: str) -> str:
        """Calculate the Block Check Character (BCC) as XOR of all message characters."""
        bcc = 0
        for char in message:
            bcc ^= ord(char)
        return chr(bcc)
       
    def read_temperature(self, channel: int) -> float:
        """
        Read temperature from a specific channel (1-8) using the raw byte command.
    
        This method sends the byte sequence [EOT, 'T', ENQ] to the device.
        The device replies with a line of text containing header tokens followed
        by the eight temperature values. The method then splits the response on spaces
        and extracts the reading corresponding to the requested channel.
    
        Args:
            channel: Channel number (1-8)
    
        Returns:
            Temperature as a float.
    
        Raises:
            ValueError: If the channel is out of range or the response format is unexpected.
        """
        if not 1 <= channel <= 8:
            raise ValueError("Channel must be between 1 and 8")
    
        # Build and send the raw command: [EOT, 'T', ENQ]
        command = bytearray([self.EOT, ord('T'), self.ENQ])
        self.serial.write(command)
    
        # Read the response line from the device
        response = self.serial.readline().decode('utf-8').strip()
        # print(f"Raw temperature response: {response}") # Debug output
    
        # Split the response into tokens (filtering out empty strings)
        tokens = [token for token in response.split(" ") if token]
        # print(f"Response tokens: {tokens}") # Debug: show tokens
    
        # Expecting at least 10 tokens: tokens[0] and tokens[1] are headers,
        # tokens[2] to tokens[9] are the temperature readings for channels 1-8.
        if len(tokens) < 10:
            raise ValueError(f"Unexpected response format: {response}")
    
        try:
            # Strip out non-numeric characters from the temperature token
            temp_str = ''.join(filter(lambda x: x.isdigit() or x == '.' or x == '-', tokens[channel + 1]))
            return float(temp_str)
        except Exception as e:
            raise ValueError(f"Error parsing temperature for channel {channel}: {e}") from e
        
    def read_all_temperatures(self) -> list[float]:
        """
        Read temperatures from all 8 channels in a single command.

        Returns:
            List of 8 temperature values as floats.

        Raises:
            ValueError: If the response format is unexpected.
        """
        # Send the raw command: [EOT, 'T', ENQ]
        command = bytearray([self.EOT, ord('T'), self.ENQ])
        self.serial.write(command)

        # Read the response line from the device
        response = self.serial.readline().decode('utf-8').strip()
        # print(f"Raw temperature response: {response}")  # Debug output

        # Split the response into tokens (filtering out empty strings)
        tokens = [token for token in response.split(" ") if token]
        # print(f"Response tokens: {tokens}")  # Debug: show tokens

        # Expecting at least 10 tokens: tokens[0] and tokens[1] are headers,
        # tokens[2] to tokens[9] are the temperature readings for channels 1-8.
        if len(tokens) < 10:
            raise ValueError(f"Unexpected response format: {response}")

        try:
            # Extract temperatures for channels 1-8 (tokens[2] to tokens[9])
            temperatures = []
            for i in range(2, 10):
                temp_str = ''.join(filter(lambda x: x.isdigit() or x == '.' or x == '-', tokens[i]))
                temperatures.append(float(temp_str))
            return temperatures
        except Exception as e:
            raise ValueError(f"Error parsing temperatures: {e}") from e

       
    def set_channel_parameters(self, channel: int, thermocouple_type: str,
                               slope: float, intercept: float) -> bool:
        """
        Set channel parameters.
        
        Args:
            channel: Channel number (0-8)
            thermocouple_type: One of 'J', 'K', 'T', 'E', 'N', 'R', 'S', 'B', 'PT100'
            slope: Slope value (float)
            intercept: Intercept value (float)
        
        Returns:
            True if the device acknowledges the command.
        """
        if not 0 <= channel <= 8:
            raise ValueError("Channel must be between 0 and 8")
       
        type_map = {
            'J': '00', 'K': '01', 'T': '02', 'E': '03',
            'N': '04', 'R': '05', 'S': '06', 'B': '07',
            'PT100': '00'
        }
       
        if thermocouple_type not in type_map:
            raise ValueError("Invalid thermocouple type")
       
        tt = type_map[thermocouple_type]
        mmmmmmm = f"{slope:07.4f}"
        ccccccc = f"{intercept:07.4f}"
        data = f"{tt} {mmmmmmm} {ccccccc}"
       
        response = self._send_command(str(channel), data)
        return response.strip() == self.ACK
       
    def get_system_parameters(self) -> Dict[str, Any]:
        """
        Read system parameters.
        
        Returns a dictionary containing the system parameters.
        """
        response = self._send_command("S", chr(self.ENQ))
       
        if not response.startswith(self.STX + "S") or not response.endswith(self.ETX):
            raise ValueError("Invalid response format")
       
        parts = response[2:-2].split()
        if len(parts) < 7:
            raise ValueError("Incomplete system parameters")
       
        dt = parts[1]
        ff = parts[2]
       
        return {
            "date": dt[:6],
            "time": dt[6:],
            "flags": {
                "temp_unit": "F" if int(ff, 16) & 0x01 else "C",
                "audible": bool(int(ff, 16) & 0x02),
                "autoscan": bool(int(ff, 16) & 0x04),
                "logging": bool(int(ff, 16) & 0x10),
                "instrument_type": "PT" if int(ff, 16) & 0x80 else "TC"
            },
            "autoscan_delay": int(parts[3], 16),
            "max_log_count": int(parts[4], 16),
            "log_interval": int(parts[5], 16),
            "firmware_version": parts[6],
            "log_pointer": int(parts[7], 16)
        }
       
    def set_system_parameters(self, temp_unit: str = "C", instrument_type: str = "TC",
                              audible: bool = False, autoscan: bool = False,
                              logging: bool = False, autoscan_delay: int = 2,
                              log_interval: int = 5) -> bool:
        """
        Set system parameters including temperature unit and instrument type.
        
        Args:
            temp_unit: 'C' or 'F'
            instrument_type: 'TC' or 'PT'
            audible: Enable audible signal if True
            autoscan: Enable autoscan if True
            logging: Enable logging if True
            autoscan_delay: Autoscan delay (0-255)
            log_interval: Logging interval (0-65535)
        
        Returns:
            True if the device acknowledges the command.
        """
        if temp_unit not in ["C", "F"]:
            raise ValueError("Temperature unit must be 'C' or 'F'")
        if instrument_type not in ["TC", "PT"]:
            raise ValueError("Instrument type must be 'TC' or 'PT'")
        if not 0 <= autoscan_delay <= 255:
            raise ValueError("Autoscan delay must be 0-255")
        if not 0 <= log_interval <= 65535:
            raise ValueError("Log interval must be 0-65535")
 
        now = datetime.now()
        yymmdd = now.strftime("%y%m%d")
        hhmmss = now.strftime("%H%M%S")
 
        flags = 0
        if temp_unit == "F":
            flags |= 0x01
        if audible:
            flags |= 0x02
        if autoscan:
            flags |= 0x04
        if logging:
            flags |= 0x10
        if instrument_type == "PT":
            flags |= 0x80
 
        ff = f"{flags:02X}"
        aa = f"{autoscan_delay:02X}"
        iiii = f"{log_interval:04X}"
        data = f"{yymmdd}{hhmmss}{ff}{aa}{iiii}"
       
        response = self._send_command("S", data)
        return response.strip() == self.ACK
       
    def __del__(self):
        """Cleanup on object destruction."""
        self.disconnect()

