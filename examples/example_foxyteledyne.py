from pylabdrivers.foxyteledyne import FoxyFractionCollector, FoxyError
from config.config import load_config
import time

if __name__ == "__main__":

    config = load_config()
    foxy_conf = config["devices"]["foxy_teledyne"]

    foxy = FoxyFractionCollector(
        port=foxy_conf["port"],
        baudrate=foxy_conf.get("baudrate", 9600),
        model=foxy_conf.get("model", "R2"),
    )

    try:
        foxy.connect()
        print("Connected to Foxy fraction collector.")
        print("ID:", foxy.identify())

        foxy.remote_mode()

        # Configure rack 1 with 12/13 mm tubes and set last tube
        foxy.set_rack_type(rack=1, rack_type=1)
        foxy.set_last_tube(rack=1, tube_number=80)

        # Home and move to first tube
        foxy.home()
        foxy.set_rack(1)
        foxy.goto_tube(1)

        # Set fraction program: collect by time, 30 s per fraction
        foxy.set_fraction_type(ftype=1)
        foxy.set_fraction_size(size=30)
        foxy.set_delay(delay=0)

        # Direct flow to collect and start run
        foxy.collect_mode()
        foxy.run()
        print("Run started. Collecting fractions...")

        time.sleep(10)  # Run for 10 seconds as a demo

        print("Current tube:", foxy.get_current_tube())
        print("Valve state:", foxy.get_valve_state())
        print("Status code:", foxy.status())

        foxy.stop(full_stop=True)
        print("Run stopped.")

    except FoxyError as e:
        print(f"Foxy error: {e}")
    finally:
        foxy.local_mode()
        foxy.disconnect()
        print("Disconnected.")
