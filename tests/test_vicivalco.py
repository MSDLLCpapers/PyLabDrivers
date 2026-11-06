import pytest
from pylabdrivers.vicivalco import VICI, ValcoValveError

# Dummy serial for VICI.
class DummySerial:
    def __init__(self, port, baudrate, bytesize, parity, stopbits, timeout):
        self.port = port
        self.is_open = True
        self.buffer = b""
        self.response = b"STAT: OK\r\n"
    def write(self, data):
        self.buffer += data
    def readline(self):
        return self.response
    def close(self):
        self.is_open = False

@pytest.fixture(autouse=True)
def dummy_serial(monkeypatch):
    monkeypatch.setattr("pylabdrivers.vicivalco.serial.Serial", DummySerial)

def test_switch_and_get_status():
    valve = VICI(port="COM_TEST")
    valve.connect()
    valve.switch(1)
    status = valve.get_status()
    assert "OK" in status
    valve.disconnect()
    assert valve.ser is None


