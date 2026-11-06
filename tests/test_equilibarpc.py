import pytest
from pylabdrivers.equilibarpc import Equilibar, EquilibarError

# Dummy serial class for Equilibar.
class DummySerial:
    def __init__(self, port, baudrate, bytesize, parity, stopbits, timeout):
        self.port = port
        self.is_open = True
        self.written = []
    def write(self, data):
        self.written.append(data)
    def readline(self):
        return b"A 100.0\r\n"
    def close(self):
        self.is_open = False

@pytest.fixture(autouse=True)
def dummy_serial(monkeypatch):
    monkeypatch.setattr("pylabdrivers.equilibarpc.serial.Serial", DummySerial)

def test_set_setpoint_and_get_response():
    eq = Equilibar(port="COM_TEST")
    eq.connect()
    eq.set_setpoint(50.0)
    response = eq.get_response()
    assert "100.0" in response
    eq.disconnect()
    assert eq.ser is None  # Change this line to check for None instead of is_open

