import pytest
import struct
from pylabdrivers.watlowf4t import WatlowF4TController

# Dummy Modbus client for WatlowF4T.
class DummyModbusClient:
    def __init__(self, host, port):
        self.host = host
        self.port = port
        self.opened = False
        self.registers = {}
    def open(self):
        self.opened = True
        return True
    def close(self):
        self.opened = False
    def write_multiple_registers(self, address, registers):
        self.registers[address] = registers
        return True
    def read_holding_registers(self, address, count):
        # Simulate a float value in Fahrenheit.
        # For example, let’s simulate 77°F (which is 25°C) in 32-bit float.
        float_val = 77.0
        packed = struct.pack('<f', float_val)
        combined_int = int.from_bytes(packed, byteorder='little')
        reg1 = combined_int & 0xFFFF
        reg2 = (combined_int >> 16) & 0xFFFF
        return [reg1, reg2]

@pytest.fixture(autouse=True)
def dummy_modbus(monkeypatch):
    monkeypatch.setattr("pylabdrivers.watlowf4t.ModbusClient", DummyModbusClient)

def test_write_and_read_temperature_setpoint():
    controller = WatlowF4TController("192.168.0.220", 502)
    controller.connect()
    # Write a setpoint of 25°C.
    controller.write_temperature_setpoint(loop=1, celsius_setpoint=25.0)
    # When reading the setpoint, the dummy returns registers corresponding to 77°F,
    # which converts back to approximately 25°C.
    setpoint = controller.read_temperature_setpoint(loop=1)
    assert abs(setpoint - 25.0) < 0.1
    # Also test reading the actual temperature.
    actual_temp = controller.read_actual_temperature(loop=1)
    assert abs(actual_temp - 25.0) < 0.1
    controller.disconnect()



