"""
SiELC Alltesta Autosampler Driver
=================================

A Python driver for controlling the SiELC Alltesta autosampler via serial communication.

This module provides a high-level interface for:
    - Needle positioning and movement
    - Tray and arm control
    - Valve operations
    - Syringe/plunger control
    - System configuration and calibration

Example Usage:
    >>> from autosampler import Autosampler
    >>> sampler = Autosampler(port="COM3")
    >>> sampler.move_needle_to_vial(vial_number=1)
    >>> sampler.draw_sample(volume_ul=100)
    >>> sampler.disconnect()
"""

from __future__ import annotations

import atexit
import logging
import time
from abc import ABC, abstractmethod
from contextlib import contextmanager
from dataclasses import dataclass
from enum import IntEnum, Enum
from typing import Optional, Union, Dict, Any, Generator

from ftdi_serial import Serial


# =============================================================================
# Constants
# =============================================================================

class NeedlePosition:
    """Constants for needle Y-axis positions in millimeters."""
    MIN_HEIGHT: float = 0.0
    MAX_HEIGHT: float = 50.0
    ABOVE_VIAL: float = 38.0
    TOP_OF_VIAL: float = 25.0
    BOTTOM_OF_INJECTION_PORT: float = 3.0
    UPPER_POSITION: float = 18.0  # Safe travel height


class PlungerLimits:
    """Constants for plunger position limits."""
    MIN_POSITION: int = 0
    MAX_POSITION_LARGE_SYRINGE: int = 4100  # uL, low pressure
    MAX_POSITION_SMALL_SYRINGE: int = 1000  # 0.1-100 uL, high pressure
    MIN_FLOW_RATE: int = 1  # uL/min
    MAX_FLOW_RATE: int = 48000  # uL/min


class TrayLimits:
    """Constants for tray configuration."""
    MIN_ANGLE: float = 0.0
    MAX_ANGLE: float = 359.99
    MIN_VIAL: int = 1
    MAX_VIAL: int = 384
    MIN_OIL_VIAL: int = 1
    MAX_OIL_VIAL: int = 4
    OIL_VIAL_OFFSET: int = 5000


class ArmLimits:
    """Constants for arm configuration."""
    MIN_ANGLE: float = 0.0
    MAX_ANGLE: float = 90.0


class CalibrationCodes:
    """Special command codes for calibration and abort operations."""
    RECALIBRATE: int = 1000100
    ABORT: int = 1000200
    RECALIBRATE_TRAY_ARM: int = 10001
    ABORT_TRAY_ARM: int = 10002
    RECALIBRATE_VALVE: int = 10001
    ABORT_VALVE: int = 10002
    RECALIBRATE_PLUNGER: int = 10001
    ABORT_PLUNGER: int = 10002


# =============================================================================
# Enumerations
# =============================================================================

class CommandState(IntEnum):
    """Command state values for autosampler operations."""
    GETTING_READY = 0
    INJECTION = 1
    WASHING = 2
    SHAKING = 3


class CommandStateResponse(IntEnum):
    """Response codes for command state queries."""
    READY = 0
    INJECTION = 1
    WASHING = 2
    SHAKING = 3
    GETTING_READY = 4
    ERROR = 5


class TrayType(IntEnum):
    """Supported tray configurations."""
    VIALS_48 = 0
    VIALS_96 = 1
    VIALS_384 = 2


class ShakingMode(IntEnum):
    """Tray shaking mode options."""
    DISABLED = 0
    MODE_1 = 1
    MODE_2 = 2
    MODE_3 = 3


class ValvePosition(IntEnum):
    """Valid valve positions."""
    POSITION_1 = 1
    POSITION_2 = 2
    POSITION_3 = 3
    POSITION_4 = 4
    POSITION_5 = 5


class MovementSpeed(IntEnum):
    """Movement speed settings."""
    STANDARD = 0
    HIGH_SPEED = 1


# =============================================================================
# Exceptions
# =============================================================================

class AutosamplerError(Exception):
    """Base exception for autosampler-related errors."""

    def __init__(self, message: str, details: Optional[Dict[str, Any]] = None):
        """
        Initialize the exception.

        Args:
            message: Human-readable error description.
            details: Optional dictionary containing additional error context.
        """
        self.message = message
        self.details = details or {}
        super().__init__(self.message)

    def __str__(self) -> str:
        if self.details:
            return f"{self.message} | Details: {self.details}"
        return self.message


class ProtocolError(AutosamplerError):
    """Exception raised for communication protocol violations."""
    pass


class AutosamplerConnectionError(AutosamplerError):
    """Exception raised for serial connection failures."""
    pass


class CalibrationError(AutosamplerError):
    """Exception raised when calibration operations fail."""
    pass


class PositionError(AutosamplerError):
    """Exception raised when position is unknown or invalid."""
    pass


class MovementError(AutosamplerError):
    """Exception raised when movement operations fail."""
    pass


# =============================================================================
# Protocol Definitions
# =============================================================================

@dataclass(frozen=True)
class ProtocolCommand:
    """Immutable protocol command definition."""
    code: str
    description: str


class AutosamplerProtocol:
    """
    Protocol command definitions for autosampler communication.

    This class defines all valid protocol commands organized by subsystem:
        - System (A): Reset, firmware, device info
        - Command (B): State control, injection parameters
        - Arm (C): Arm angle positioning
        - Tray (D): Tray rotation, shaking
        - Arm+Tray (E): Combined movements, tray type
        - Needle (F): Y-axis positioning, washing
        - Valve (G): Valve position control
        - Syringe (H): Plunger control, flow rates
        - Fan (I): Internal cooling

    Protocol Format:
        - Read: ">1 [LETTER][NUMBER]?" -> "<1 [LETTER][NUMBER]=[VALUE]"
        - Write: ">1 [LETTER][NUMBER]=[VALUE]" -> "<1 [LETTER][NUMBER]=[VALUE]"
        - Error: "<1 [LETTER][NUMBER]![ERROR_MESSAGE]"
    """

    # System Protocol (A)
    RESET_MCU = ProtocolCommand('A1', 'Reset microcontroller')
    FIRMWARE_VERSION = ProtocolCommand('A3', 'Firmware version')
    PROTOCOL_VERSION = ProtocolCommand('A4', 'Protocol version')
    DEVICE_SERIAL_NUMBER = ProtocolCommand('A10', 'Device serial number')

    # Command State Protocol (B)
    COMMAND_STATE = ProtocolCommand('B1', 'Command state')
    INJECTION_CONTROL = ProtocolCommand('B3', 'Injection control')
    VIAL_NUMBER = ProtocolCommand('B4', 'Target vial number')
    SAMPLE_VOLUME = ProtocolCommand('B5', 'Sample volume (uL)')
    SYRINGE_REFILL_SPEED = ProtocolCommand('B7', 'Syringe refill speed (uL/min)')
    SYRINGE_DRAW_SPEED = ProtocolCommand('B8', 'Syringe draw speed (uL/min)')

    # Arm Protocol (C)
    ARM_ANGLE = ProtocolCommand('C2', 'Arm rotation angle (degrees * 100)')

    # Tray Protocol (D)
    SHAKING_MODE = ProtocolCommand('D2', 'Shaking mode')
    SHAKING_TIME = ProtocolCommand('D3', 'Shaking duration (seconds)')
    TRAY_ANGLE = ProtocolCommand('D4', 'Tray rotation angle (degrees * 100)')
    MOVEMENT_SPEED = ProtocolCommand('D6', 'Movement speed setting')

    # Combined Arm+Tray Protocol (E)
    MOVE_TRAY_AND_ARM = ProtocolCommand('E1', 'Move tray and arm to vial')
    TRAY_TYPE = ProtocolCommand('E2', 'Tray type selection')

    # Needle Protocol (F)
    NEEDLE_Y = ProtocolCommand('F2', 'Needle Y position (mm * 100)')
    WASHING = ProtocolCommand('F3', 'Washing control')

    # Valve Protocol (G)
    VALVE_POSITION = ProtocolCommand('G1', 'Valve position')

    # Syringe Protocol (H)
    PLUNGER_POSITION = ProtocolCommand('H1', 'Plunger position (uL)')
    PLUNGER_DRAW_FLOW_RATE = ProtocolCommand('H2', 'Draw flow rate (uL/min)')
    PLUNGER_REFILL_FLOW_RATE = ProtocolCommand('H3', 'Refill flow rate (uL/min)')

    # Fan Protocol (I)
    INTERNAL_FAN_SPEED = ProtocolCommand('I1', 'Internal fan speed (%)')

    # Response code mappings
    COMMAND_STATE_RESPONSES: Dict[int, str] = {
        0: 'Ready',
        1: 'Injection',
        2: 'Washing',
        3: 'Shaking',
        4: 'Getting ready',
        5: 'Error',
    }

    SHAKING_MODE_RESPONSES: Dict[int, str] = {
        0: 'No shaking',
        1: 'Shaking mode 1',
        2: 'Shaking mode 2',
        3: 'Shaking mode 3',
    }

    VALVE_POSITION_RESPONSES: Dict[int, str] = {
        -2: 'Valve finding sensor (in progress)',
        -1: 'Valve position unknown',
        1: 'Valve at position 1',
        2: 'Valve at position 2',
        3: 'Valve at position 3',
        4: 'Valve at position 4',
        5: 'Valve at position 5',
        20001: 'Valve moving to position 1',
        20002: 'Valve moving to position 2',
        20003: 'Valve moving to position 3',
        20004: 'Valve moving to position 4',
        20005: 'Valve moving to position 5',
    }


# =============================================================================
# Response Interpreters
# =============================================================================

class ResponseInterpreter:
    """
    Interprets numeric response codes from the autosampler.

    Provides human-readable descriptions for position and status responses.
    """

    @staticmethod
    def interpret_needle_position(response: int) -> str:
        """
        Interpret needle Y-position response code.

        Args:
            response: Raw response value from NEEDLE_Y query.

        Returns:
            Human-readable position description.
        """
        if response == -100:
            return "Needle Y position unknown"
        elif response == -200:
            return "Needle Y - Finding sensor (in progress)"
        elif 0 <= response <= 5000:
            return f"Needle stationary at {response / 100:.2f} mm"
        elif 2000000 <= response <= 2005000:
            return f"Needle moving up, current: {(response - 2000000) / 100:.2f} mm"
        elif 3000000 <= response <= 3005000:
            return f"Needle moving down, current: {(response - 3000000) / 100:.2f} mm"
        elif 600000 <= response <= 605000:
            return f"Needle in injection port at {(response - 600000) / 100:.2f} mm"
        elif 700000 <= response <= 705000:
            return f"Needle in upper position at {(response - 700000) / 100:.2f} mm"
        return f"Unknown needle response: {response}"

    @staticmethod
    def interpret_arm_angle(response: int) -> str:
        """
        Interpret arm angle response code.

        Args:
            response: Raw response value from ARM_ANGLE query.

        Returns:
            Human-readable angle description.
        """
        if response == -100:
            return "Arm rotation position unknown"
        elif response == -200:
            return "Finding arm rotation position (in progress)"
        elif 0 <= response <= 9000:
            return f"Arm stationary at {response / 100:.2f} degrees"
        elif 2000000 <= response <= 2009000:
            return f"Arm moving (increasing angle) to {(response - 2000000) / 100:.2f} degrees"
        elif 3000000 <= response <= 3009000:
            return f"Arm moving (decreasing angle) to {(response - 3000000) / 100:.2f} degrees"
        return f"Unknown arm response: {response}"

    @staticmethod
    def interpret_tray_angle(response: int) -> str:
        """
        Interpret tray angle response code.

        Args:
            response: Raw response value from TRAY_ANGLE query.

        Returns:
            Human-readable angle description.
        """
        if response == -100:
            return "Tray position lost"
        elif response == -200:
            return "Finding tray position (in progress)"
        elif response == -300:
            return "Tray shaking"
        elif 0 <= response <= 35999:
            return f"Tray stationary at {response / 100:.2f} degrees"
        elif 2000000 <= response <= 2035999:
            return f"Tray moving to {(response - 2000000) / 100:.2f} degrees"
        return f"Unknown tray response: {response}"

    @staticmethod
    def interpret_tray_arm_position(response: int) -> str:
        """
        Interpret combined tray/arm position response code.

        Args:
            response: Raw response value from MOVE_TRAY_AND_ARM query.

        Returns:
            Human-readable position description.
        """
        if response == -1:
            return "Vial positioning error"
        elif response == 0:
            return "Tray and arm at injection port (home)"
        elif 1 <= response <= 9699:
            return f"Tray and arm at vial {response}"
        elif response == 20000:
            return "Moving tray and arm to injection port"
        elif 20001 <= response <= 29699:
            return f"Moving tray and arm to vial {response - 20000}"
        return f"Unknown tray/arm response: {response}"

    @staticmethod
    def interpret_plunger_position(response: int) -> str:
        """
        Interpret plunger position response code.

        Args:
            response: Raw response value from PLUNGER_POSITION query.

        Returns:
            Human-readable position description.
        """
        if response == -2:
            return "Unknown plunger position, calibrating"
        elif response == -1:
            return "Unknown plunger position, not moving"
        elif 0 <= response <= 4100:
            return f"Plunger at {response} uL"
        elif 20000 <= response <= 24100:
            return f"Plunger refilling to {response - 20000} uL"
        elif 30000 <= response <= 34100:
            return f"Plunger drawing to {response - 30000} uL"
        return f"Unknown plunger response: {response}"


# =============================================================================
# Validators
# =============================================================================

class ParameterValidator:
    """
    Validates input parameters for autosampler commands.

    All validation methods raise ProtocolError with descriptive messages
    when validation fails.
    """

    @staticmethod
    def validate_needle_height(height_mm: float) -> None:
        """
        Validate needle Y-position value.

        Args:
            height_mm: Target height in millimeters.

        Raises:
            ProtocolError: If height is outside valid range [0, 50].
        """
        if not NeedlePosition.MIN_HEIGHT <= height_mm <= NeedlePosition.MAX_HEIGHT:
            raise ProtocolError(
                f"Needle height must be between {NeedlePosition.MIN_HEIGHT} and "
                f"{NeedlePosition.MAX_HEIGHT} mm",
                details={'provided': height_mm}
            )

    @staticmethod
    def validate_vial_number(vial: int) -> None:
        """
        Validate vial number.

        Args:
            vial: Target vial number.

        Raises:
            ProtocolError: If vial number is outside valid range [1, 384].
        """
        if not TrayLimits.MIN_VIAL <= vial <= TrayLimits.MAX_VIAL:
            raise ProtocolError(
                f"Vial number must be between {TrayLimits.MIN_VIAL} and "
                f"{TrayLimits.MAX_VIAL}",
                details={'provided': vial}
            )

    @staticmethod
    def validate_oil_vial_number(vial: int) -> None:
        """
        Validate oil vial number.

        Args:
            vial: Target oil vial number.

        Raises:
            ProtocolError: If vial number is outside valid range [1, 4].
        """
        if not TrayLimits.MIN_OIL_VIAL <= vial <= TrayLimits.MAX_OIL_VIAL:
            raise ProtocolError(
                f"Oil vial number must be between {TrayLimits.MIN_OIL_VIAL} and "
                f"{TrayLimits.MAX_OIL_VIAL}",
                details={'provided': vial}
            )

    @staticmethod
    def validate_arm_angle(angle: float) -> None:
        """
        Validate arm angle value.

        Args:
            angle: Target angle in degrees.

        Raises:
            ProtocolError: If angle is outside valid range [0, 90].
        """
        if not ArmLimits.MIN_ANGLE <= angle <= ArmLimits.MAX_ANGLE:
            raise ProtocolError(
                f"Arm angle must be between {ArmLimits.MIN_ANGLE} and "
                f"{ArmLimits.MAX_ANGLE} degrees",
                details={'provided': angle}
            )

    @staticmethod
    def validate_tray_angle(angle: float) -> None:
        """
        Validate tray angle value.

        Args:
            angle: Target angle in degrees.

        Raises:
            ProtocolError: If angle is outside valid range [0, 359.99].
        """
        if not TrayLimits.MIN_ANGLE <= angle <= TrayLimits.MAX_ANGLE:
            raise ProtocolError(
                f"Tray angle must be between {TrayLimits.MIN_ANGLE} and "
                f"{TrayLimits.MAX_ANGLE} degrees",
                details={'provided': angle}
            )

    @staticmethod
    def validate_plunger_position(position: int) -> None:
        """
        Validate plunger position value.

        Args:
            position: Target position in microliters.

        Raises:
            ProtocolError: If position is outside valid range.
        """
        if not PlungerLimits.MIN_POSITION <= position <= PlungerLimits.MAX_POSITION_LARGE_SYRINGE:
            raise ProtocolError(
                f"Plunger position must be between {PlungerLimits.MIN_POSITION} and "
                f"{PlungerLimits.MAX_POSITION_LARGE_SYRINGE} uL",
                details={'provided': position}
            )

    @staticmethod
    def validate_flow_rate(rate: int) -> None:
        """
        Validate flow rate value.

        Args:
            rate: Flow rate in uL/min.

        Raises:
            ProtocolError: If rate is outside valid range [1, 48000].
        """
        if not PlungerLimits.MIN_FLOW_RATE <= rate <= PlungerLimits.MAX_FLOW_RATE:
            raise ProtocolError(
                f"Flow rate must be between {PlungerLimits.MIN_FLOW_RATE} and "
                f"{PlungerLimits.MAX_FLOW_RATE} uL/min",
                details={'provided': rate}
            )

    @staticmethod
    def validate_valve_position(position: int) -> None:
        """
        Validate valve position value.

        Args:
            position: Target valve position (1-5).

        Raises:
            ProtocolError: If position is not a valid valve position.
        """
        valid_positions = [p.value for p in ValvePosition]
        if position not in valid_positions:
            raise ProtocolError(
                f"Valve position must be one of {valid_positions}",
                details={'provided': position}
            )

    @staticmethod
    def validate_shaking_time(seconds: int) -> None:
        """
        Validate shaking duration.

        Args:
            seconds: Shaking duration in seconds.

        Raises:
            ProtocolError: If duration is outside valid range [0, 10000].
        """
        if not 0 <= seconds <= 10000:
            raise ProtocolError(
                "Shaking time must be between 0 and 10000 seconds",
                details={'provided': seconds}
            )

    @staticmethod
    def validate_fan_speed(speed: int) -> None:
        """
        Validate fan speed percentage.

        Args:
            speed: Fan speed as percentage (0-100).

        Raises:
            ProtocolError: If speed is outside valid range [0, 100].
        """
        if not 0 <= speed <= 100:
            raise ProtocolError(
                "Fan speed must be between 0 and 100%",
                details={'provided': speed}
            )


# =============================================================================
# Serial Communication Handler
# =============================================================================

class SerialCommunicator:
    """
    Handles low-level serial communication with the autosampler.

    This class manages the serial connection and implements the
    autosampler communication protocol.

    Attributes:
        port: Serial port identifier (e.g., 'COM3', '/dev/ttyUSB0').
        baudrate: Communication speed (default: 115200).
        is_connected: Connection status flag.
    """

    BAUDRATE: int = 115200
    TERMINATOR: str = "\x0D\x0A"
    REQUEST_PREFIX: str = ">1 "
    RESPONSE_PREFIX: str = "<1 "

    def __init__(self, port: str):
        """
        Initialize the serial communicator.

        Args:
            port: Serial port identifier.
        """
        self._port = port
        self._serial: Optional[Serial] = None
        self._logger = logging.getLogger(f"{__name__}.SerialCommunicator")

    @property
    def is_connected(self) -> bool:
        """Check if serial connection is established."""
        return self._serial is not None

    def connect(self) -> None:
        """
        Establish serial connection to the autosampler.

        Raises:
            ConnectionError: If connection fails.
        """
        if self.is_connected:
            self._logger.debug("Already connected")
            return

        try:
            self._serial = Serial(self._port, baudrate=self.BAUDRATE)
            self._logger.info(f"Connected to autosampler on {self._port}")
        except Exception as e:
            raise AutosamplerConnectionError(
                f"Failed to connect to autosampler on {self._port}",
                details={'original_error': str(e)}
            )

    def disconnect(self) -> None:
        """Close the serial connection."""
        if self._serial is not None:
            try:
                self._serial.disconnect()
                self._logger.info("Disconnected from autosampler")
            except Exception as e:
                self._logger.warning(f"Error during disconnect: {e}")
            finally:
                self._serial = None

    def read_parameter(self, protocol: ProtocolCommand) -> int:
        """
        Read a parameter value from the autosampler.

        Args:
            protocol: Protocol command to query.

        Returns:
            Integer value returned by the autosampler.

        Raises:
            ProtocolError: If communication fails or response indicates error.
        """
        command = f"{protocol.code}?"
        return self._send_command(command)

    def write_parameter(self, protocol: ProtocolCommand, value: int) -> int:
        """
        Write a parameter value to the autosampler.

        Args:
            protocol: Protocol command to write.
            value: Integer value to set.

        Returns:
            Confirmation value returned by the autosampler.

        Raises:
            ProtocolError: If communication fails or response indicates error.
        """
        command = f"{protocol.code}={value}"
        return self._send_command(command)

    def _send_command(self, command: str) -> int:
        """
        Send a command and receive the response.

        Args:
            command: Formatted command string (without prefix/terminator).

        Returns:
            Parsed integer response value.

        Raises:
            ConnectionError: If not connected.
            ProtocolError: If response indicates an error.
        """
        if not self.is_connected:
            raise AutosamplerConnectionError("Not connected to autosampler")

        # Format and send command
        full_command = f"{self.REQUEST_PREFIX}{command}{self.TERMINATOR}"
        self._logger.debug(f"Sending: {repr(full_command)}")

        try:
            response_bytes = self._serial.request(full_command.encode())
            response = response_bytes.decode().strip()
            self._logger.debug(f"Received: {repr(response)}")
        except Exception as e:
            raise ProtocolError(
                "Communication error",
                details={'command': command, 'error': str(e)}
            )

        return self._parse_response(response, command)

    def _parse_response(self, response: str, original_command: str) -> int:
        """
    Parse the autosampler response.

    Args:
        response: Raw response string.
        original_command: The command that generated this response.

    Returns:
        Parsed integer value.

    Raises:
        ProtocolError: If response indicates an error or is malformed.
    """
    # Remove response prefix
        if response.startswith(self.RESPONSE_PREFIX):
            response = response[len(self.RESPONSE_PREFIX):]

        # Check for error response
        if "!" in response:
            error_parts = response.split("!")
            protocol_code = error_parts[0]
            error_message = error_parts[1] if len(error_parts) > 1 else "Unknown error"
            raise ProtocolError(
                f"Autosampler error for {protocol_code}: {error_message}",
                details={'command': original_command, 'response': response}
            )

        # Extract value after equals sign OR forward slash
        separator = None
        if "=" in response:
            separator = "="
        elif "/" in response:
            separator = "/"
        
        if separator is None:
            raise ProtocolError(
                "Malformed response: missing '=' or '/'",
                details={'command': original_command, 'response': response}
            )

        value_str = response.split(separator)[-1].strip()
        
        # Remove quotes if present
        value_str = value_str.strip('"').strip("'")

        try:
            # Try parsing as integer
            return int(value_str)
        except ValueError:
            # If it's a decimal/float, try converting to int
            try:
                return int(float(value_str))
            except ValueError:
                raise ProtocolError(
                    f"Cannot parse response value as integer: '{value_str}'",
                    details={'command': original_command, 'response': response}
                )



# =============================================================================
# Main Autosampler Class
# =============================================================================

class Autosampler:
    """
    High-level interface for controlling the SiELC Alltesta autosampler.

    This class provides methods for all autosampler operations including
    needle movement, tray/arm positioning, valve control, and syringe operations.

    Attributes:
        port: Serial port identifier.
        is_connected: Connection status.

    Example:
        >>> sampler = Autosampler(port="COM3")
        >>> sampler.calibrate_all()
        >>> sampler.move_tray_arm_to_vial(1)
        >>> sampler.move_needle_to_bottom_of_vial()
        >>> volume = sampler.draw_sample(100)
        >>> sampler.disconnect()

    Note:
        Always ensure proper calibration before performing operations.
        The needle should be in the upper position before moving the tray or arm.
    """

    # Polling intervals (seconds)
    _POLL_INTERVAL_FAST: float = 0.001
    _POLL_INTERVAL_NORMAL: float = 0.01
    _POLL_INTERVAL_SLOW: float = 0.1

    # Safety delays (seconds)
    _MOVEMENT_SETTLE_TIME: float = 0.1
    _ARM_SETTLE_TIME: float = 1.0
    _CALIBRATION_DELAY_NEEDLE: float = 13.0
    _CALIBRATION_DELAY_VALVE: float = 2.0
    _CALIBRATION_DELAY_PLUNGER: float = 7.0

    def __init__(self, port: str, auto_connect: bool = True):
        """
        Initialize the autosampler controller.

        Args:
            port: Serial port identifier (e.g., 'COM3', '/dev/ttyUSB0').
            auto_connect: If True, automatically connect on initialization.
        """
        self._logger = logging.getLogger(f"{__name__}.Autosampler")
        self._communicator = SerialCommunicator(port)
        self._validator = ParameterValidator()
        self._interpreter = ResponseInterpreter()

        # Configuration
        self._wash_line_volume: int = 0

        if auto_connect:
            self.connect()
            atexit.register(self.disconnect)

    # =========================================================================
    # Connection Management
    # =========================================================================

    @property
    def is_connected(self) -> bool:
        """Check if connected to autosampler."""
        return self._communicator.is_connected

    def connect(self) -> None:
        """
        Establish connection to the autosampler.

        Raises:
            ConnectionError: If connection fails.
        """
        self._communicator.connect()
        self._logger.info("Autosampler connection established")

    def disconnect(self) -> None:
        """Close the connection to the autosampler."""
        self._communicator.disconnect()
        self._logger.info("Autosampler disconnected")

    @contextmanager
    def connection(self) -> Generator['Autosampler', None, None]:
        """
        Context manager for autosampler connection.

        Yields:
            Self, connected to the autosampler.

        Example:
            >>> with Autosampler(port="COM3", auto_connect=False).connection() as sampler:
            ...     sampler.get_firmware_version()
        """
        try:
            self.connect()
            yield self
        finally:
            self.disconnect()

    # =========================================================================
    # Configuration Properties
    # =========================================================================

    @property
    def wash_line_volume(self) -> int:
        """
        Volume (uL) of the line between plunger and wash port.

        This is the volume required to move liquid from the plunger to the wash port.
        """
        return self._wash_line_volume

    @wash_line_volume.setter
    def wash_line_volume(self, value: int) -> None:
        """Set the wash line volume in microliters."""
        if value is not None and value >= 0:
            self._wash_line_volume = int(value)

    # =========================================================================
    # System Information
    # =========================================================================

    def get_firmware_version(self) -> int:
        """
        Query the autosampler firmware version.

        Returns:
            Firmware version number.
        """
        response = self._communicator.read_parameter(AutosamplerProtocol.FIRMWARE_VERSION)
        self._logger.info(f"Firmware version: {response}")
        return response

    def get_protocol_version(self) -> int:
        """
        Query the communication protocol version.

        Returns:
            Protocol version number.
        """
        response = self._communicator.read_parameter(AutosamplerProtocol.PROTOCOL_VERSION)
        self._logger.info(f"Protocol version: {response}")
        return response

    def get_serial_number(self) -> int:
        """
        Query the device serial number.

        Returns:
            Device serial number.
        """
        response = self._communicator.read_parameter(AutosamplerProtocol.DEVICE_SERIAL_NUMBER)
        self._logger.info(f"Serial number: {response}")
        return response

    # =========================================================================
    # Command State
    # =========================================================================

    def get_command_state(self) -> int:
        """
        Query the current command state.

        Returns:
            Command state code. See CommandStateResponse for meanings.
        """
        response = self._communicator.read_parameter(AutosamplerProtocol.COMMAND_STATE)
        state_name = AutosamplerProtocol.COMMAND_STATE_RESPONSES.get(response, "Unknown")
        self._logger.debug(f"Command state: {response} ({state_name})")
        return response

    def set_command_state(self, state: CommandState) -> int:
        """
        Set the command state.

        Args:
            state: Target command state.

        Returns:
            Resulting command state code.
        """
        response = self._communicator.write_parameter(
            AutosamplerProtocol.COMMAND_STATE,
            state.value
        )
        self._logger.debug(f"Set command state to: {state.name}")
        return response

    # =========================================================================
    # Needle Operations
    # =========================================================================

    def get_needle_position(self) -> int:
        """
        Query the current needle Y-position.

        Returns:
            Raw position response code.

        Raises:
            PositionError: If position is unknown.
        """
        response = self._communicator.read_parameter(AutosamplerProtocol.NEEDLE_Y)
        self._logger.debug(self._interpreter.interpret_needle_position(response))

        if response == -100:
            raise PositionError("Needle position unknown - calibration required")

        return response

    def is_needle_moving(self) -> bool:
        """
        Check if the needle is currently moving.

        Returns:
            True if needle is in motion, False otherwise.
        """
        response = self.get_needle_position()
        return 2000000 <= response <= 2005000 or 3000000 <= response <= 3005000

    def is_needle_in_injection_port(self) -> bool:
        """
        Check if needle is positioned in the injection port.

        Returns:
            True if needle is in injection port.
        """
        response = self.get_needle_position()
        return 600000 <= response <= 605000

    def is_needle_in_upper_position(self) -> bool:
        """
        Check if needle is at the upper/safe travel position.

        Returns:
            True if needle is at upper position.
        """
        response = self.get_needle_position()
        return 700000 <= response <= 705000

    def move_needle(self, height_mm: float, wait: bool = True) -> int:
        """
        Move needle to specified Y-position.

        Args:
            height_mm: Target height in millimeters (0.0 - 50.0).
            wait: If True, block until movement completes.

        Returns:
            Final position response code.

        Raises:
            ProtocolError: If height is outside valid range.
        """
        self._validator.validate_needle_height(height_mm)

        # Convert mm to protocol units (mm * 100)
        position_units = int(height_mm * 100)

        self._communicator.write_parameter(AutosamplerProtocol.NEEDLE_Y, position_units)
        self._logger.debug(f"Moving needle to {height_mm:.2f} mm")

        if wait:
            self._wait_for_needle()

        return self.get_needle_position()

    def move_needle_to_upper_position(self) -> int:
        """
        Move needle to upper/safe travel position (18 mm).

        Returns:
            Final position response code.
        """
        return self.move_needle(NeedlePosition.UPPER_POSITION, wait=True)

    def move_needle_to_bottom(self, height_mm: float = 0.0) -> int:
        """
        Move needle to bottom position.

        Args:
            height_mm: Target height, defaults to 0.0 (bottom).

        Returns:
            Final position response code.
        """
        return self.move_needle(height_mm, wait=True)

    def move_needle_above_vial(self, vial: Optional[int] = None) -> int:
        """
        Move needle to above-vial position (38 mm).

        Args:
            vial: Optional vial number to position over first.

        Returns:
            Final position response code.
        """
        if vial is not None:
            self._validator.validate_vial_number(vial)
            self.move_tray_arm_to_vial(vial)

        return self.move_needle(NeedlePosition.ABOVE_VIAL, wait=True)

    def move_needle_to_top_of_vial(
        self,
        vial: Optional[int] = None,
        height_mm: float = 25.0
    ) -> int:
        """
        Move needle to top-of-vial position (default 25 mm).

        This position is typically low enough to pierce vial caps.

        Args:
            vial: Optional vial number to position over first.
            height_mm: Target height in mm (default 25.0).

        Returns:
            Final position response code.
        """
        if vial is not None:
            self._validator.validate_vial_number(vial)
            self.move_tray_arm_to_vial(vial)

        return self.move_needle(height_mm, wait=True)

    def move_needle_to_bottom_of_vial(
        self,
        vial: Optional[int] = None,
        height_mm: float = 0.0
    ) -> int:
        """
        Move needle to bottom-of-vial position.

        Args:
            vial: Optional vial number to position over first.
            height_mm: Target height in mm (default 0.0).

        Returns:
            Final position response code.
        """
        if vial is not None:
            self._validator.validate_vial_number(vial)
            self.move_tray_arm_to_vial(vial)

        return self.move_needle_to_bottom(height_mm)

    def move_needle_to_oil_vial(
        self,
        oil_vial: int,
        height_mm: float = 0.0
    ) -> int:
        """
        Move needle to an oil vial position.

        Args:
            oil_vial: Oil vial number (1-4).
            height_mm: Target height in mm (default 0.0).

        Returns:
            Final position response code.
        """
        self._validator.validate_oil_vial_number(oil_vial)

        # Oil vials use offset addressing
        vial_address = oil_vial + TrayLimits.OIL_VIAL_OFFSET
        self._move_tray_arm(vial_address, wait=True)

        return self.move_needle_to_bottom(height_mm)

    def move_needle_to_injection_port(self, to_bottom: bool = True) -> int:
        """
        Move needle to injection port position.

        Args:
            to_bottom: If True, move to bottom of port; otherwise top.

        Returns:
            Final position response code.
        """
        self.move_arm_to_angle(ArmLimits.MIN_ANGLE)

        if to_bottom:
            return self.move_needle(NeedlePosition.BOTTOM_OF_INJECTION_PORT, wait=True)
        else:
            return self.move_needle_to_upper_position()

    def calibrate_needle(self) -> int:
        """
        Recalibrate the needle Y-axis.

        Moves needle to injection port first for safety.

        Returns:
            Calibration result code.
        """
        if not self.is_needle_in_injection_port():
            self.move_tray_arm_to_injection_port()

        response = self._communicator.write_parameter(
            AutosamplerProtocol.NEEDLE_Y,
            CalibrationCodes.RECALIBRATE
        )
        self._logger.info("Calibrating needle Y-axis")

        # Extended wait for calibration - sensor search doesn't report movement
        time.sleep(self._CALIBRATION_DELAY_NEEDLE)

        return response

    def _wait_for_needle(self) -> None:
        """Block until needle movement completes."""
        while self.is_needle_moving():
            time.sleep(self._POLL_INTERVAL_FAST)

    def _ensure_needle_safe_height(self) -> None:
        """Ensure needle is at safe height before tray/arm movements."""
        # Move to maximum height (50mm) instead of upper position (18mm) for safety
        if not self.is_needle_in_upper_position():
            self.move_needle(NeedlePosition.MAX_HEIGHT, wait=True)


    # =========================================================================
    # Arm Operations
    # =========================================================================

    def get_arm_angle(self) -> float:
        """
        Query current arm angle in degrees.

        Returns:
            Arm angle in degrees (0.0 - 90.0).

        Raises:
            PositionError: If arm position is unknown.
        """
        response = self._communicator.read_parameter(AutosamplerProtocol.ARM_ANGLE)
        self._logger.debug(self._interpreter.interpret_arm_angle(response))

        if response == -100:
            raise PositionError("Arm rotation position unknown - calibration required")

        # Convert stationary response to degrees
        if 0 <= response <= 9000:
            return round(response / 100, 2)

        # Return raw response for moving states (caller can interpret)
        return response

    def is_arm_moving(self) -> bool:
        """
        Check if the arm is currently moving.

        Returns:
            True if arm is in motion.
        """
        response = self._communicator.read_parameter(AutosamplerProtocol.ARM_ANGLE)
        return 2000000 <= response <= 3009000

    def move_arm_to_angle(self, angle: float, wait: bool = True) -> float:
        """
        Move arm to specified angle.

        Automatically moves needle to safe height before arm movement.

        Args:
            angle: Target angle in degrees (0.0 - 90.0).
            wait: If True, block until movement completes.

        Returns:
            Final arm angle in degrees.
        """
        self._validator.validate_arm_angle(angle)
        self._ensure_needle_safe_height()

        # Convert degrees to protocol units (degrees * 100)
        angle_units = int(round(angle, 2) * 100)

        self._communicator.write_parameter(AutosamplerProtocol.ARM_ANGLE, angle_units)
        self._logger.debug(f"Moving arm to {angle:.2f} degrees")

        if wait:
            self._wait_for_arm()

        return self.get_arm_angle()

    def calibrate_arm(self) -> float:
        """
        Recalibrate the arm rotation axis.

        Returns:
            Final arm angle after calibration.
        """
        self._ensure_needle_safe_height()

        self._communicator.write_parameter(
            AutosamplerProtocol.ARM_ANGLE,
            CalibrationCodes.RECALIBRATE
        )
        self._logger.info("Calibrating arm rotation")

        self._wait_for_arm()
        return self.get_arm_angle()

    def abort_arm_movement(self) -> None:
        """Abort any ongoing arm movement."""
        self._communicator.write_parameter(
            AutosamplerProtocol.ARM_ANGLE,
            CalibrationCodes.ABORT
        )
        self._logger.info("Arm movement aborted")

    def _wait_for_arm(self) -> None:
        """Block until arm movement completes."""
        while self.is_arm_moving():
            time.sleep(self._POLL_INTERVAL_NORMAL)
        time.sleep(self._ARM_SETTLE_TIME)

        # Wait for sensor finding to complete
        while self._communicator.read_parameter(AutosamplerProtocol.ARM_ANGLE) == -200:
            time.sleep(self._POLL_INTERVAL_NORMAL)

    # =========================================================================
    # Tray Operations
    # =========================================================================

    def get_tray_angle(self) -> float:
        """
        Query current tray rotation angle in degrees.

        Returns:
            Tray angle in degrees (0.0 - 359.99), or status code.

        Raises:
            PositionError: If tray position is lost.
        """
        response = self._communicator.read_parameter(AutosamplerProtocol.TRAY_ANGLE)
        self._logger.debug(self._interpreter.interpret_tray_angle(response))

        if response == -100:
            raise PositionError("Tray position lost - calibration required")

        if 0 <= response <= 35999:
            return round(response / 100, 2)

        return response

    def is_tray_moving(self) -> bool:
        """
        Check if the tray is currently moving.

        Returns:
            True if tray is in motion.
        """
        response = self._communicator.read_parameter(AutosamplerProtocol.TRAY_ANGLE)
        return 2000000 <= response <= 2035999

    def is_tray_shaking(self) -> bool:
        """
        Check if the tray is currently shaking.

        Returns:
            True if tray is shaking.
        """
        response = self._communicator.read_parameter(AutosamplerProtocol.TRAY_ANGLE)
        return response == -300

    def move_tray_to_angle(self, angle: float, wait: bool = True) -> float:
        """
        Move tray to specified angle.

        Automatically moves needle to safe height before tray movement.

        Args:
            angle: Target angle in degrees (0.0 - 359.99).
            wait: If True, block until movement completes.

        Returns:
            Final tray angle in degrees.
        """
        self._validator.validate_tray_angle(angle)
        self._ensure_needle_safe_height()

        # Convert degrees to protocol units (degrees * 100)
        angle_units = int(round(angle, 2) * 100)

        self._communicator.write_parameter(AutosamplerProtocol.TRAY_ANGLE, angle_units)
        self._logger.debug(f"Moving tray to {angle:.2f} degrees")

        if wait:
            self._wait_for_tray()

        return self.get_tray_angle()

    def calibrate_tray(self) -> float:
        """
        Recalibrate the tray rotation axis.

        Returns:
            Final tray angle after calibration.
        """
        self._ensure_needle_safe_height()

        self._communicator.write_parameter(
            AutosamplerProtocol.TRAY_ANGLE,
            CalibrationCodes.RECALIBRATE
        )
        self._logger.info("Calibrating tray rotation")

        time.sleep(self._ARM_SETTLE_TIME)
        self._wait_for_tray()

        return self.get_tray_angle()

    def set_tray_type(self, tray_type: Union[TrayType, int]) -> int:
        """
        Set the tray type/configuration.

        Args:
            tray_type: TrayType enum or vial count (48, 96, or 384).

        Returns:
            Confirmation response.

        Raises:
            ProtocolError: If invalid tray type specified.
        """
        if isinstance(tray_type, TrayType):
            pass
        elif isinstance(tray_type, int):
            tray_mapping = {48: TrayType.VIALS_48, 96: TrayType.VIALS_96, 384: TrayType.VIALS_384}
            if tray_type not in tray_mapping:
                raise ProtocolError(
                    "Invalid tray type. Use 48, 96, or 384",
                    details={'provided': tray_type}
                )
            tray_type = tray_mapping[tray_type]

        response = self._communicator.write_parameter(
            AutosamplerProtocol.TRAY_TYPE,
            tray_type.value
        )
        self._logger.info(f"Tray type set to: {tray_type.name}")
        return response

    def _wait_for_tray(self) -> None:
        """Block until tray movement completes."""
        while self.is_tray_moving():
            time.sleep(self._POLL_INTERVAL_NORMAL)
        time.sleep(self._ARM_SETTLE_TIME)

        # Wait for sensor finding to complete
        while self._communicator.read_parameter(AutosamplerProtocol.TRAY_ANGLE) == -200:
            time.sleep(self._POLL_INTERVAL_NORMAL)

    # =========================================================================
    # Shaking Operations
    # =========================================================================

    def get_shaking_mode(self) -> int:
        """
        Query current shaking mode.

        Returns:
            Shaking mode (0=disabled, 1-3=mode number).
        """
        response = self._communicator.read_parameter(AutosamplerProtocol.SHAKING_MODE)
        mode_name = AutosamplerProtocol.SHAKING_MODE_RESPONSES.get(response, "Unknown")
        self._logger.debug(f"Shaking mode: {response} ({mode_name})")
        return response

    def set_shaking_mode(self, mode: Union[ShakingMode, int]) -> int:
        """
        Set the tray shaking mode.

        Args:
            mode: ShakingMode enum or integer (0-3).

        Returns:
            Confirmation response.
        """
        if isinstance(mode, ShakingMode):
            mode = mode.value

        if not 0 <= mode <= 3:
            raise ProtocolError(
                "Shaking mode must be 0-3",
                details={'provided': mode}
            )

        response = self._communicator.write_parameter(AutosamplerProtocol.SHAKING_MODE, mode)
        self._logger.debug(f"Shaking mode set to: {mode}")
        return response

    def disable_shaking(self) -> int:
        """
        Disable tray shaking.

        Returns:
            Confirmation response.
        """
        return self.set_shaking_mode(ShakingMode.DISABLED)

    def get_shaking_time(self) -> int:
        """
        Query configured shaking duration.

        Returns:
            Shaking time in seconds.
        """
        response = self._communicator.read_parameter(AutosamplerProtocol.SHAKING_TIME)
        self._logger.debug(f"Shaking time: {response} seconds")
        return response

    def set_shaking_time(self, seconds: int) -> int:
        """
        Set shaking duration.

        Args:
            seconds: Duration in seconds (0-10000).

        Returns:
            Confirmation response.
        """
        self._validator.validate_shaking_time(seconds)

        response = self._communicator.write_parameter(AutosamplerProtocol.SHAKING_TIME, seconds)
        self._logger.debug(f"Shaking time set to: {seconds} seconds")
        return response

    def shake_tray(self, duration_seconds: int, wait: bool = True) -> int:
        """
        Shake the tray for specified duration.

        Note:
            After shaking, the tray may auto-recalibrate (360° rotation).
            Needle is moved to safe height automatically.

        Args:
            duration_seconds: Shaking duration in seconds.
            wait: If True, block until shaking completes.

        Returns:
            Command state response.
        """
        self._validator.validate_shaking_time(duration_seconds)
        self._ensure_needle_safe_height()

        self.set_shaking_time(duration_seconds)

        response = self._communicator.write_parameter(
            AutosamplerProtocol.COMMAND_STATE,
            CommandState.SHAKING.value
        )

        state_name = AutosamplerProtocol.COMMAND_STATE_RESPONSES.get(response, "Unknown")
        self._logger.info(f"Shaking started, state: {state_name}")

        if response == CommandState.SHAKING.value:
            self._logger.debug(f"Shaking for {duration_seconds} seconds")
            if wait:
                time.sleep(duration_seconds)
                while self.is_tray_shaking():
                    time.sleep(self._POLL_INTERVAL_SLOW)
        else:
            self._logger.error("Failed to enter shaking mode")

        return response

    # =========================================================================
    # Combined Tray+Arm Operations
    # =========================================================================

    def get_tray_arm_position(self) -> int:
        """
        Query current tray/arm position.

        Returns:
            Position code (0=injection port, 1-384=vial number).

        Raises:
            PositionError: If positioning error occurred.
        """
        response = self._communicator.read_parameter(AutosamplerProtocol.MOVE_TRAY_AND_ARM)
        self._logger.debug(self._interpreter.interpret_tray_arm_position(response))

        if response == -1:
            raise PositionError("Vial positioning error")

        return response

    def is_tray_arm_moving(self) -> bool:
        """
        Check if tray and arm are currently moving.

        Returns:
            True if movement is in progress.
        """
        response = self.get_tray_arm_position()
        # Stationary positions: 0-96 (vials) or 5000-5005 (oil vials)
        if 0 <= response <= 9699 or 5000 <= response <= 5005:
            return False
        return True

    def move_tray_arm_to_vial(self, vial: int, wait: bool = True) -> int:
        """
        Move tray and arm to position needle over specified vial.

        Automatically moves needle to safe height before movement.

        Args:
            vial: Target vial number (1-384).
            wait: If True, block until movement completes.

        Returns:
            Final position code.
        """
        self._validator.validate_vial_number(vial)
        return self._move_tray_arm(vial, wait)

    def move_tray_arm_to_injection_port(self, wait: bool = True) -> int:
        """
        Move tray and arm to injection port position.

        Args:
            wait: If True, block until movement completes.

        Returns:
            Final position code.
        """
        return self._move_tray_arm(0, wait)

    def _move_tray_arm(self, position: int, wait: bool = True) -> int:
        """
        Internal method to move tray and arm.

        Args:
            position: Target position code.
            wait: If True, block until movement completes.

        Returns:
            Final position code.
        """
        self._ensure_needle_safe_height()

        self._communicator.write_parameter(AutosamplerProtocol.MOVE_TRAY_AND_ARM, position)
        self._logger.debug(f"Moving tray and arm to position: {position}")

        if wait:
            self._wait_for_tray_arm()

        return self.get_tray_arm_position()

    def _wait_for_tray_arm(self) -> None:
        """Block until tray/arm movement completes."""
        while self.is_tray_arm_moving():
            time.sleep(self._POLL_INTERVAL_NORMAL)
        time.sleep(self._MOVEMENT_SETTLE_TIME)

    # =========================================================================
    # Valve Operations
    # =========================================================================

    def get_valve_position(self) -> int:
        """
        Query current valve position.

        Returns:
            Valve position (1-5).

        Raises:
            PositionError: If valve position is unknown.
        """
        response = self._communicator.read_parameter(AutosamplerProtocol.VALVE_POSITION)
        position_name = AutosamplerProtocol.VALVE_POSITION_RESPONSES.get(response, "Unknown")
        self._logger.debug(f"Valve position: {response} ({position_name})")

        if response == -1:
            raise PositionError("Valve position unknown - calibration required")

        return response

    def is_valve_moving(self) -> bool:
        """
        Check if valve is currently moving.

        Returns:
            True if valve is in motion.
        """
        response = self.get_valve_position()
        return 20001 <= response <= 20005

    def move_valve_to_position(
        self,
        position: Union[ValvePosition, int],
        wait: bool = True
    ) -> int:
        """
        Move valve to specified position.

        Args:
            position: Target position (1-5) or ValvePosition enum.
            wait: If True, block until movement completes.

        Returns:
            Final valve position.
        """
        if isinstance(position, ValvePosition):
            position = position.value

        self._validator.validate_valve_position(position)

        self._communicator.write_parameter(AutosamplerProtocol.VALVE_POSITION, position)
        self._logger.debug(f"Moving valve to position: {position}")

        if wait:
            self._wait_for_valve()

        return self.get_valve_position()

    def calibrate_valve(self) -> int:
        """
        Recalibrate the valve.

        Returns:
            Final valve position after calibration.
        """
        self._communicator.write_parameter(
            AutosamplerProtocol.VALVE_POSITION,
            CalibrationCodes.RECALIBRATE_VALVE
        )
        self._logger.info("Calibrating valve")

        self._wait_for_valve()
        time.sleep(self._CALIBRATION_DELAY_VALVE)

        return self.get_valve_position()

    def _wait_for_valve(self) -> None:
        """Block until valve movement completes."""
        while self.is_valve_moving():
            time.sleep(self._POLL_INTERVAL_NORMAL)
        time.sleep(self._MOVEMENT_SETTLE_TIME)

    # =========================================================================
    # Plunger/Syringe Operations
    # =========================================================================

    def get_plunger_position(self) -> int:
        """
        Query current plunger position in microliters.

        Returns:
            Plunger position in uL.
        """
        response = self._communicator.read_parameter(AutosamplerProtocol.PLUNGER_POSITION)
        self._logger.debug(self._interpreter.interpret_plunger_position(response))
        return response

    def is_plunger_moving(self) -> bool:
        """
        Check if plunger is currently moving.

        Returns:
            True if plunger is in motion.
        """
        response = self.get_plunger_position()
        return response >= 20000

    def move_plunger_to_position(self, position_ul: int, wait: bool = True) -> int:
        """
        Move plunger to specified position.

        Args:
            position_ul: Target position in microliters (0-4100 for large syringe).
            wait: If True, block until movement completes.

        Returns:
            Final plunger position.
        """
        self._validator.validate_plunger_position(position_ul)

        self._communicator.write_parameter(AutosamplerProtocol.PLUNGER_POSITION, position_ul)
        self._logger.debug(f"Moving plunger to: {position_ul} uL")

        if wait:
            self._wait_for_plunger()

        return self.get_plunger_position()

    def zero_plunger(self, wait: bool = True) -> int:
        """
        Move plunger to zero position (empty).

        Args:
            wait: If True, block until movement completes.

        Returns:
            Final plunger position.
        """
        return self.move_plunger_to_position(0, wait)

    def calibrate_plunger(self) -> int:
        """
        Recalibrate the plunger to find zero position.

        Returns:
            Final plunger position after calibration.
        """
        self._communicator.write_parameter(
            AutosamplerProtocol.PLUNGER_POSITION,
            CalibrationCodes.RECALIBRATE_PLUNGER
        )
        self._logger.info("Calibrating plunger")

        time.sleep(self._CALIBRATION_DELAY_PLUNGER)
        return self.get_plunger_position()

    def stop_plunger(self) -> int:
        """
        Abort any ongoing plunger movement.

        Returns:
            Current plunger position.
        """
        self._communicator.write_parameter(
            AutosamplerProtocol.PLUNGER_POSITION,
            CalibrationCodes.ABORT_PLUNGER
        )
        self._logger.info("Plunger movement stopped")
        return self.get_plunger_position()

    def _wait_for_plunger(self) -> None:
        """Block until plunger movement completes."""
        while self.is_plunger_moving():
            time.sleep(self._POLL_INTERVAL_NORMAL)
        time.sleep(self._MOVEMENT_SETTLE_TIME)

    # =========================================================================
    # Flow Rate Configuration
    # =========================================================================

    def get_draw_flow_rate(self) -> int:
        """
        Query current draw (aspiration) flow rate.

        Returns:
            Flow rate in uL/min.
        """
        response = self._communicator.read_parameter(AutosamplerProtocol.PLUNGER_DRAW_FLOW_RATE)
        self._logger.debug(f"Draw flow rate: {response} uL/min")
        return response

    def set_draw_flow_rate(self, rate_ul_per_min: int) -> int:
        """
        Set the draw (aspiration) flow rate.

        Args:
            rate_ul_per_min: Flow rate in uL/min (1-48000).

        Returns:
            Confirmed flow rate.
        """
        self._validator.validate_flow_rate(rate_ul_per_min)

        response = self._communicator.write_parameter(
            AutosamplerProtocol.PLUNGER_DRAW_FLOW_RATE,
            int(rate_ul_per_min)
        )
        self._logger.debug(f"Draw flow rate set to: {rate_ul_per_min} uL/min")
        return self.get_draw_flow_rate()

    def get_refill_flow_rate(self) -> int:
        """
        Query current refill (dispense) flow rate.

        Returns:
            Flow rate in uL/min.
        """
        response = self._communicator.read_parameter(AutosamplerProtocol.PLUNGER_REFILL_FLOW_RATE)
        self._logger.debug(f"Refill flow rate: {response} uL/min")
        return response

    def set_refill_flow_rate(self, rate_ul_per_min: int) -> int:
        """
        Set the refill (dispense) flow rate.

        Args:
            rate_ul_per_min: Flow rate in uL/min (1-48000).

        Returns:
            Confirmed flow rate.
        """
        self._validator.validate_flow_rate(rate_ul_per_min)

        response = self._communicator.write_parameter(
            AutosamplerProtocol.PLUNGER_REFILL_FLOW_RATE,
            int(rate_ul_per_min)
        )
        self._logger.debug(f"Refill flow rate set to: {rate_ul_per_min} uL/min")
        return self.get_refill_flow_rate()

    # =========================================================================
    # Vial Number Configuration
    # =========================================================================

    def get_vial_number(self) -> int:
        """
        Query the configured target vial number.

        Returns:
            Vial number (1-384).
        """
        response = self._communicator.read_parameter(AutosamplerProtocol.VIAL_NUMBER)
        self._logger.debug(f"Vial number: {response}")
        return response

    def set_vial_number(self, vial: int) -> int:
        """
        Set the target vial number.

        Args:
            vial: Vial number (1-384).

        Returns:
            Confirmed vial number.
        """
        self._validator.validate_vial_number(vial)

        response = self._communicator.write_parameter(AutosamplerProtocol.VIAL_NUMBER, vial)
        self._logger.debug(f"Vial number set to: {vial}")
        return self.get_vial_number()

    # =========================================================================
    # Fan Control
    # =========================================================================

    def get_fan_speed(self) -> int:
        """
        Query current internal fan speed.

        Returns:
            Fan speed as percentage (0-100).
        """
        response = self._communicator.read_parameter(AutosamplerProtocol.INTERNAL_FAN_SPEED)
        self._logger.debug(f"Fan speed: {response}%")
        return response

    def set_fan_speed(self, speed_percent: int) -> int:
        """
        Set internal fan speed.

        Args:
            speed_percent: Speed as percentage (0-100). Recommended range: 50-100%.

        Returns:
            Confirmed fan speed.
        """
        self._validator.validate_fan_speed(speed_percent)

        response = self._communicator.write_parameter(
            AutosamplerProtocol.INTERNAL_FAN_SPEED,
            speed_percent
        )
        self._logger.debug(f"Fan speed set to: {speed_percent}%")
        return self.get_fan_speed()

    # =========================================================================
    # Calibration Utilities
    # =========================================================================

    def calibrate_all(self) -> None:
        """
        Perform full system calibration.

        Calibrates needle, arm, tray, valve, and plunger in safe order.
        """
        self._logger.info("Starting full system calibration")

        self.calibrate_needle()
        self.calibrate_arm()
        self.calibrate_tray()
        self.calibrate_valve()
        self.calibrate_plunger()

        self._logger.info("Full system calibration complete")


# =============================================================================
# Module Entry Point
# =============================================================================

if __name__ == "__main__":
    # Configure logging for demonstration
    logging.basicConfig(
        level=logging.DEBUG,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )

    # Example usage
    print("SiELC Alltesta Autosampler Driver")
    print("=" * 40)
    print("Import and use the Autosampler class:")
    print("  from autosampler import Autosampler")
    print("  sampler = Autosampler(port='COM3')")
    print("  sampler.get_firmware_version()")
