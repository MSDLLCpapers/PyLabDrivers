import pytest
from pylabdrivers.huber_pilotone import HuberPilotOne, HuberPilotOneError


class DummyCom:
    def __init__(self, *args, **kwargs):
        self.opened = False
        self.port = None
        self.baudrate = None

    def open(self, port, baudrate):
        self.opened = True
        self.port = port
        self.baudrate = baudrate

    def close(self):
        self.opened = False


class DummyPbCom:
    def __init__(self, com, address):
        self.com = com
        self.address = address
        self.registers = {}

    def send(self, register, value):
        self.registers[register] = value

    def request_echo(self, register):
        return self.registers.get(register, 0)


@pytest.fixture(autouse=True)
def mock_softcheck(monkeypatch):
    monkeypatch.setattr("pylabdrivers.huber_pilotone.Com", DummyCom)
    monkeypatch.setattr("pylabdrivers.huber_pilotone.PbCom", DummyPbCom)


def test_connect_and_disconnect():
    chiller = HuberPilotOne(port="COM16")
    chiller.connect()
    assert chiller._com is not None
    assert chiller._pb is not None
    chiller.disconnect()
    assert chiller._com is None
    assert chiller._pb is None


def test_connect_idempotent():
    chiller = HuberPilotOne(port="COM16")
    chiller.connect()
    com_ref = chiller._com
    chiller.connect()
    assert chiller._com is com_ref


def test_context_manager():
    with HuberPilotOne(port="COM16") as chiller:
        assert chiller._com is not None
    assert chiller._com is None


def test_set_temperature():
    chiller = HuberPilotOne(port="COM16")
    chiller.connect()
    confirmed = chiller.set_temperature(25.0)
    assert confirmed == 25.0
    assert chiller._pb.registers[0] == 2500


def test_set_temperature_negative():
    chiller = HuberPilotOne(port="COM16")
    chiller.connect()
    confirmed = chiller.set_temperature(-10.5)
    assert confirmed == -10.5
    assert chiller._pb.registers[0] == -1050


def test_get_setpoint():
    chiller = HuberPilotOne(port="COM16")
    chiller.connect()
    chiller._pb.registers[0] = 3750
    assert chiller.get_setpoint() == 37.5


def test_get_temperature():
    chiller = HuberPilotOne(port="COM16")
    chiller.connect()
    chiller._pb.registers[7] = 2100
    assert chiller.get_temperature() == 21.0


def test_not_connected_raises():
    chiller = HuberPilotOne(port="COM16")
    with pytest.raises(HuberPilotOneError, match="Not connected"):
        chiller.set_temperature(25.0)
    with pytest.raises(HuberPilotOneError, match="Not connected"):
        chiller.get_setpoint()
    with pytest.raises(HuberPilotOneError, match="Not connected"):
        chiller.get_temperature()


def test_custom_parameters():
    chiller = HuberPilotOne(port="COM8", baudrate=19200, timeout=5.0, address=2)
    chiller.connect()
    assert chiller._com.port == "COM8"
    assert chiller._com.baudrate == 19200
    assert chiller._pb.address == 2


def test_connect_without_pysoftcheck(monkeypatch):
    monkeypatch.setattr("pylabdrivers.huber_pilotone.Com", None)
    monkeypatch.setattr("pylabdrivers.huber_pilotone.PbCom", None)
    chiller = HuberPilotOne(port="COM16")
    with pytest.raises(HuberPilotOneError, match="pySoftcheck is not installed"):
        chiller.connect()
    assert chiller._com is None
