from pylabdrivers.sielc_alltesta_autosampler import (
    Autosampler,
    AutosamplerError,
    TrayType,
    ValvePosition,
    ShakingMode,
)
from config.config import load_config
import time

if __name__ == "__main__":

    config = load_config()
    alltesta_conf = config["devices"]["sielc_alltesta"]

    sampler = Autosampler(
        port=alltesta_conf["port"],
        auto_connect=False,
    )

    try:
        sampler.connect()
        print("Connected to SiELC Alltesta autosampler.")

        # --- System information ---
        fw = sampler.get_firmware_version()
        print(f"Firmware version : {fw}")

        proto = sampler.get_protocol_version()
        print(f"Protocol version : {proto}")

        sn = sampler.get_serial_number()
        print(f"Serial number    : {sn}")

        # --- Full calibration ---
        print("\nRunning full system calibration...")
        sampler.calibrate_all()
        print("Calibration complete.")

        # --- Tray type ---
        sampler.set_tray_type(TrayType.VIALS_96)
        print("Tray type set to 96-vial configuration.")

        # --- Move to vial 1 and lower needle ---
        print("\nMoving to vial 1...")
        sampler.move_tray_arm_to_vial(vial=1, wait=True)
        sampler.move_needle_to_bottom_of_vial()
        print("Needle at bottom of vial 1.")

        # --- Set flow rates ---
        sampler.set_draw_flow_rate(500)      # 500 uL/min aspiration
        sampler.set_refill_flow_rate(1000)   # 1000 uL/min dispense
        print("Flow rates configured: draw=500 uL/min, refill=1000 uL/min.")

        # --- Draw a sample (move plunger to 100 uL) ---
        print("\nDrawing 100 uL sample...")
        sampler.move_plunger_to_position(100, wait=True)
        plunger_pos = sampler.get_plunger_position()
        print(f"Plunger position after draw: {plunger_pos} uL")

        # --- Raise needle to safe height ---
        sampler.move_needle_to_upper_position()
        print("Needle raised to safe travel height.")

        # --- Valve operation ---
        print("\nMoving valve to position 1...")
        sampler.move_valve_to_position(ValvePosition.POSITION_1, wait=True)
        valve_pos = sampler.get_valve_position()
        print(f"Valve position: {valve_pos}")

        # --- Tray shaking ---
        print("\nShaking tray for 3 seconds...")
        sampler.shake_tray(duration_seconds=3, wait=True)
        print("Shaking complete.")

        # --- Move to injection port ---
        print("\nMoving to injection port...")
        sampler.move_tray_arm_to_injection_port(wait=True)
        tray_arm_pos = sampler.get_tray_arm_position()
        print(f"Tray/arm position: {tray_arm_pos} (0 = injection port)")

        # --- Fan speed ---
        sampler.set_fan_speed(75)
        fan = sampler.get_fan_speed()
        print(f"\nInternal fan speed: {fan}%")

        # --- Zero plunger before disconnect ---
        print("\nZeroing plunger...")
        sampler.zero_plunger(wait=True)
        print("Plunger zeroed.")

    except AutosamplerError as e:
        print(f"Autosampler error: {e}")
    finally:
        sampler.disconnect()
        print("\nDisconnected from SiELC Alltesta autosampler.")
