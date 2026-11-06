import pytest
from pylabdrivers.azuraknauer_analog import KnauerAzuraPump
import nidaqmx.errors

# Dummy task to simulate NI-DAQmx Task behavior.
class DummyAOChannels:
    def __init__(self, task):
        self.task = task
    def add_ao_voltage_chan(self, channel, min_val, max_val):
        self.task.ao_channels_added = True

class DummyTask:
    def __init__(self):
        self.ao_channels = DummyAOChannels(self)
        self.ao_channels_added = False
        self.closed = False
        self.value_written = None
    def write(self, value):
        self.value_written = value
    def close(self):
        self.closed = True

@pytest.fixture(autouse=True)
def dummy_task(monkeypatch):
    monkeypatch.setattr("pylabdrivers.azuraknauer_analog.nidaqmx.Task", lambda: DummyTask())

def test_set_flowrate():
    pump = KnauerAzuraPump(
        device_name="Dev1",
        ttl_port=0,
        ttl_line=0,
        analog_out_channel="Dev1/ao0",
        pump_head_type='10ml',
    )
    pump.set_flowrate(2.0)
    # Since 1V corresponds to 1 ml/min, we expect the written value to be 5.0
    assert pump.analog_task.value_written == 2.0286
    pump.close()
    assert pump.analog_task.closed


