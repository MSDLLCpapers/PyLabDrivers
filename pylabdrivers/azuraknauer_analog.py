import nidaqmx
from nidaqmx.constants import LineGrouping
import nidaqmx.errors
import time

class KnauerAzuraPump:
    """
    A class to represent the interface for controlling a Knauer Azura HPLC Pump
    via National Instruments Data Acquisition (NI DAQ) unit using analog 
    communication.

    This class provides methods to start and stop the pump, set the flow rate, 
    and manage resources by closing the DAQ tasks. The flow rate can be set 
    via an analog voltage signal (0 to 10V corresponding to 0-10 ml/min for 
    10 mL pump head, or 0 to 50 ml/min for 50 mL pump head), and the pump can 
    be controlled using digital signals for start/stop operations.

    Attributes:
        device_name (str): Name of the NI DAQ device (e.g., 'Dev1').
        ttl_port (int): Digital port number for direction control.
        ttl_line (int): Digital line number for direction control.
        analog_out_channel (str): Analog output channel for flow rate control (e.g., 'Dev1/ao0').
        analog_task (nidaqmx.Task): NI-DAQmx Task for analog output channel.
        pump_head_type (str): Type of pump head ('10ml' or '50ml').
    """

    def __init__(self, device_name: str, ttl_port: int, ttl_line: int, analog_out_channel: str, pump_head_type: str):
        """
        Initializes the Knauer Azura Pump interface using NI DAQ.

        :param device_name: Name of the NI DAQ device (e.g., 'Dev1').
        :param ttl_port: Digital port number for direction control.
        :param ttl_line: Digital line number for direction control.
        :param analog_out_channel: Analog output channel for flow rate control (e.g., 'Dev1/ao0').
        :param pump_head_type: Type of pump head ('10ml' or '50ml').
        """
        self.device_name = device_name
        self.ttl_port = ttl_port
        self.ttl_line = ttl_line
        self.analog_out_channel = analog_out_channel
        self.pump_head_type = pump_head_type
        self.analog_task = nidaqmx.Task()

        if pump_head_type not in ['10ml', '50ml']:
            raise ValueError("Invalid pump head type. Must be '10ml' or '50ml'")

        # Configure analog output channel
        try:
            self.analog_task.ao_channels.add_ao_voltage_chan(
                self.analog_out_channel,
                min_val=0.0,
                max_val=11.0
            )
        except nidaqmx.errors.DaqError as e:
            raise RuntimeError(f"Failed to configure DAQ analog output channel: {e}")

    def _configure_output_task(self):
        """
        Configures the digital line as an output to start the pump.
        This method sets the direction control to output (direction = 1).
        """
        with nidaqmx.Task() as task:
            try:
                task.do_channels.add_do_chan(
                    f'{self.device_name}/port{self.ttl_port}/line{self.ttl_line}',
                    line_grouping=LineGrouping.CHAN_PER_LINE
                )
                task.write(True) # Set output
                # print("Pump started: Digital line set as output (direction = 1)")
            except nidaqmx.errors.DaqError as e:
                raise RuntimeError(f"Failed to configure DAQ digital output channel: {e}")

    def _configure_input_task(self):
        """
        Configures the digital line as an input to stop the pump.
        This method sets the direction control to input (direction = 0).
        """
        with nidaqmx.Task() as task:
            try:
                task.di_channels.add_di_chan(
                    f'{self.device_name}/port{self.ttl_port}/line{self.ttl_line}',
                    line_grouping=LineGrouping.CHAN_PER_LINE
                )
                task.start() # Configure as input
                # print("Pump stopped: Digital line set as input (direction = 0)")
            except nidaqmx.errors.DaqError as e:
                raise RuntimeError(f"Failed to configure DAQ digital input channel: {e}")

    def start_pump(self):
        """
        Start the pump by configuring the digital line as an output.
        This method simulates starting the pump by setting the direction
        control to output.
        """
        self._configure_output_task()

    def stop_pump(self):
        """
        Stop the pump by configuring the digital line as an input.
        This method simulates stopping the pump by setting the direction
        control to input.
        """
        self._configure_input_task()

    def set_flowrate(self, flowrate_ml_per_min: float):
        """
        Sets the pump flow rate via analog output voltage.

        Flow rate is mapped based on the pump head type:
        - For 50 ml pump head: 0 to 50 ml/min using 0 to 10V.
        - For 10 ml pump head: 0 to 10 ml/min using 0 to 10V.

        :param flowrate_ml_per_min: Desired flow rate in ml/min (Range based on pump head type).
        :raises ValueError: If the flow rate is outside the valid range.
        """
        if self.pump_head_type == '50ml' and not 0 <= flowrate_ml_per_min <= 50:
            raise ValueError("Flow rate must be between 0 and 50 ml/min for 50 ml pump head")
        elif self.pump_head_type == '10ml' and not 0 <= flowrate_ml_per_min <= 10:
            raise ValueError("Flow rate must be between 0 and 10 ml/min for 10 ml pump head")

        if self.pump_head_type == '50ml':
            voltage = (0.2028 * flowrate_ml_per_min) # 1V = 1 ml/min for 50 ml pump head
        else:
            voltage = (flowrate_ml_per_min * 1.0148) - 0.001 # 1V = 1 ml/min for 10 ml pump head

        try:
            self.analog_task.write(voltage)
            # print(f"Flow rate set to {flowrate_ml_per_min} ml/min (Voltage = {voltage}V)")
        except nidaqmx.errors.DaqError as e:
            raise RuntimeError(f"Failed to set flow rate: {e}")

    def close(self):
        """
        Closes all tasks and releases resources.

        This method should be called to clean up and release NI DAQ resources
        when the pump control is no longer needed.
        """
        try:
            if self.analog_task:
                self.analog_task.close()
        except nidaqmx.errors.DaqError as e:
            raise RuntimeError(f"Failed to close DAQ tasks: {e}")