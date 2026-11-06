from typing import Optional

try:
    from softcheck.logic import Com
    from softcheck.pb_commands import PbCom
except ImportError:
    # pySoftcheck is optional so the other PyLabDrivers drivers import without it.
    Com = None
    PbCom = None

PYSOFTCHECK_URL = (
    "https://www.huber-usa.com/fileadmin/user_upload/huber-online.com/"
    "Downloads/Software/pysoftcheck-3.0.0-py3-none-any.whl"
)


class HuberPilotOneError(Exception):
    """Custom exception class for Huber Pilot ONE chiller errors."""
    pass


class HuberPilotOne:
    """
    Driver for Huber laboratory chillers equipped with a Pilot ONE controller,
    using the pySoftcheck library for serial communication.

    The Pilot ONE controller uses a process-bus (PB) protocol where values
    are transmitted as integers scaled by 100 (e.g., 25.00 C = 2500).

    Prerequisites:
        pySoftcheck is distributed by Huber (https://www.huber-online.com) and
        is not included in PyLabDrivers. Download the wheel from Huber and
        install it before using this driver:
            https://www.huber-usa.com/fileadmin/user_upload/huber-online.com/Downloads/Software/pysoftcheck-3.0.0-py3-none-any.whl
            pip install pysoftcheck-3.0.0-py3-none-any.whl

    Typical usage:
        chiller = HuberPilotOne(port="COM16")
        chiller.connect()
        chiller.set_temperature(25.0)
        temp = chiller.get_temperature()
        print(f"Actual temperature: {temp} C")
        chiller.disconnect()
    """

    # PB register addresses
    _REG_SETPOINT = 0
    _REG_ACTUAL_TEMP = 7

    def __init__(
        self,
        port: str,
        baudrate: int = 9600,
        timeout: float = 2.5,
        address: int = 1,
    ):
        """
        Initialize the Huber Pilot ONE chiller driver.

        Parameters
        ----------
        port : str
            Serial port name (e.g., "COM16" or "/dev/ttyUSB0").
        baudrate : int, optional
            Serial baud rate. Default is 9600.
        timeout : float, optional
            Communication timeout in seconds. Default is 2.5.
        address : int, optional
            PB device address. Default is 1.
        """
        self.port = port
        self.baudrate = baudrate
        self.timeout = timeout
        self.address = address
        self._com: Optional[Com] = None
        self._pb: Optional[PbCom] = None

    def connect(self) -> None:
        """
        Open the serial connection to the Huber chiller.

        Raises
        ------
        HuberPilotOneError
            If the connection cannot be established.
        """
        if self._com is not None:
            return

        if Com is None or PbCom is None:
            raise HuberPilotOneError(
                "pySoftcheck is not installed. Download it from Huber "
                f"({PYSOFTCHECK_URL}) and install it with pip."
            )

        try:
            self._com = Com("serial", self.timeout, 1)
            self._com.open(self.port, self.baudrate)
            self._pb = PbCom(self._com, self.address)
        except Exception as e:
            self._com = None
            self._pb = None
            raise HuberPilotOneError(
                f"Failed to connect to Huber chiller on {self.port}: {e}"
            ) from e

    def disconnect(self) -> None:
        """
        Close the serial connection to the Huber chiller.

        Raises
        ------
        HuberPilotOneError
            If an error occurs while closing the connection.
        """
        if self._com is not None:
            try:
                self._com.close()
            except Exception as e:
                raise HuberPilotOneError(
                    f"Error closing connection on {self.port}: {e}"
                ) from e
            finally:
                self._com = None
                self._pb = None

    def __enter__(self):
        """Context manager entry: open the connection."""
        self.connect()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit: close the connection."""
        self.disconnect()

    def _ensure_connected(self) -> None:
        """Ensure the connection is open."""
        if self._pb is None:
            raise HuberPilotOneError("Not connected. Call connect() first.")

    def set_temperature(self, setpoint_celsius: float) -> float:
        """
        Set the temperature setpoint on the chiller.

        Parameters
        ----------
        setpoint_celsius : float
            Target temperature in degrees Celsius.

        Returns
        -------
        float
            Confirmed setpoint in degrees Celsius (read back from device).

        Raises
        ------
        HuberPilotOneError
            If the command fails or communication error occurs.
        """
        self._ensure_connected()
        try:
            self._pb.send(self._REG_SETPOINT, int(setpoint_celsius * 100))
            confirmed = self._pb.request_echo(self._REG_SETPOINT)
            return confirmed / 100.0
        except Exception as e:
            raise HuberPilotOneError(
                f"Error setting temperature to {setpoint_celsius} C: {e}"
            ) from e

    def get_setpoint(self) -> float:
        """
        Read the current temperature setpoint from the chiller.

        Returns
        -------
        float
            Current setpoint in degrees Celsius.

        Raises
        ------
        HuberPilotOneError
            If the read fails.
        """
        self._ensure_connected()
        try:
            value = self._pb.request_echo(self._REG_SETPOINT)
            return value / 100.0
        except Exception as e:
            raise HuberPilotOneError(f"Error reading setpoint: {e}") from e

    def get_temperature(self) -> float:
        """
        Read the actual bath temperature from the chiller.

        Returns
        -------
        float
            Actual temperature in degrees Celsius.

        Raises
        ------
        HuberPilotOneError
            If the read fails.
        """
        self._ensure_connected()
        try:
            value = self._pb.request_echo(self._REG_ACTUAL_TEMP)
            return value / 100.0
        except Exception as e:
            raise HuberPilotOneError(f"Error reading temperature: {e}") from e
