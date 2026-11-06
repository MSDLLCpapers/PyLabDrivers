import pytest
from pylabdrivers.azuraknauer_serial import AzuraKnauerPump, AzuraKnauerPumpError

# Dummy serial class to simulate serial.Serial behavior for the serial driver.
class DummySerial:
    def __init__(self, port, baudrate, bytesize, parity, stopbits, timeout, rtscts, xonxoff):
        self.port = port
        self.baudrate = baudrate
        self.bytesize = bytesize
        self.parity = parity
        self.stopbits = stopbits
        self.timeout = timeout
        self.rtscts = rtscts
        self.xonxoff = xonxoff
        self.is_open = True
        self.buffer = b""
    def write(self, data):
        self.buffer += data
    def readline(self):
        # Simulate responses based on written data.
        if b"FLOW:" in self.buffer:
            return b"25000\r\n"
        elif b"PRESSURE:" in self.buffer:
            return b"100\r\n"
        elif b"HEADTYPE:" in self.buffer:
            return b"50\r\n"
        else:
            return b"0\r\n"
    def close(self):
        self.is_open = False

@pytest.fixture(autouse=True)
def dummy_serial_monkeypatch(monkeypatch):
    monkeypatch.setattr("pylabdrivers.azuraknauer_serial.serial.Serial", DummySerial)

def test_set_and_get_flow():
    pump = AzuraKnauerPump(port="COM16", xonxoff=True)
    pump.connect()
    pump.set_flow(25000)
    flow = pump.get_flow()
    assert flow == 25000.0
    pump.disconnect()

def test_get_pressure():
    pump = AzuraKnauerPump(port="COM16", xonxoff=True)
    pump.connect()
    pressure = pump.get_pressure()
    assert pressure == 100.0
    pump.disconnect()

