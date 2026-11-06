import pytest
from pylabdrivers.milliGAT import MilliGAT

# Dummy serial for MilliGAT.
class DummySerial:
    def __init__(self, port, baudrate, parity, stopbits, bytesize):
        self.port = port
        self.is_open = True
        self.buffer = b""
    def write(self, data):
        self.buffer += data
    def close(self):
        self.is_open = False

@pytest.fixture(autouse=True)
def dummy_serial(monkeypatch):
    monkeypatch.setattr("pylabdrivers.milliGAT.serial.Serial", DummySerial)

def test_set_flowrate_continuous():
    pump = MilliGAT(port="COM_TEST", device_name="A", EU=13430)
    pump.connect()
    pump.set_flowrate_continuous(5)
    # We expect a command containing "ASL=" (for example) to have been written.
    assert b"ASL=" in pump.ser.buffer
    pump.stop()
    pump.disconnect()
    assert pump.ser is None

