import pytest
from unittest.mock import MagicMock, patch
from pylabdrivers.bk9200powersupply import BK9200PowerSupply

@pytest.fixture
def power_supply():
    """Fixture to create a mocked BK9200PowerSupply instance."""
    # Patch the ResourceManager in the pyvisa module
    with patch('pyvisa.ResourceManager') as mock_resource_manager:
        # Create an instance of the power supply
        ps = BK9200PowerSupply(device_spec="ASRL6::INSTR")
        ps.device = MagicMock()  # Mock the device object
        ps.connect()  # Call the connect method to ensure it's set up correctly
        yield ps  # Provide the mocked instance for tests

def test_connect(power_supply):
    """Test connection to the power supply."""
    power_supply.connect()
    assert power_supply.device is not None

def test_set_voltage(power_supply):
    """Test setting voltage."""
    power_supply.send_command = MagicMock()  # Mock send_command method    
    power_supply.set_voltage(5)

    power_supply.send_command.assert_called_once_with("VOLTage:LEVel 5")

def test_set_current(power_supply):
    """Test setting current."""
    power_supply.send_command = MagicMock()  # Mock send_command method    
    power_supply.set_current(2)

    power_supply.send_command.assert_called_once_with("CURRent:LEVel 2")

def test_measure_voltage(power_supply):
    """Test measuring voltage."""
    power_supply.read_response = MagicMock(return_value='5.0')  # Mock read_response
    voltage = power_supply.measure_voltage()

    assert voltage == 5.0
    power_supply.read_response.assert_called_once_with("MEAS:VOLT?")

def test_measure_current(power_supply):
    """Test measuring current."""
    power_supply.read_response = MagicMock(return_value='2.0')  # Mock read_response
    current = power_supply.measure_current()

    assert current == 2.0
    power_supply.read_response.assert_called_once_with("MEAS:CURR?")

def test_measure_power(power_supply):
    """Test measuring power."""
    power_supply.read_response = MagicMock(return_value='10.0')  # Mock read_response
    power = power_supply.measure_power()

    assert power == 10.0
    power_supply.read_response.assert_called_once_with("MEAS:POWer?")
