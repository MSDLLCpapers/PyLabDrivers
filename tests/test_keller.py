import pytest
from pylabdrivers.keller_lex1 import KellerLex1, KellerProtocolError

# Dummy class to simulate KellerProtocol behavior
class DummyKellerProtocol:
    def __init__(self, port, baud_rate, timeout, echo):
        self.port = port
        self.baud_rate = baud_rate
        self.timeout = timeout
        self.echo = echo
        self.address = None

    def f48(self, address):
        """Simulate initialization and return firmware version."""
        return "Firmware v1.0"

    def f69(self, address):
        """Simulate getting the serial number."""
        return 123456

    def f66(self, old_address, new_address):
        """Simulate changing the device address."""
        if new_address < 1 or new_address > 255:
            raise KellerProtocolError("Invalid address")
        self.address = new_address
        return new_address

    def f73(self, address, channel):
        """Simulate measuring pressure or temperature."""
        if channel == 1:  # P1
            return 101.325  # Simulated pressure value in kPa
        elif channel == 4:  # TOB1
            return 25.0  # Simulated temperature value in °C
        else:
            raise KellerProtocolError("Invalid channel")

@pytest.fixture(autouse=True)
def dummy_keller_protocol(monkeypatch):
    monkeypatch.setattr("keller_protocol.keller_protocol.KellerProtocol", DummyKellerProtocol)

def test_initialization():
    sensor = KellerLex1(port="COM_TEST", baud_rate=9600, address=1, timeout=1)
    assert sensor.get_address() == 1

def test_get_serial():
    sensor = KellerLex1(port="COM_TEST", baud_rate=9600, address=1, timeout=1)
    serial_number = sensor.get_serial()
    assert serial_number == 123456

def test_set_address():
    sensor = KellerLex1(port="COM_TEST", baud_rate=9600, address=1, timeout=1)
    new_address = sensor.set_address(2)
    assert new_address == 2
    assert sensor.get_address() == 2

def test_set_address_invalid():
    sensor = KellerLex1(port="COM_TEST", baud_rate=9600, address=1, timeout=1)
    with pytest.raises(KellerProtocolError, match="Invalid address"):
        sensor.set_address(256)  # Invalid address

def test_measure_p1():
    sensor = KellerLex1(port="COM_TEST", baud_rate=9600, address=1, timeout=1)
    pressure = sensor.measure_p1()
    assert pressure == 101.325

def test_measure_tob1():
    sensor = KellerLex1(port="COM_TEST", baud_rate=9600, address=1, timeout=1)
    temperature = sensor.measure_tob1()
    assert temperature == 25.0

def test_measure_invalid_channel():
    sensor = KellerLex1(port="COM_TEST", baud_rate=9600, address=1, timeout=1)
    with pytest.raises(KellerProtocolError, match="Invalid channel"):
        sensor.bus.f73(sensor.get_address(), 99)  # Invalid channel


