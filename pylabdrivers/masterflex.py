import nidaqmx
import time
from nidaqmx.constants import LineGrouping


class MasterflexConnectionError(Exception):
    """Custom exception for handling Masterflex connection errors."""
    pass


class Masterflex:
    """
    A class to control the Masterflex pump using National Instruments Data Acquisition (NI DAQ) devices.

    Attributes:
    -----------
    ao_channel : str
        The analog output channel on the NI DAQ device.
    dio_channel : str
        The digital input/output channel on the NI DAQ device.
    max_flowrate : float
        The maximum flowrate (in user-defined units) of the pump.
    ao_task : nidaqmx.Task or None
        The NI DAQ task for the analog output channel.
    dio_task : nidaqmx.Task or None
        The NI DAQ task for the digital input/output channel.
    """

    def __init__(self, ao_channel, dio_channel, max_flowrate):
        self.ao_channel = ao_channel
        self.dio_channel = dio_channel
        self.max_flowrate = max_flowrate
        self.ao_task = None
        self.dio_task = None

    def connect(self):
        """Establishes the connection to the NI DAQ device and sets up the analog and digital output channels."""
        try:
            self.ao_task = nidaqmx.Task()
            self.ao_task.ao_channels.add_ao_voltage_chan(self.ao_channel)
            # print(f'Connected to {self.ao_channel}')

            # Set up the digital output task
            self.dio_task = nidaqmx.Task()
            self.dio_task.do_channels.add_do_chan(self.dio_channel, line_grouping=LineGrouping.CHAN_PER_LINE)
            self.dio_task.write([False])  # Initialize the pump to a stopped state by setting output low
            # print(f'Connected to digital output channel: {self.dio_channel}')

        except Exception as e:
            raise MasterflexConnectionError(f"Failed to connect to {self.ao_channel} or {self.dio_channel}: {str(e)}")

    def disconnect(self):
        """Closes the connection to the NI DAQ device and releases the resources."""
        if self.ao_task:
            self.ao_task.close()
            self.ao_task = None
            # print(f'Disconnected from {self.ao_channel}')
        if self.dio_task:
            self.dio_task.close()
            self.dio_task = None
            # print(f'Disconnected from digital output channel: {self.dio_channel}')

    def _flowrate_to_voltage(self, flowrate):
        """Converts the flowrate to equivalent voltage for the analog output channel."""
        if flowrate < 0 or flowrate > self.max_flowrate:
            raise ValueError("Flowrate must be between 0 and the maximum flowrate.")
        voltage = (flowrate / self.max_flowrate) * 10.0
        return voltage

    def set_flowrate(self, flowrate):
        """Sets the flowrate by writing the corresponding voltage to the analog output channel."""
        if not self.ao_task:
            raise MasterflexConnectionError("No active connection. Please connect first.")
        voltage = self._flowrate_to_voltage(flowrate)
        try:
            self.ao_task.write(voltage)
            # print(f'Set flowrate: {flowrate} (Voltage: {voltage}V)')
        except Exception as e:
            raise MasterflexConnectionError(f"Failed to write voltage to {self.ao_channel}: {str(e)}")

    def run_pump(self):
        """Runs the pump by toggling the digital output channel."""
        if not self.dio_task:
            raise MasterflexConnectionError("No active connection. Please connect first.")
        try:
            self.dio_task.write([False])  # Start the pump by setting the digital output low
            # print('Pump running')
        except Exception as e:
            raise MasterflexConnectionError(f"Failed to start pump: {str(e)}")

    def stop_pump(self):
        """Stops the pump by toggling the digital output channel."""
        if not self.dio_task:
            raise MasterflexConnectionError("No active connection. Please connect first.")
        try:
            self.dio_task.write([True])  # Stop the pump by setting the digital output high
            # print('Pump stopped')
        except Exception as e:
            raise MasterflexConnectionError(f"Failed to stop pump: {str(e)}")



