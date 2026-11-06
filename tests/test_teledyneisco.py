import pytest
from pylabdrivers.teledyneisco import TeledyneISCO, TeledyneISCOError

# Dummy serial for TeledyneISCO.
class DummySerial:
    def __init__(self, port, baudrate, bytesize, parity, stopbits, timeout):
        self.port = port
        self.is_open = True
        self.buffer = b""
        self.response = b"5.0\r\n"
    def write(self, data):
        self.buffer += data
    def readline(self):
        return self.response
    def close(self):
        self.is_open = False

@pytest.fixture(autouse=True)
def dummy_serial(monkeypatch):
    monkeypatch.setattr("pylabdrivers.teledyneisco.serial.Serial", DummySerial)

def test_initialize_set_flowrate_and_get_flowrate():
    pump = TeledyneISCO(port="COM_TEST", unit_id=6)
    pump.connect()
    pump.initialize()
    pump.set_flowrate(5.0)
    # Verify that something was written.
    assert pump.ser.buffer != b""
    # Now check that get_flowrate returns the dummy response.
    flowrate = pump.get_flowrate()
    assert flowrate == "5.0"
    pump.disconnect()
    assert pump.ser is None




