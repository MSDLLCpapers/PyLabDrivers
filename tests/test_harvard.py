import pytest
from pylabdrivers.harvard import HarvardSyringePump, HarvardError
import re

# Dummy serial for HarvardSyringePump.
class DummySerial:
    def __init__(self, port, baudrate, bytesize, parity, stopbits, timeout):
        self.port = port
        self.is_open = True
        self.buffer = b""
    def write(self, data):
        self.buffer += data
    def read(self, size):
        # Return a dummy response that includes a colon and a number.
        return b"Rate: 10.0\r\n"
    def close(self):
        self.is_open = False

@pytest.fixture(autouse=True)
def dummy_serial(monkeypatch):
    monkeypatch.setattr("pylabdrivers.harvard.serial.Serial", DummySerial)

def test_set_syringe_diameter():
    pump = HarvardSyringePump(port="COM_TEST")
    pump.connect()
    pump.set_syringe_diameter(10.0)
    # Check that the command to set the diameter was written.
    assert b'10.0' in pump.ser.buffer
    pump.disconnect()
    assert pump.ser is None

def test_get_current_rate():
    pump = HarvardSyringePump(port="COM_TEST")
    pump.connect()
    rate = pump.get_current_rate()
    # The dummy returns "Rate: 10.0", so we expect 10.0.
    assert rate == 10.0
    pump.disconnect()

