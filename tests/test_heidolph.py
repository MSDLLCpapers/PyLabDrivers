import pytest
from pylabdrivers.heidolph import HeidolphStirrer, HeidolphStirrerError

# Dummy serial for Heidolph Stirrer.
class DummySerial:
    def __init__(self, port, baudrate, bytesize, parity, stopbits, timeout):
        self.port = port
        self.is_open = True
        self.buffer = b""
        self.response = b"SET: 0000\r\n"  # Default response for set speed

    def write(self, data):
        self.buffer += data

    def readline(self):
        return self.response

    def close(self):
        self.is_open = False

@pytest.fixture(autouse=True)
def dummy_serial(monkeypatch):
    monkeypatch.setattr("pylabdrivers.heidolph.serial.Serial", DummySerial)

def test_connect_and_disconnect():
    stirrer = HeidolphStirrer(port="COM_TEST")
    stirrer.connect()
    assert stirrer.ser is not None
    stirrer.disconnect()
    assert stirrer.ser is None

def test_set_speed():
    stirrer = HeidolphStirrer(port="COM_TEST")
    stirrer.connect()
    response = stirrer.set_speed(50)
    assert "SET:" in response
    stirrer.disconnect()

def test_get_actual_speed():
    stirrer = HeidolphStirrer(port="COM_TEST")
    stirrer.connect()
    stirrer.ser.response = b"RPM: 1000\r\n"  # Mock response for actual speed
    actual_speed = stirrer.get_actual_speed()
    assert "RPM:" in actual_speed
    stirrer.disconnect()

def test_get_set_speed():
    stirrer = HeidolphStirrer(port="COM_TEST")
    stirrer.connect()
    stirrer.ser.response = b"SET: 0500\r\n"  # Mock response for set speed
    set_speed = stirrer.get_set_speed()
    assert "SET:" in set_speed
    stirrer.disconnect()

def test_get_torque():
    stirrer = HeidolphStirrer(port="COM_TEST")
    stirrer.connect()
    stirrer.ser.response = b"NCM: 200\r\n"  # Mock response for torque
    torque = stirrer.get_torque()
    assert "NCM:" in torque
    stirrer.disconnect()

def test_get_fault():
    stirrer = HeidolphStirrer(port="COM_TEST")
    stirrer.connect()
    stirrer.ser.response = b"FLT: None\r\n"  # Mock response for fault status
    fault_status = stirrer.get_fault()
    assert "FLT:" in fault_status
    stirrer.disconnect()

def test_get_device_info():
    stirrer = HeidolphStirrer(port="COM_TEST")
    stirrer.connect()
    stirrer.ser.response = b"HT:100P\r\n"  # Mock response for device info
    device_info = stirrer.get_device_info()
    assert "HT:" in device_info
    stirrer.disconnect()

def test_clear_error():
    stirrer = HeidolphStirrer(port="COM_TEST")
    stirrer.connect()
    stirrer.ser.response = b"Clear Error\r\n"  # Mock response for clearing error
    response = stirrer.clear_error()
    assert "Clear Error" in response
    stirrer.disconnect()

def test_disable_remote():
    stirrer = HeidolphStirrer(port="COM_TEST")
    stirrer.connect()
    stirrer.ser.response = b"Direct control\r\n"  # Mock response for disabling remote
    response = stirrer.disable_remote()
    assert "Direct control" in response
    stirrer.disconnect()

def test_calibrate_torque():
    stirrer = HeidolphStirrer(port="COM_TEST")
    stirrer.connect()
    stirrer.ser.response = b"Null reference\r\n"  # Mock response for calibrating torque
    response = stirrer.calibrate_torque()
    assert "Null reference" in response
    stirrer.disconnect()

def test_switch_on_gear_stage_II():
    stirrer = HeidolphStirrer(port="COM_TEST")
    stirrer.connect()
    stirrer.ser.response = b"A direction\r\n"  # Mock response for gear stage II
    response = stirrer.switch_on_gear_stage_II()
    assert "A direction" in response
    stirrer.disconnect()

def test_switch_on_gear_stage_I():
    stirrer = HeidolphStirrer(port="COM_TEST")
    stirrer.connect()
    stirrer.ser.response = b"B direction\r\n"  # Mock response for gear stage I
    response = stirrer.switch_on_gear_stage_I()
    assert "B direction" in response
    stirrer.disconnect()

def test_stop_stirrer():
    stirrer = HeidolphStirrer(port="COM_TEST")
    stirrer.connect()
    stirrer.ser.response = b"R0000\r\nSet:0"  # Mock response for stopping stirrer
    response = stirrer.stop_stirrer()
    assert "Set:0" in response
    stirrer.disconnect()

def test_write_command_error():
    stirrer = HeidolphStirrer(port="COM_TEST")
    stirrer.connect()
    stirrer.ser.is_open = False  # Simulate closed port
    with pytest.raises(HeidolphStirrerError, match="Serial port is not open."):
        stirrer.write_command("R0000")
    stirrer.disconnect()

