import pytest
from pylabdrivers.sielc_alltesta_autosampler import (
    Autosampler,
    AutosamplerError,
    ProtocolError,
    PositionError,
    CalibrationError,
    MovementError,
    SerialCommunicator,
    AutosamplerProtocol,
    TrayType,
    ValvePosition,
    ShakingMode,
    CommandState,
    NeedlePosition,
    PlungerLimits,
    TrayLimits,
    ArmLimits,
)


# =============================================================================
# Stubs / helpers
# =============================================================================

class DummySerial:
    """Minimal ftdi_serial.Serial stub."""

    def __init__(self, port, baudrate=115200):
        self.port = port
        self.baudrate = baudrate
        self._response = b""
        self.sent = []

    def request(self, data: bytes) -> bytes:
        self.sent.append(data)
        return self._response

    def disconnect(self):
        pass


def _make_response(code: str, value) -> bytes:
    """Build a well-formed autosampler response byte-string."""
    return f"<1 {code}={value}\r\n".encode()


def _make_error_response(code: str, msg: str = "ERR") -> bytes:
    return f"<1 {code}!{msg}\r\n".encode()


@pytest.fixture
def dummy_serial(monkeypatch):
    """Patch ftdi_serial.Serial with DummySerial and return the instance."""
    instance = None

    def factory(port, baudrate=115200):
        nonlocal instance
        instance = DummySerial(port, baudrate)
        return instance

    monkeypatch.setattr(
        "pylabdrivers.sielc_alltesta_autosampler.Serial", factory
    )

    return lambda: instance


@pytest.fixture
def sampler(dummy_serial):
    """Connected Autosampler with patched serial."""
    s = Autosampler(port="COM_TEST", auto_connect=True)
    dummy_serial()._response = _make_response("A3", 100)  # default read
    return s, dummy_serial


# =============================================================================
# Connection
# =============================================================================

class TestConnection:

    def test_connect_sets_is_connected(self, dummy_serial):
        s = Autosampler(port="COM_TEST", auto_connect=True)
        assert s.is_connected

    def test_connect_idempotent(self, dummy_serial):
        s = Autosampler(port="COM_TEST", auto_connect=True)
        comm1 = s._communicator._serial
        s.connect()  # second call should be a no-op
        assert s._communicator._serial is comm1

    def test_disconnect_clears_connection(self, dummy_serial):
        s = Autosampler(port="COM_TEST", auto_connect=True)
        s.disconnect()
        assert not s.is_connected

    def test_not_connected_raises_on_read(self, monkeypatch):
        monkeypatch.setattr(
            "pylabdrivers.sielc_alltesta_autosampler.Serial", DummySerial
        )
        s = Autosampler(port="COM_TEST", auto_connect=False)
        with pytest.raises(AutosamplerError):
            s.get_firmware_version()


# =============================================================================
# Protocol — read / write
# =============================================================================

class TestProtocol:

    def test_read_parameter_sends_query(self, dummy_serial):
        ds = DummySerial.__new__(DummySerial)
        ds.sent = []
        ds._response = _make_response("A3", 42)

        def factory(port, baudrate=115200):
            ds.port = port
            return ds

        import pylabdrivers.sielc_alltesta_autosampler as mod
        orig = mod.Serial
        mod.Serial = factory
        try:
            s = Autosampler(port="COM_TEST", auto_connect=True)
            result = s.get_firmware_version()
        finally:
            mod.Serial = orig

        assert result == 42
        # The sent bytes must contain "A3?"
        assert any(b"A3?" in pkt for pkt in ds.sent)

    def test_write_parameter_sends_equals(self, dummy_serial):
        ds = DummySerial.__new__(DummySerial)
        ds.sent = []
        ds._response = _make_response("G1", 2)

        def factory(port, baudrate=115200):
            ds.port = port
            return ds

        import pylabdrivers.sielc_alltesta_autosampler as mod
        orig = mod.Serial
        mod.Serial = factory
        try:
            s = Autosampler(port="COM_TEST", auto_connect=True)
            # Patch wait so valve move doesn't spin
            s.is_valve_moving = lambda: False
            s.get_valve_position = lambda: 2
            s.move_valve_to_position(2, wait=False)
        finally:
            mod.Serial = orig

        assert any(b"G1=2" in pkt for pkt in ds.sent)

    def test_error_response_raises_protocol_error(self, monkeypatch):
        ds = DummySerial.__new__(DummySerial)
        ds.sent = []
        ds._response = _make_error_response("A3", "UNKNOWN COMMAND")

        monkeypatch.setattr(
            "pylabdrivers.sielc_alltesta_autosampler.Serial",
            lambda port, baudrate=115200: ds,
        )
        s = Autosampler(port="COM_TEST", auto_connect=True)
        with pytest.raises(ProtocolError):
            s.get_firmware_version()

    def test_malformed_response_raises_protocol_error(self, monkeypatch):
        ds = DummySerial.__new__(DummySerial)
        ds.sent = []
        ds._response = b"<1 A3 GARBAGE\r\n"
        monkeypatch.setattr(
            "pylabdrivers.sielc_alltesta_autosampler.Serial",
            lambda port, baudrate=115200: ds,
        )
        s = Autosampler(port="COM_TEST", auto_connect=True)
        with pytest.raises(ProtocolError):
            s.get_firmware_version()


# =============================================================================
# System information
# =============================================================================

class TestSystemInfo:

    def _make_sampler(self, monkeypatch, response_bytes):
        ds = DummySerial.__new__(DummySerial)
        ds.sent = []
        ds._response = response_bytes
        monkeypatch.setattr(
            "pylabdrivers.sielc_alltesta_autosampler.Serial",
            lambda port, baudrate=115200: ds,
        )
        return Autosampler(port="COM_TEST", auto_connect=True), ds

    def test_get_firmware_version(self, monkeypatch):
        s, ds = self._make_sampler(monkeypatch, _make_response("A3", 210))
        assert s.get_firmware_version() == 210

    def test_get_protocol_version(self, monkeypatch):
        s, ds = self._make_sampler(monkeypatch, _make_response("A4", 3))
        assert s.get_protocol_version() == 3

    def test_get_serial_number(self, monkeypatch):
        s, ds = self._make_sampler(monkeypatch, _make_response("A10", 123456))
        assert s.get_serial_number() == 123456


# =============================================================================
# Validators
# =============================================================================

class TestValidators:

    @pytest.mark.parametrize("height", [-1.0, 50.01, 100.0])
    def test_invalid_needle_height_raises(self, height, monkeypatch):
        monkeypatch.setattr(
            "pylabdrivers.sielc_alltesta_autosampler.Serial",
            lambda port, baudrate=115200: DummySerial(port),
        )
        s = Autosampler(port="COM_TEST", auto_connect=True)
        with pytest.raises(ProtocolError):
            s._validator.validate_needle_height(height)

    @pytest.mark.parametrize("height", [0.0, 25.0, 50.0])
    def test_valid_needle_height_passes(self, height, monkeypatch):
        monkeypatch.setattr(
            "pylabdrivers.sielc_alltesta_autosampler.Serial",
            lambda port, baudrate=115200: DummySerial(port),
        )
        s = Autosampler(port="COM_TEST", auto_connect=True)
        s._validator.validate_needle_height(height)  # should not raise

    @pytest.mark.parametrize("vial", [0, 385, -1])
    def test_invalid_vial_raises(self, vial, monkeypatch):
        monkeypatch.setattr(
            "pylabdrivers.sielc_alltesta_autosampler.Serial",
            lambda port, baudrate=115200: DummySerial(port),
        )
        s = Autosampler(port="COM_TEST", auto_connect=True)
        with pytest.raises(ProtocolError):
            s._validator.validate_vial_number(vial)

    @pytest.mark.parametrize("vial", [1, 96, 384])
    def test_valid_vial_passes(self, vial, monkeypatch):
        monkeypatch.setattr(
            "pylabdrivers.sielc_alltesta_autosampler.Serial",
            lambda port, baudrate=115200: DummySerial(port),
        )
        s = Autosampler(port="COM_TEST", auto_connect=True)
        s._validator.validate_vial_number(vial)

    @pytest.mark.parametrize("rate", [0, 48001])
    def test_invalid_flow_rate_raises(self, rate, monkeypatch):
        monkeypatch.setattr(
            "pylabdrivers.sielc_alltesta_autosampler.Serial",
            lambda port, baudrate=115200: DummySerial(port),
        )
        s = Autosampler(port="COM_TEST", auto_connect=True)
        with pytest.raises(ProtocolError):
            s._validator.validate_flow_rate(rate)

    @pytest.mark.parametrize("pos", [0, 6, 100])
    def test_invalid_valve_position_raises(self, pos, monkeypatch):
        monkeypatch.setattr(
            "pylabdrivers.sielc_alltesta_autosampler.Serial",
            lambda port, baudrate=115200: DummySerial(port),
        )
        s = Autosampler(port="COM_TEST", auto_connect=True)
        with pytest.raises(ProtocolError):
            s._validator.validate_valve_position(pos)

    @pytest.mark.parametrize("pos", [1, 2, 3, 4, 5])
    def test_valid_valve_positions_pass(self, pos, monkeypatch):
        monkeypatch.setattr(
            "pylabdrivers.sielc_alltesta_autosampler.Serial",
            lambda port, baudrate=115200: DummySerial(port),
        )
        s = Autosampler(port="COM_TEST", auto_connect=True)
        s._validator.validate_valve_position(pos)

    @pytest.mark.parametrize("speed", [-1, 101])
    def test_invalid_fan_speed_raises(self, speed, monkeypatch):
        monkeypatch.setattr(
            "pylabdrivers.sielc_alltesta_autosampler.Serial",
            lambda port, baudrate=115200: DummySerial(port),
        )
        s = Autosampler(port="COM_TEST", auto_connect=True)
        with pytest.raises(ProtocolError):
            s._validator.validate_fan_speed(speed)


# =============================================================================
# Response Interpreters
# =============================================================================

class TestResponseInterpreter:

    from pylabdrivers.sielc_alltesta_autosampler import ResponseInterpreter as RI

    def test_needle_unknown(self):
        from pylabdrivers.sielc_alltesta_autosampler import ResponseInterpreter
        assert "unknown" in ResponseInterpreter.interpret_needle_position(-100).lower()

    def test_needle_stationary(self):
        from pylabdrivers.sielc_alltesta_autosampler import ResponseInterpreter
        result = ResponseInterpreter.interpret_needle_position(1000)
        assert "10.00" in result

    def test_needle_moving_up(self):
        from pylabdrivers.sielc_alltesta_autosampler import ResponseInterpreter
        result = ResponseInterpreter.interpret_needle_position(2001000)
        assert "moving up" in result.lower()

    def test_arm_unknown(self):
        from pylabdrivers.sielc_alltesta_autosampler import ResponseInterpreter
        assert "unknown" in ResponseInterpreter.interpret_arm_angle(-100).lower()

    def test_arm_stationary(self):
        from pylabdrivers.sielc_alltesta_autosampler import ResponseInterpreter
        result = ResponseInterpreter.interpret_arm_angle(4500)
        assert "45.00" in result

    def test_tray_shaking(self):
        from pylabdrivers.sielc_alltesta_autosampler import ResponseInterpreter
        assert "shaking" in ResponseInterpreter.interpret_tray_angle(-300).lower()

    def test_tray_stationary(self):
        from pylabdrivers.sielc_alltesta_autosampler import ResponseInterpreter
        result = ResponseInterpreter.interpret_tray_angle(9000)
        assert "90.00" in result

    def test_plunger_at_position(self):
        from pylabdrivers.sielc_alltesta_autosampler import ResponseInterpreter
        result = ResponseInterpreter.interpret_plunger_position(500)
        assert "500" in result

    def test_plunger_refilling(self):
        from pylabdrivers.sielc_alltesta_autosampler import ResponseInterpreter
        result = ResponseInterpreter.interpret_plunger_position(20500)
        assert "refilling" in result.lower()

    def test_tray_arm_at_injection_port(self):
        from pylabdrivers.sielc_alltesta_autosampler import ResponseInterpreter
        result = ResponseInterpreter.interpret_tray_arm_position(0)
        assert "injection port" in result.lower()

    def test_tray_arm_at_vial(self):
        from pylabdrivers.sielc_alltesta_autosampler import ResponseInterpreter
        result = ResponseInterpreter.interpret_tray_arm_position(5)
        assert "5" in result

    def test_tray_arm_moving(self):
        from pylabdrivers.sielc_alltesta_autosampler import ResponseInterpreter
        result = ResponseInterpreter.interpret_tray_arm_position(20010)
        assert "moving" in result.lower()


# =============================================================================
# Needle status helpers
# =============================================================================

class TestNeedleStatus:

    def _sampler_with_needle_response(self, monkeypatch, needle_value):
        ds = DummySerial.__new__(DummySerial)
        ds.sent = []
        ds._response = _make_response("F2", needle_value)
        monkeypatch.setattr(
            "pylabdrivers.sielc_alltesta_autosampler.Serial",
            lambda port, baudrate=115200: ds,
        )
        return Autosampler(port="COM_TEST", auto_connect=True)

    def test_needle_moving_up(self, monkeypatch):
        s = self._sampler_with_needle_response(monkeypatch, 2001000)
        assert s.is_needle_moving()

    def test_needle_moving_down(self, monkeypatch):
        s = self._sampler_with_needle_response(monkeypatch, 3001000)
        assert s.is_needle_moving()

    def test_needle_stationary(self, monkeypatch):
        s = self._sampler_with_needle_response(monkeypatch, 1000)
        assert not s.is_needle_moving()

    def test_needle_in_injection_port(self, monkeypatch):
        s = self._sampler_with_needle_response(monkeypatch, 600100)
        assert s.is_needle_in_injection_port()

    def test_needle_in_upper_position(self, monkeypatch):
        s = self._sampler_with_needle_response(monkeypatch, 700100)
        assert s.is_needle_in_upper_position()

    def test_needle_unknown_raises_position_error(self, monkeypatch):
        s = self._sampler_with_needle_response(monkeypatch, -100)
        with pytest.raises(PositionError):
            s.get_needle_position()


# =============================================================================
# Tray type
# =============================================================================

class TestTrayType:

    def test_set_tray_type_by_enum(self, monkeypatch):
        ds = DummySerial.__new__(DummySerial)
        ds.sent = []
        ds._response = _make_response("E2", 1)
        monkeypatch.setattr(
            "pylabdrivers.sielc_alltesta_autosampler.Serial",
            lambda port, baudrate=115200: ds,
        )
        s = Autosampler(port="COM_TEST", auto_connect=True)
        s.set_tray_type(TrayType.VIALS_96)
        assert any(b"E2=1" in pkt for pkt in ds.sent)

    def test_set_tray_type_by_int(self, monkeypatch):
        ds = DummySerial.__new__(DummySerial)
        ds.sent = []
        ds._response = _make_response("E2", 2)
        monkeypatch.setattr(
            "pylabdrivers.sielc_alltesta_autosampler.Serial",
            lambda port, baudrate=115200: ds,
        )
        s = Autosampler(port="COM_TEST", auto_connect=True)
        s.set_tray_type(384)
        assert any(b"E2=2" in pkt for pkt in ds.sent)

    def test_invalid_tray_type_raises(self, monkeypatch):
        monkeypatch.setattr(
            "pylabdrivers.sielc_alltesta_autosampler.Serial",
            lambda port, baudrate=115200: DummySerial("COM_TEST"),
        )
        s = Autosampler(port="COM_TEST", auto_connect=True)
        with pytest.raises(ProtocolError):
            s.set_tray_type(100)


# =============================================================================
# Plunger
# =============================================================================

class TestPlunger:

    def test_invalid_plunger_position_raises(self, monkeypatch):
        monkeypatch.setattr(
            "pylabdrivers.sielc_alltesta_autosampler.Serial",
            lambda port, baudrate=115200: DummySerial("COM_TEST"),
        )
        s = Autosampler(port="COM_TEST", auto_connect=True)
        with pytest.raises(ProtocolError):
            s._validator.validate_plunger_position(-1)

    def test_plunger_moving_when_above_20000(self, monkeypatch):
        ds = DummySerial.__new__(DummySerial)
        ds.sent = []
        ds._response = _make_response("H1", 20500)
        monkeypatch.setattr(
            "pylabdrivers.sielc_alltesta_autosampler.Serial",
            lambda port, baudrate=115200: ds,
        )
        s = Autosampler(port="COM_TEST", auto_connect=True)
        assert s.is_plunger_moving()

    def test_plunger_not_moving_when_below_20000(self, monkeypatch):
        ds = DummySerial.__new__(DummySerial)
        ds.sent = []
        ds._response = _make_response("H1", 500)
        monkeypatch.setattr(
            "pylabdrivers.sielc_alltesta_autosampler.Serial",
            lambda port, baudrate=115200: ds,
        )
        s = Autosampler(port="COM_TEST", auto_connect=True)
        assert not s.is_plunger_moving()


# =============================================================================
# Valve
# =============================================================================

class TestValve:

    def test_valve_position_unknown_raises(self, monkeypatch):
        ds = DummySerial.__new__(DummySerial)
        ds.sent = []
        ds._response = _make_response("G1", -1)
        monkeypatch.setattr(
            "pylabdrivers.sielc_alltesta_autosampler.Serial",
            lambda port, baudrate=115200: ds,
        )
        s = Autosampler(port="COM_TEST", auto_connect=True)
        with pytest.raises(PositionError):
            s.get_valve_position()

    def test_valve_moving_detection(self, monkeypatch):
        ds = DummySerial.__new__(DummySerial)
        ds.sent = []
        ds._response = _make_response("G1", 20003)
        monkeypatch.setattr(
            "pylabdrivers.sielc_alltesta_autosampler.Serial",
            lambda port, baudrate=115200: ds,
        )
        s = Autosampler(port="COM_TEST", auto_connect=True)
        # get_valve_position returns 20003 which is >= 1, so no PositionError
        # is_valve_moving checks 20001..20005
        assert s.is_valve_moving()

    def test_valve_stationary_detection(self, monkeypatch):
        ds = DummySerial.__new__(DummySerial)
        ds.sent = []
        ds._response = _make_response("G1", 3)
        monkeypatch.setattr(
            "pylabdrivers.sielc_alltesta_autosampler.Serial",
            lambda port, baudrate=115200: ds,
        )
        s = Autosampler(port="COM_TEST", auto_connect=True)
        assert not s.is_valve_moving()


# =============================================================================
# Shaking
# =============================================================================

class TestShaking:

    def test_invalid_shaking_time_raises(self, monkeypatch):
        monkeypatch.setattr(
            "pylabdrivers.sielc_alltesta_autosampler.Serial",
            lambda port, baudrate=115200: DummySerial("COM_TEST"),
        )
        s = Autosampler(port="COM_TEST", auto_connect=True)
        with pytest.raises(ProtocolError):
            s._validator.validate_shaking_time(-1)

    def test_valid_shaking_time_passes(self, monkeypatch):
        monkeypatch.setattr(
            "pylabdrivers.sielc_alltesta_autosampler.Serial",
            lambda port, baudrate=115200: DummySerial("COM_TEST"),
        )
        s = Autosampler(port="COM_TEST", auto_connect=True)
        s._validator.validate_shaking_time(60)


# =============================================================================
# Arm status helpers
# =============================================================================

class TestArmStatus:

    def test_arm_moving(self, monkeypatch):
        ds = DummySerial.__new__(DummySerial)
        ds.sent = []
        ds._response = _make_response("C2", 2004500)
        monkeypatch.setattr(
            "pylabdrivers.sielc_alltesta_autosampler.Serial",
            lambda port, baudrate=115200: ds,
        )
        s = Autosampler(port="COM_TEST", auto_connect=True)
        assert s.is_arm_moving()

    def test_arm_unknown_raises(self, monkeypatch):
        ds = DummySerial.__new__(DummySerial)
        ds.sent = []
        ds._response = _make_response("C2", -100)
        monkeypatch.setattr(
            "pylabdrivers.sielc_alltesta_autosampler.Serial",
            lambda port, baudrate=115200: ds,
        )
        s = Autosampler(port="COM_TEST", auto_connect=True)
        with pytest.raises(PositionError):
            s.get_arm_angle()


# =============================================================================
# Tray status helpers
# =============================================================================

class TestTrayStatus:

    def test_tray_position_lost_raises(self, monkeypatch):
        ds = DummySerial.__new__(DummySerial)
        ds.sent = []
        ds._response = _make_response("D4", -100)
        monkeypatch.setattr(
            "pylabdrivers.sielc_alltesta_autosampler.Serial",
            lambda port, baudrate=115200: ds,
        )
        s = Autosampler(port="COM_TEST", auto_connect=True)
        with pytest.raises(PositionError):
            s.get_tray_angle()

    def test_tray_shaking_detected(self, monkeypatch):
        ds = DummySerial.__new__(DummySerial)
        ds.sent = []
        ds._response = _make_response("D4", -300)
        monkeypatch.setattr(
            "pylabdrivers.sielc_alltesta_autosampler.Serial",
            lambda port, baudrate=115200: ds,
        )
        s = Autosampler(port="COM_TEST", auto_connect=True)
        assert s.is_tray_shaking()

    def test_tray_moving_detected(self, monkeypatch):
        ds = DummySerial.__new__(DummySerial)
        ds.sent = []
        ds._response = _make_response("D4", 2009000)
        monkeypatch.setattr(
            "pylabdrivers.sielc_alltesta_autosampler.Serial",
            lambda port, baudrate=115200: ds,
        )
        s = Autosampler(port="COM_TEST", auto_connect=True)
        assert s.is_tray_moving()


# =============================================================================
# Fan control
# =============================================================================

class TestFanControl:

    def test_set_fan_speed(self, monkeypatch):
        ds = DummySerial.__new__(DummySerial)
        ds.sent = []
        ds._response = _make_response("I1", 75)
        monkeypatch.setattr(
            "pylabdrivers.sielc_alltesta_autosampler.Serial",
            lambda port, baudrate=115200: ds,
        )
        s = Autosampler(port="COM_TEST", auto_connect=True)
        speed = s.set_fan_speed(75)
        assert speed == 75
        assert any(b"I1=75" in pkt for pkt in ds.sent)

    def test_invalid_fan_speed_raises(self, monkeypatch):
        monkeypatch.setattr(
            "pylabdrivers.sielc_alltesta_autosampler.Serial",
            lambda port, baudrate=115200: DummySerial("COM_TEST"),
        )
        s = Autosampler(port="COM_TEST", auto_connect=True)
        with pytest.raises(ProtocolError):
            s.set_fan_speed(101)


# =============================================================================
# Wash line volume property
# =============================================================================

class TestWashLineVolume:

    def test_set_and_get_wash_line_volume(self, monkeypatch):
        monkeypatch.setattr(
            "pylabdrivers.sielc_alltesta_autosampler.Serial",
            lambda port, baudrate=115200: DummySerial("COM_TEST"),
        )
        s = Autosampler(port="COM_TEST", auto_connect=True)
        s.wash_line_volume = 250
        assert s.wash_line_volume == 250

    def test_negative_wash_line_volume_ignored(self, monkeypatch):
        monkeypatch.setattr(
            "pylabdrivers.sielc_alltesta_autosampler.Serial",
            lambda port, baudrate=115200: DummySerial("COM_TEST"),
        )
        s = Autosampler(port="COM_TEST", auto_connect=True)
        s.wash_line_volume = -10  # should be ignored
        assert s.wash_line_volume == 0  # default unchanged
