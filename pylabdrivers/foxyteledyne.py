import time
from typing import Optional
import serial


class FoxyError(Exception):
    """Custom exception class for Foxy R1/R2 fraction collector errors."""
    pass


class FoxyFractionCollector:
    """
    Driver for Teledyne Foxy R1 and Foxy R2 fraction collectors
    using the RS-232 serial command protocol.

    This driver sends ASCII commands terminated by carriage return (CR),
    and parses single-line responses as described in the Foxy R1/R2
    user manual (Serial Command Control section).

    Typical usage:
        foxy = FoxyFractionCollector(port="COM3", baudrate=9600, model="R2")
        foxy.connect()
        foxy.remote_mode()
        foxy.home()
        foxy.set_rack_type(rack=1, rack_type=1)  # 12/13 mm tubes
        foxy.set_rack(1)
        foxy.goto_tube(1)
        foxy.run()
        ...
        foxy.stop()
        foxy.local_mode()
        foxy.disconnect()
    """

    # Mapping for rack type codes, for reference.
    # These are not strictly required by the protocol but useful as documentation.
    RACK_TYPES = {
        0: "None",
        1: "12/13 mm tubes",
        2: "16 mm tubes",
        3: "18 mm tubes",
        4: "17 mm vials",
        5: "25/28 mm vials",
        6: "1.5 mL microcentrifuge tubes",
        7: "36 funnel prep. rack",
        8: "Bottles",
        9: "Single beaker",
        10: "Microplates, 96 well × 2",
        11: "Microplates, 96 well × 6",
        12: "26 funnel prep. rack",
    }

    def __init__(
        self,
        port: str,
        baudrate: int = 9600,
        timeout: float = 1.0,
        model: Optional[str] = None,
    ):
        """
        Initialize the Foxy fraction collector driver.

        Parameters
        ----------
        port : str
            Serial port name (e.g., "COM3" on Windows or "/dev/ttyUSB0" on Linux).
        baudrate : int, optional
            Serial baud rate. Must match the instrument setting.
            Typical values: 9600, 19200, 38400, 115200. Default is 9600.
        timeout : float, optional
            Read timeout in seconds for serial responses. Default is 1.0.
        model : str, optional
            "R1" or "R2", or None if unknown. Used to validate rack-related commands.
        """
        self.port = port
        self.baudrate = baudrate
        self.timeout = timeout
        self.model = model.upper() if model else None
        self.ser: Optional[serial.Serial] = None

    # -------------------------------------------------------------------------
    # Connection management
    # -------------------------------------------------------------------------

    def connect(self) -> None:
        """
        Open the serial connection to the Foxy fraction collector.

        Raises
        ------
        FoxyError
            If the serial port cannot be opened.
        """
        if self.ser and self.ser.is_open:
            return

        try:
            self.ser = serial.Serial(
                self.port,
                baudrate=self.baudrate,
                bytesize=serial.EIGHTBITS,
                parity=serial.PARITY_NONE,
                stopbits=serial.STOPBITS_ONE,
                timeout=self.timeout,
            )
        except serial.SerialException as e:
            self.ser = None
            raise FoxyError(f"Error opening serial port {self.port}: {e}") from e

    def disconnect(self) -> None:
        """
        Close the serial connection if it is open.

        Raises
        ------
        FoxyError
            If an error occurs while closing the port.
        """
        if self.ser and self.ser.is_open:
            try:
                self.ser.close()
            except serial.SerialException as e:
                raise FoxyError(f"Error closing serial port {self.port}: {e}") from e
            finally:
                self.ser = None

    def __enter__(self):
        """Context manager entry: open the connection."""
        self.connect()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit: close the connection."""
        self.disconnect()

    # -------------------------------------------------------------------------
    # Low-level serial helpers
    # -------------------------------------------------------------------------

    def _ensure_connected(self) -> None:
        """Ensure the serial port is open, otherwise raise."""
        if self.ser is None or not self.ser.is_open:
            raise FoxyError("Serial port is not open. Call connect() first.")

    def _write_line(self, line: str) -> None:
        """
        Write a command line terminated by carriage return (CR).

        Parameters
        ----------
        line : str
            Command string without CR; CR is appended automatically.

        Raises
        ------
        FoxyError
            If a serial error occurs while writing.
        """
        self._ensure_connected()
        full = (line.strip() + "\r").encode("ascii", errors="ignore")
        try:
            self.ser.reset_output_buffer()
            self.ser.write(full)
        except serial.SerialTimeoutException as e:
            raise FoxyError(f"Timeout while sending command: {line}") from e
        except serial.SerialException as e:
            raise FoxyError(f"Error while sending command '{line}': {e}") from e

    def _read_line(self, timeout: Optional[float] = None) -> str:
        """
        Read one line (terminated by CR or CR/LF) from the instrument.

        Parameters
        ----------
        timeout : float, optional
            Temporary override of the serial read timeout (seconds).

        Returns
        -------
        str
            The decoded response line without trailing CR/LF.

        Raises
        ------
        FoxyError
            If no data is received before timeout or a serial error occurs.
        """
        self._ensure_connected()
        original_timeout = self.ser.timeout
        if timeout is not None:
            self.ser.timeout = timeout

        try:
            raw = self.ser.readline()
        except serial.SerialException as e:
            if timeout is not None:
                self.ser.timeout = original_timeout
            raise FoxyError(f"Error while reading from serial port: {e}") from e
        finally:
            if timeout is not None:
                self.ser.timeout = original_timeout

        if not raw:
            raise FoxyError("No response from instrument (read timeout).")

        line = raw.decode("ascii", errors="replace").strip()
        return line

    def _send_command(
        self,
        command: str,
        expect_response: bool = False,
        timeout: Optional[float] = None,
    ) -> Optional[str]:
        """
        Send a command and optionally read a single-line response.

        Parameters
        ----------
        command : str
            Command string without CR (e.g., 'STATUS' or 'TUBE=5').
        expect_response : bool, optional
            If True, read one line and return it. If False, do not read.
        timeout : float, optional
            Optional per-call timeout override (seconds) for reading.

        Returns
        -------
        Optional[str]
            Response line if expect_response is True, otherwise None.

        Raises
        ------
        FoxyError
            If a serial error occurs or the instrument returns PROBLEM=...
        """
        self._write_line(command)

        if not expect_response:
            return None

        line = self._read_line(timeout=timeout)

        if line.upper().startswith("PROBLEM="):
            raise FoxyError(f"Instrument reported error: {line}")

        return line

    @staticmethod
    def _parse_key_value(response: str, expected_key: str) -> str:
        """
        Parse a 'KEY=VALUE' response and return the VALUE part.

        Parameters
        ----------
        response : str
            Response line, e.g. 'STATUS=0'.
        expected_key : str
            Expected key name (case-insensitive), e.g. 'STATUS'.

        Returns
        -------
        str
            The value part (string after '=').

        Raises
        ------
        FoxyError
            If the response format is not 'KEY=VALUE' or the key does not match.
        """
        if "=" not in response:
            raise FoxyError(f"Unexpected response format: '{response}'")

        key, value = response.split("=", 1)
        if key.strip().upper() != expected_key.upper():
            raise FoxyError(
                f"Unexpected response key. Expected '{expected_key}', got '{key}'."
            )

        return value.strip()

    # -------------------------------------------------------------------------
    # Basic control and status
    # -------------------------------------------------------------------------

    def clear(self) -> None:
        """
        Reset the instrument (CLEAR).

        Equivalent to placing the unit in Standby and then Operate.
        Clears current operation but not necessarily all stored programs.
        """
        self._send_command("CLEAR", expect_response=False)

    def identify(self) -> str:
        """
        Query the instrument identification string (IDENTIFY).

        Returns
        -------
        str
            Identification string, e.g.
            'SERIES=3870-010, FoxyR1, FRAC. COL., REV a, 01.00.00'
        """
        response = self._send_command("IDENTIFY", expect_response=True)
        return response or ""

    def status(self) -> int:
        """
        Query the last warning/failure status code (STATUS).

        STATUS waits until any action in progress completes.

        Returns
        -------
        int
            Status code (0 = No Failure).
        """
        response = self._send_command("STATUS", expect_response=True)
        value = self._parse_key_value(response, "STATUS")
        try:
            return int(value)
        except ValueError:
            raise FoxyError(f"Invalid STATUS value: '{value}'")

    def clear_status(self) -> None:
        """
        Clear the last error/warning status (STATUS=0).
        """
        self._send_command("STATUS=0", expect_response=False)

    def local_mode(self) -> None:
        """
        Put the instrument into LOCAL mode (LOCAL).

        In LOCAL mode, most write commands are rejected.
        This is typically used to return control to the front panel.
        """
        self._send_command("LOCAL", expect_response=False)

    def remote_mode(self) -> None:
        """
        Put the instrument into REMOTE mode (REMOTE).

        In REMOTE mode, commands that change operation (RUN, VALVE, etc.)
        are allowed. This is required for most control operations.
        """
        self._send_command("REMOTE", expect_response=False)

    def wait_ready(self, timeout: float = 10.0) -> None:
        """
        Wait for completion of pending time-consuming operations using RSVP.

        Sends RSVP and waits for the response 'READY'.

        Parameters
        ----------
        timeout : float, optional
            Maximum time (seconds) to wait for READY.

        Raises
        ------
        FoxyError
            If READY is not received before timeout or any protocol error occurs.
        """
        start = time.time()
        while True:
            response = self._send_command("RSVP", expect_response=True, timeout=self.timeout)
            if response.upper() == "READY":
                return
            if time.time() - start > timeout:
                raise FoxyError("Timed out waiting for READY response to RSVP.")

    # -------------------------------------------------------------------------
    # Valve / collect / drain control
    # -------------------------------------------------------------------------

    def collect_mode(self) -> None:
        """
        Start or resume collecting fractions (COLLECT).

        Moves the drop former over the tubes and directs flow to the tubes.
        """
        self._send_command("COLLECT", expect_response=False)

    def drain_mode(self) -> None:
        """
        Divert flow to waste / drain (DRAIN).

        Equivalent to pressing the Waste icon. Flow does not go to tubes.
        """
        self._send_command("DRAIN", expect_response=False)

    def set_valve_collect(self) -> None:
        """
        Set the valve so that flow goes to the drop former / tubes (VALVE=1).
        """
        self._send_command("VALVE=1", expect_response=False)

    def set_valve_waste(self) -> None:
        """
        Set the valve so that flow goes to waste (VALVE=0).
        """
        self._send_command("VALVE=0", expect_response=False)

    def get_valve_state(self) -> int:
        """
        Query the current valve state (VALVE).

        Returns
        -------
        int
            0 for waste, 1 for collect (flow to drop former).
        """
        response = self._send_command("VALVE", expect_response=True)
        value = self._parse_key_value(response, "VALVE")
        try:
            return int(value)
        except ValueError:
            raise FoxyError(f"Invalid VALVE value: '{value}'")

    # -------------------------------------------------------------------------
    # Positioning: home, next tube, specific tube, rack selection
    # -------------------------------------------------------------------------

    def home(self) -> None:
        """
        Home the fraction collector axes (HOME).

        Re-homes the unit and verifies position.
        """
        self._send_command("HOME", expect_response=False)

    def next_tube(self) -> None:
        """
        Advance to the next tube (NEXTTUBE).
        """
        self._send_command("NEXTTUBE", expect_response=False)

    def goto_tube(self, tube_number: int) -> None:
        """
        Move to a specific tube on the current rack (TUBE=n).

        Parameters
        ----------
        tube_number : int
            Tube number to move to (1..max tubes for the selected rack).
        """
        if tube_number <= 0:
            raise FoxyError("Tube number must be positive.")
        self._send_command(f"TUBE={tube_number}", expect_response=False)

    def get_current_tube(self) -> int:
        """
        Query the current tube number (TUBE).

        Returns
        -------
        int
            Current tube number.
        """
        response = self._send_command("TUBE", expect_response=True)
        value = self._parse_key_value(response, "TUBE")
        try:
            return int(value)
        except ValueError:
            raise FoxyError(f"Invalid TUBE value: '{value}'")

    def set_rack(self, rack: int) -> None:
        """
        Select rack 0 (home), 1, or 2 (R2 only) (RACK=n).

        Parameters
        ----------
        rack : int
            0 = move to rack home position,
            1 = rack 1,
            2 = rack 2 (only valid for Foxy R2).

        Raises
        ------
        FoxyError
            If rack 2 is used with model 'R1'.
        """
        if rack not in (0, 1, 2):
            raise FoxyError("Rack must be 0, 1, or 2.")
        if rack == 2 and self.model == "R1":
            raise FoxyError("Rack 2 is not available on Foxy R1.")
        self._send_command(f"RACK={rack}", expect_response=False)

    def get_current_rack(self) -> int:
        """
        Query the currently selected rack (RACK).

        Returns
        -------
        int
            0 (home), 1, or 2.
        """
        response = self._send_command("RACK", expect_response=True)
        value = self._parse_key_value(response, "RACK")
        try:
            return int(value)
        except ValueError:
            raise FoxyError(f"Invalid RACK value: '{value}'")

    def goto_tube_on_rack(self, rack: int, tube_number: int) -> None:
        """
        Move to a specific tube number on a specific rack (RTUBE=rnnn).

        Parameters
        ----------
        rack : int
            Rack number: 1 or 2 (2 only valid for R2).
        tube_number : int
            Tube number (1..max tubes). Will be zero-padded to 3 digits.

        Raises
        ------
        FoxyError
            If rack/tube values are invalid for the instrument.
        """
        if rack not in (1, 2):
            raise FoxyError("Rack must be 1 or 2 for RTUBE.")
        if rack == 2 and self.model == "R1":
            raise FoxyError("Rack 2 is not available on Foxy R1.")
        if tube_number <= 0 or tube_number > 999:
            raise FoxyError("Tube number must be between 1 and 999.")

        tube_str = f"{tube_number:03d}"
        cmd = f"RTUBE={rack}{tube_str}"
        self._send_command(cmd, expect_response=False)

    def get_rack_and_tube(self) -> tuple:
        """
        Query current rack and tube using RTUBE.

        Returns
        -------
        (int, int)
            Tuple (rack, tube_number).
        """
        response = self._send_command("RTUBE", expect_response=True)
        value = self._parse_key_value(response, "RTUBE")
        if len(value) < 2:
            raise FoxyError(f"Invalid RTUBE value: '{value}'")
        rack = int(value[0])
        try:
            tube = int(value[1:])
        except ValueError:
            raise FoxyError(f"Invalid RTUBE tube number in '{value}'")
        return rack, tube

    # -------------------------------------------------------------------------
    # Rack type and limits
    # -------------------------------------------------------------------------

    def set_rack_type(self, rack: int, rack_type: int) -> None:
        """
        Set rack type (R1TYPE or R2TYPE).

        Parameters
        ----------
        rack : int
            Rack number: 1 or 2.
        rack_type : int
            Rack type code as per manual (0..12).

        Raises
        ------
        FoxyError
            If the rack number or type is invalid, or rack 2 is used on R1.
        """
        if rack not in (1, 2):
            raise FoxyError("Rack must be 1 or 2.")
        if rack == 2 and self.model == "R1":
            raise FoxyError("Rack 2 is not available on Foxy R1.")
        if rack_type not in self.RACK_TYPES:
            raise FoxyError(f"Invalid rack type code: {rack_type}")

        cmd = f"R{rack}TYPE={rack_type}"
        self._send_command(cmd, expect_response=False)

    def get_rack_type(self, rack: int) -> int:
        """
        Query rack type (R1TYPE or R2TYPE).

        Parameters
        ----------
        rack : int
            Rack number: 1 or 2.

        Returns
        -------
        int
            Rack type code (0..12).
        """
        if rack not in (1, 2):
            raise FoxyError("Rack must be 1 or 2.")
        if rack == 2 and self.model == "R1":
            raise FoxyError("Rack 2 is not available on Foxy R1.")

        cmd = f"R{rack}TYPE"
        response = self._send_command(cmd, expect_response=True)
        expected_key = f"R{rack}TYPE"
        value = self._parse_key_value(response, expected_key)
        try:
            return int(value)
        except ValueError:
            raise FoxyError(f"Invalid {expected_key} value: '{value}'")

    def set_last_tube(self, rack: int, tube_number: int) -> None:
        """
        Set the last tube for a given rack (R1LAST / R2LAST).

        Parameters
        ----------
        rack : int
            Rack number: 1 or 2.
        tube_number : int
            Last tube number for that rack.

        Raises
        ------
        FoxyError
            If parameters are invalid or rack 2 is used on R1.
        """
        if rack not in (1, 2):
            raise FoxyError("Rack must be 1 or 2.")
        if rack == 2 and self.model == "R1":
            raise FoxyError("Rack 2 is not available on Foxy R1.")
        if tube_number <= 0:
            raise FoxyError("Tube number must be positive.")

        cmd = f"R{rack}LAST={tube_number}"
        self._send_command(cmd, expect_response=False)

    # -------------------------------------------------------------------------
    # Run control
    # -------------------------------------------------------------------------

    def run(self) -> None:
        """
        Start, continue, or restart a run (RUN).

        Behavior depends on current state and program settings.
        """
        self._send_command("RUN", expect_response=False)

    def stop(self, full_stop: bool = False) -> None:
        """
        Pause or stop the run (STOP).

        Parameters
        ----------
        full_stop : bool, optional
            If False (default), sends STOP once (pause).
            If True, sends STOP twice to ensure the run is fully stopped.
        """
        self._send_command("STOP", expect_response=False)
        if full_stop:
            time.sleep(0.1)
            self._send_command("STOP", expect_response=False)

    # -------------------------------------------------------------------------
    # Detector, basic program settings (optional convenience methods)
    # -------------------------------------------------------------------------

    def read_detector(self) -> float:
        """
        Read the analog detector input (DETECTOR).

        Returns
        -------
        float
            Detector voltage in volts.
        """
        response = self._send_command("DETECTOR", expect_response=True)
        value = self._parse_key_value(response, "DETECTOR")
        try:
            return float(value)
        except ValueError:
            raise FoxyError(f"Invalid DETECTOR value: '{value}'")

    def set_fraction_type(self, ftype: int) -> None:
        """
        Set fraction type (FTYPE).

        Parameters
        ----------
        ftype : int
            1 = Fraction by Time
            2 = Fraction by Drops
            3 = Fraction by External counts
        """
        if ftype not in (1, 2, 3):
            raise FoxyError("FTYPE must be 1 (Time), 2 (Drops), or 3 (External).")
        self._send_command(f"FTYPE={ftype}", expect_response=False)

    def set_fraction_size(self, size: int) -> None:
        """
        Set fraction size (FSIZE) for the current program.

        Interpretation (seconds or counts) depends on FTYPE.
        """
        if size < 0:
            raise FoxyError("FSIZE must be non-negative.")
        self._send_command(f"FSIZE={size}", expect_response=False)

    def set_delay(self, delay: int) -> None:
        """
        Set delay before start of collecting (DELAY) for the current program.

        Units (seconds or counts) depend on FTYPE.
        """
        if delay < 0:
            raise FoxyError("DELAY must be non-negative.")
        self._send_command(f"DELAY={delay}", expect_response=False)

    def set_program(self, program_number: int) -> None:
        """
        Select the active program (PROGRAM=n).

        Parameters
        ----------
        program_number : int
            Program number (1..8).
        """
        if not 1 <= program_number <= 8:
            raise FoxyError("PROGRAM must be between 1 and 8.")
        self._send_command(f"PROGRAM={program_number}", expect_response=False)

    # -------------------------------------------------------------------------
    # Generic command access (advanced / debugging)
    # -------------------------------------------------------------------------

    def send_raw(self, command: str, expect_response: bool = False) -> Optional[str]:
        """
        Send a raw ASCII command to the instrument.

        This is useful for accessing commands not wrapped by convenience
        methods, or for debugging.

        Parameters
        ----------
        command : str
            Command string (without CR).
        expect_response : bool, optional
            Whether to read and return a single-line response.

        Returns
        -------
        Optional[str]
            Response line, if expect_response is True; otherwise None.
        """
        return self._send_command(command, expect_response=expect_response)
