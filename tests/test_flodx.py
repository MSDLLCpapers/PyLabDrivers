import pytest
from pylabdrivers.flodx import FloDxPressureSensor, FloDxError

# Dummy serial for FloDxPressureSensor.
class DummySerial:
    def __init__(self, port, baudrate, bytesize, parity, stopbits, timeout):
        self.port = port
        self.is_open = True
    def write(self, data):
        pass
    def readline(self):
        # Return a dummy response where the third element is the pressure.
        return b"0, 0, 2.5\r\n"
    def close(self):
        self.is_open = False

@pytest.fixture(autouse=True)
def dummy_serial(monkeypatch):
    monkeypatch.setattr("pylabdrivers.flodx.serial.Serial", DummySerial)

def test_read_pressure():
    sensor = FloDxPressureSensor(port="COM_TEST")
    sensor.connect()
    pressure = sensor.read_pressure()
    assert pressure == 2.5
    sensor.disconnect()
    assert sensor.ser is None

