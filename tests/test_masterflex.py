import pytest
from pylabdrivers.masterflex import Masterflex, MasterflexConnectionError

# Dummy classes for mocking nidaqmx behavior
class DummyAOChannels:
    def add_ao_voltage_chan(self, ao_channel):
        print(f"Analog Output Channel {ao_channel} added.")

class DummyDOChannels:
    def add_do_chan(self, dio_channel, line_grouping=None):
        print(f"DIO Channel {dio_channel} added.")

class DummyTask:
    def __init__(self):
        self.value_written = []  # Store a list of values written
        self.closed = False
        self.ao_channels = DummyAOChannels()
        self.do_channels = DummyDOChannels()

    def write(self, value):
        self.value_written.append(value)  # Store the last value written

    def close(self):
        self.closed = True


@pytest.fixture(autouse=True)
def mock_nidaqmx(monkeypatch):
    # Mock the nidaqmx.Task to use our DummyTask class
    monkeypatch.setattr("pylabdrivers.masterflex.nidaqmx.Task", DummyTask)


def test_connect():
    pump = Masterflex(ao_channel="Dev1/ao0", dio_channel="Dev1/port0/line0", max_flowrate=2000)
    pump.connect()
    assert pump.ao_task is not None
    assert pump.dio_task is not None

    pump.disconnect()
    assert pump.ao_task is None
    assert pump.dio_task is None


def test_set_flowrate():
    pump = Masterflex(ao_channel="Dev1/ao0", dio_channel="Dev1/port0/line0", max_flowrate=2000)
    pump.connect()

    flowrate = 1000.0
    pump.set_flowrate(flowrate)
    expected_voltage = (flowrate / pump.max_flowrate) * 10.0
    assert pump.ao_task.value_written[-1] == expected_voltage  # Check the last voltage written

    pump.disconnect()


def test_run_and_stop_pump():
    pump = Masterflex(ao_channel="Dev1/ao0", dio_channel="Dev1/port0/line0", max_flowrate=2000)
    pump.connect()

    pump.run_pump()
    assert pump.dio_task.value_written[-1] == [False]  # Pump should be running (output low)

    pump.stop_pump()
    assert pump.dio_task.value_written[-1] == [True]  # Pump should be stopped (output high)

    pump.disconnect()


def test_invalid_flowrate():
    pump = Masterflex(ao_channel="Dev1/ao0", dio_channel="Dev1/port0/line0", max_flowrate=2000)
    pump.connect()

    with pytest.raises(ValueError):
        pump.set_flowrate(2500.0)  # Exceeding max flowrate

    pump.disconnect()


