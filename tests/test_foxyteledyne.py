import pytest
from pylabdrivers.foxyteledyne import FoxyFractionCollector, FoxyError


class DummySerial:
    """Minimal serial stub for unit testing."""

    def __init__(self, port, baudrate, bytesize, parity, stopbits, timeout):
        self.port = port
        self.is_open = True
        self.timeout = timeout
        self.buffer = b""
        self._response = b""

    def write(self, data):
        self.buffer += data

    def readline(self):
        return self._response

    def reset_output_buffer(self):
        pass

    def close(self):
        self.is_open = False


@pytest.fixture
def foxy(monkeypatch):
    monkeypatch.setattr("pylabdrivers.foxyteledyne.serial.Serial", DummySerial)
    collector = FoxyFractionCollector(port="COM_TEST", baudrate=9600, model="R2")
    collector.connect()
    return collector


# --- Connection ---

def test_connect_disconnect(foxy):
    assert foxy.ser is not None
    assert foxy.ser.is_open
    foxy.disconnect()
    assert foxy.ser is None


def test_connect_idempotent(foxy):
    original_ser = foxy.ser
    foxy.connect()  # Should not open a second port
    assert foxy.ser is original_ser


def test_not_connected_raises():
    collector = FoxyFractionCollector(port="COM_TEST")
    with pytest.raises(FoxyError, match="not open"):
        collector.remote_mode()


# --- Command writing ---

def test_remote_mode_sends_command(foxy):
    foxy.remote_mode()
    assert b"REMOTE\r" in foxy.ser.buffer


def test_local_mode_sends_command(foxy):
    foxy.local_mode()
    assert b"LOCAL\r" in foxy.ser.buffer


def test_run_sends_command(foxy):
    foxy.run()
    assert b"RUN\r" in foxy.ser.buffer


def test_stop_sends_command(foxy):
    foxy.stop()
    assert b"STOP\r" in foxy.ser.buffer


def test_home_sends_command(foxy):
    foxy.home()
    assert b"HOME\r" in foxy.ser.buffer


# --- Tube / rack targeting ---

def test_goto_tube_sends_correct_command(foxy):
    foxy.goto_tube(5)
    assert b"TUBE=5\r" in foxy.ser.buffer


def test_goto_tube_invalid_raises(foxy):
    with pytest.raises(FoxyError):
        foxy.goto_tube(0)


def test_set_rack_sends_command(foxy):
    foxy.set_rack(1)
    assert b"RACK=1\r" in foxy.ser.buffer


def test_set_rack_2_on_r1_raises():
    collector = FoxyFractionCollector(port="COM_TEST", model="R1")
    with pytest.raises(FoxyError, match="not available on Foxy R1"):
        collector.set_rack(2)


def test_set_rack_invalid_number_raises(foxy):
    with pytest.raises(FoxyError):
        foxy.set_rack(3)


def test_goto_tube_on_rack(foxy):
    foxy.goto_tube_on_rack(rack=1, tube_number=5)
    assert b"RTUBE=1005\r" in foxy.ser.buffer


def test_goto_tube_on_rack_invalid_tube_raises(foxy):
    with pytest.raises(FoxyError):
        foxy.goto_tube_on_rack(rack=1, tube_number=0)


# --- Valve ---

def test_set_valve_collect(foxy):
    foxy.set_valve_collect()
    assert b"VALVE=1\r" in foxy.ser.buffer


def test_set_valve_waste(foxy):
    foxy.set_valve_waste()
    assert b"VALVE=0\r" in foxy.ser.buffer


def test_get_valve_state(foxy):
    foxy.ser._response = b"VALVE=1\r\n"
    assert foxy.get_valve_state() == 1


# --- Status ---

def test_status_returns_int(foxy):
    foxy.ser._response = b"STATUS=0\r\n"
    assert foxy.status() == 0


def test_status_problem_response_raises(foxy):
    foxy.ser._response = b"PROBLEM=3\r\n"
    with pytest.raises(FoxyError, match="Instrument reported error"):
        foxy.status()


# --- Identify ---

def test_identify(foxy):
    foxy.ser._response = b"SERIES=3870-010, FoxyR2\r\n"
    result = foxy.identify()
    assert "FoxyR2" in result


# --- Rack type ---

def test_set_rack_type_sends_command(foxy):
    foxy.set_rack_type(rack=1, rack_type=1)
    assert b"R1TYPE=1\r" in foxy.ser.buffer


def test_set_rack_type_invalid_type_raises(foxy):
    with pytest.raises(FoxyError, match="Invalid rack type"):
        foxy.set_rack_type(rack=1, rack_type=99)


def test_get_rack_type(foxy):
    foxy.ser._response = b"R1TYPE=2\r\n"
    assert foxy.get_rack_type(rack=1) == 2


# --- Fraction program ---

def test_set_fraction_type_invalid_raises(foxy):
    with pytest.raises(FoxyError):
        foxy.set_fraction_type(ftype=4)


def test_set_fraction_size_sends_command(foxy):
    foxy.set_fraction_size(size=30)
    assert b"FSIZE=30\r" in foxy.ser.buffer


def test_set_program_out_of_range_raises(foxy):
    with pytest.raises(FoxyError):
        foxy.set_program(0)
    with pytest.raises(FoxyError):
        foxy.set_program(9)


# --- Parse helper ---

def test_parse_key_value_bad_format_raises(foxy):
    with pytest.raises(FoxyError, match="Unexpected response format"):
        FoxyFractionCollector._parse_key_value("NOEQUALS", "STATUS")


def test_parse_key_value_wrong_key_raises(foxy):
    with pytest.raises(FoxyError, match="Unexpected response key"):
        FoxyFractionCollector._parse_key_value("TUBE=5", "RACK")
