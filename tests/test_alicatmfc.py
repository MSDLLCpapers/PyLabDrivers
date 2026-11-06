import pytest 
from pylabdrivers.alicatmfc import AlicatMFC, AlicatError

# A dummy serial class that mimics pyserial behavior.
class DummySerial:
    def __init__(self, port, baudrate, bytesize, parity, stopbits, timeout):
        self.port = port
        self.baudrate = baudrate
        self.is_open = True
        self.written = []
    def write(self, data):
        self.written.append(data)
    def readline(self):
        # Return a dummy response where the fourth element is the actual flow rate.
        # For example, "A 0 0 5.0 0" so that index 3 (zero-based) is "5.0"
        return b"A 0 0 5.0 0\r\n"
    def close(self):
        self.is_open = False

# Replace serial.Serial in the alicatmfc module with our dummy.
@pytest.fixture(autouse=True)
def dummy_serial(monkeypatch):
    monkeypatch.setattr("pylabdrivers.alicatmfc.serial.Serial", DummySerial)

def test_connect_poll_and_disconnect():
    mfc = AlicatMFC(port="COM_TEST")
    mfc.connect()
    # Make sure we have a “connection”
    assert mfc.ser is not None
    # When polling the device, the dummy returns a response whose fourth element is 5.0.
    flow_rate = mfc.poll_data()
    assert flow_rate == 5.0
    mfc.disconnect()
    assert mfc.ser is None or not mfc.ser.is_open

def test_send_command_failure(monkeypatch):
    # Simulate an error during write by replacing the Serial object with one that fails on write.
    class DummySerialFail:
        def __init__(self, port, baudrate, bytesize, parity, stopbits, timeout):
            self.port = port
            self.is_open = True
        def write(self, data):
            raise Exception("Write error")
        def close(self):
            self.is_open = False

    monkeypatch.setattr("pylabdrivers.alicatmfc.serial.Serial", DummySerialFail)
    mfc = AlicatMFC(port="COM_FAIL")
    mfc.connect()
    with pytest.raises(AlicatError):
        mfc.send_command("S1")
    mfc.disconnect()




