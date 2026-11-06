import pytest
from pylabdrivers.teledynereaxus import TeledyneM1Reaxus, TeledyneM1ReaxusError

# Dummy serial class for Teledyne Reaxus M1 Class pump.
class DummySerial:
    def __init__(self, port, baudrate, bytesize, parity, stopbits, timeout):
        self.port = port
        self.baudrate = baudrate
        self.bytesize = bytesize
        self.parity = parity
        self.stopbits = stopbits
        self.timeout = timeout
        self.is_open = True
        self.buffer = b""
    def write(self, data):
        self.buffer += data
    def read_until(self, terminator):
        # Simulate a response that ends with '/'.
        return b"OK,ID:TEST/"
    def close(self):
        self.is_open = False

@pytest.fixture(autouse=True)
def dummy_serial_monkeypatch(monkeypatch):
    monkeypatch.setattr("pylabdrivers.teledynereaxus.serial.Serial", DummySerial)

def test_get_id():
    pump = TeledyneM1Reaxus(port="COM7")
    pump.connect()
    response = pump.get_id()
    assert "OK" in response
    pump.disconnect()



