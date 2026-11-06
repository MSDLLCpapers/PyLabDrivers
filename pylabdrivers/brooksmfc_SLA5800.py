import serial
import struct
import time
from six import b, indexbytes

class BrooksError(Exception):
    """Custom exception class for Brooks MFC errors."""
    pass

class BrooksMFC:
    """
    Class to control a Brooks SLA5800 series mass flow controller (MFC) using the s-protocol.

    Attributes:
        tag (str): 8-digit tag number of the MFC.
        port (str): The serial port to connect to (default is '/dev/ttyUSB0').
        baudrate (int): The baud rate for serial communication (default is 19200).
        ser (serial.Serial): The serial connection object.
        long_address (str): The long address of the device derived from the tag.
    """

    def __init__(self, tag, port, baudrate=19200):
        """
        Initializes the Brooks MFC instance with the specified parameters.

        Parameters:
            tag (str): 8-digit tag number of the MFC.
            port (str): The serial port to connect to (default is '/dev/ttyUSB0').
            baudrate (int): The baud rate for serial communication (default is 19200).

        Raises:
            BrooksError: If the tag is not an 8-character string.
        """
        if len(tag) != 8 or not tag.isalnum():
            raise BrooksError("Tag must be an 8-character alphanumeric string.")
        self.tag = tag
        self.port = port
        self.baudrate = baudrate
        self.ser = None
        self.long_address = None

    def connect(self):
        """
        Establishes a serial connection to the Brooks MFC and initializes the long address.

        Raises:
            BrooksError: If the serial port cannot be opened or device ID retrieval fails.
        """
        try:
            self.ser = serial.Serial(
                self.port, 
                baudrate=self.baudrate, 
                parity=serial.PARITY_ODD, 
                bytesize=serial.EIGHTBITS, 
                stopbits=serial.STOPBITS_ONE, 
                timeout=1
            )
            device_id = self._comm('8280000000000b06' + self._pack(self.tag[-8:]))
            if device_id == 'Error':
                raise BrooksError("Failed to retrieve device ID during connection.")
            manufacturer_code = device_id[6:8]
            device_type = device_id[8:10]
            self.long_address = manufacturer_code + device_type + device_id[-6:]
        except serial.SerialException as e:
            raise BrooksError(f"Error opening serial port {self.port}: {str(e)}")

    def disconnect(self):
        """
        Closes the serial connection to the Brooks MFC if it is open.

        Raises:
            BrooksError: If an error occurs while closing the serial port.
        """
        if self.ser and self.ser.is_open:
            try:
                self.ser.close()
            except serial.SerialException as e:
                raise BrooksError(f"Error closing serial port {self.port}: {str(e)}")
            finally:
                self.ser = None
        else:
            print(f"Serial port {self.port} is already closed or wasn't opened.")

    def _pack(self, input_string):
        """
        Converts a string to packed-ASCII (6-bit ASCII) format as per SLA document section 3-4-8-5.

        Parameters:
            input_string (str): The 8-character alphanumeric string to pack.

        Returns:
            str: The packed ASCII text in hex format.
        """
        binary = ''
        for char in input_string:
            binary += bin(ord(char) % 64)[2:].zfill(6)
        result = ''
        for i in range(6):
            result += hex(int(binary[i * 8:i * 8 + 8], 2))[2:].zfill(2)
        return result

    def _crc(self, command):
        """
        Calculates the CRC value of a command as per SLA document section 3-4-8-6.

        Parameters:
            command (str): The command string to calculate CRC for.

        Returns:
            str: The CRC value in hex format.
        """
        i = 0
        while command[i:i + 2] == 'FF':
            i += 2
        command = command[i:]
        result = 0
        for i in range(0, len(command) // 2):
            byte = int(command[i * 2:i * 2 + 2], 16)
            result ^= byte
        return hex(result)[2:].zfill(2)

    def _ieee_pack(self, value):
        """
        Packs a float value into IEEE 754 format.

        Parameters:
            value (float): The value to pack.

        Returns:
            str: The IEEE 754 packed value in hex format.
        """
        ieee = struct.pack('>f', value)
        return ''.join(hex(byte)[2:].zfill(2) for byte in ieee)

    def _ieee_unpack(self, ieee_str):
        """
        Unpacks an IEEE 754 hex string into a float value.

        Parameters:
            ieee_str (str): The IEEE 754 hex string to unpack.

        Returns:
            float: The unpacked float value.
        """
        if len(ieee_str) < 8:
            ieee_str += '0' * (8 - len(ieee_str))
        ieee = bytes.fromhex(ieee_str)
        return struct.unpack('>f', ieee)[0]

    def _get_bytes(self, n, data, nb=1):
        """
        Extracts a specified number of bytes from a data string.

        Parameters:
            n (int): Starting byte index.
            data (str): The data string to extract from.
            nb (int): Number of bytes to extract (default is 1).

        Returns:
            str: The extracted bytes.
        """
        return data[2 * n:2 * n + 2 * nb]

    def _comm(self, command):
        """
        Sends a command to the MFC and reads the response.

        Parameters:
            command (str): The command to send.

        Returns:
            str: The response from the MFC.

        Raises:
            BrooksError: If communication fails after retries.
        """
        if not self.ser or not self.ser.is_open:
            raise BrooksError("Serial port is not open. Cannot send command.")
        
        crc = self._crc(command)
        final_com = 'FFFFFFFF' + command + crc
        bin_comm = b(''.join(chr(int(final_com[i * 2:i * 2 + 2], 16)) for i in range(len(final_com) // 2)) + chr(0))

        error_count = 0
        max_retries = 10
        while error_count < max_retries:
            try:
                self.ser.write(bin_comm)
                time.sleep(0.2)
                response = self.ser.read(self.ser.in_waiting or 1000)
                st = ''.join(hex(indexbytes(response, i))[2:].zfill(2) for i in range(len(response)) if hex(indexbytes(response, i))[2:].upper() != 'FF')
                byte_count = int(st[14:16], 16)
                return st[16:16 + 2 * byte_count]
            except (serial.SerialException, ValueError) as e:
                error_count += 1
                if error_count == max_retries:
                    self.disconnect()
                    raise BrooksError(f"Communication failed after {max_retries} retries: {str(e)}")
        return 'Error'

    def _comm2(self, cmd):
        """
        Sends a command with long address and splits response into status and data.

        Parameters:
            cmd (str): The command to send without delimiter or long address.

        Returns:
            tuple: (status, data) from the response.
        """
        response = self._comm('82' + self.long_address + cmd)
        return response[:4], response[4:]

    def read_flow(self):
        """
        Reads the primary variable (flow rate) in mL/min as per SLA document command #1.

        Returns:
            float: The flow rate in mL/min.

        Raises:
            BrooksError: If flow reading fails.
        """
        try:
            status, data = self._comm2('0100')
            unit_code = int(self._get_bytes(0, data, 1), 16)
            flow = self._ieee_unpack(self._get_bytes(1, data, 4))
            if unit_code != 171:  # Expected unit code for mL/min
                raise BrooksError(f"Unexpected flow unit code: {unit_code}, expected 171 (mL/min)")
            return flow
        except (ValueError, IndexError) as e:
            self.disconnect()
            raise BrooksError(f"Error reading flow rate: {str(e)}")

    def set_flow(self, flowrate, unit_code=57):
        """
        Sets the flow setpoint in specified units as per SLA document command #236.

        Parameters:
            flowrate (float): The setpoint value.
            unit_code (int): Unit code (57 for percent, 250 for flow units, default is 250).

        Returns:
            tuple: (setpoint, selected_unit_code).

        Raises:
            BrooksError: If setting the flow fails.
        """
        try:
            ieee_flowrate = self._ieee_pack(flowrate)
            status, data = self._comm2('ec05' + hex(unit_code)[2:].zfill(2) + ieee_flowrate)
            select_unit = int(self._get_bytes(5, data, 1), 16)
            setpoint = self._ieee_unpack(self._get_bytes(6, data, 4))
            return setpoint, select_unit
        except (ValueError, IndexError) as e:
            self.disconnect()
            raise BrooksError(f"Error setting flow rate: {str(e)}")

    def read_flow_range(self, select_code=1):
        """
        Reads the flow range and unit code as per SLA document command #151.

        Parameters:
            select_code (int): Gas selection code (1-6, default is 1).

        Returns:
            tuple: (flow_range, unit_code).

        Raises:
            BrooksError: If reading the flow range fails.
        """
        try:
            byte0 = hex(select_code)[2:].zfill(2)
            status, data = self._comm2('97' + byte0 + '01')
            unit_code = int(self._get_bytes(16, data, 1), 16)
            flow_range = self._ieee_unpack(self._get_bytes(17, data, 4))
            return flow_range, unit_code
        except (ValueError, IndexError) as e:
            self.disconnect()
            raise BrooksError(f"Error reading flow range: {str(e)}")

    def read_setpoint(self):
        """
        Reads the current setpoint in percent and selected units as per SLA document command #235.

        Returns:
            tuple: (setpoint, selected_unit_code).

        Raises:
            BrooksError: If reading the setpoint fails.
        """
        try:
            status, data = self._comm2('eb00')
            select_unit = int(self._get_bytes(5, data, 1), 16)
            setpoint = self._ieee_unpack(self._get_bytes(6, data, 4))
            return setpoint, select_unit
        except (ValueError, IndexError) as e:
            self.disconnect()
            raise BrooksError(f"Error reading setpoint: {str(e)}")


