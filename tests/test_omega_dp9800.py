import pytest
from unittest.mock import patch, MagicMock
from pylabdrivers.omega_dp9800 import DP9800


@pytest.fixture
def omega_dp9800():
    """Fixture to create a DP9800 instance with mocked serial."""
    with patch('pylabdrivers.omega_dp9800.serial.Serial') as mock_serial:
        # Setup the mock serial object
        mock_serial_instance = MagicMock()
        mock_serial_instance.is_open = True  # Set is_open to True
        mock_serial.return_value = mock_serial_instance
        device = DP9800(port="COM10", baudrate=38400, timeout=2.0)
        device.connect()
        yield device


def test_connect(omega_dp9800):
    """Test the connection to the Omega DP9800 device."""
    try:
        omega_dp9800.connect()
        assert omega_dp9800.serial.is_open is True  # Check that the connection is open
    except Exception as e:
        pytest.fail(f"Failed to connect to DP9800: {e}")


def test_read_all_temperatures(omega_dp9800):
    """Test reading all temperatures from the Omega DP9800 device."""
    # Mock the serial response for reading all temperatures
    mock_response = "STX S 25.0 26.0 27.0 28.0 29.0 30.0 31.0 32.0 ETX"
    omega_dp9800.serial.readline.return_value.decode.return_value = mock_response

    # Attempt to read all temperatures
    temperatures = omega_dp9800.read_all_temperatures()

    assert len(temperatures) == 8  # Ensure we got 8 temperatures
    assert temperatures == [25.0, 26.0, 27.0, 28.0, 29.0, 30.0, 31.0, 32.0]  # Check expected values


if __name__ == "__main__":
    pytest.main()

