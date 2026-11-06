from pylabdrivers.keller_lex1 import KellerLex1 
from config.config import load_config
import time
    
if __name__ == "__main__":

    config = load_config()
    keller_conf = config["devices"]["keller_lex1"]

    transmitter = KellerLex1(
        port=keller_conf["port"],
        baud_rate=keller_conf["baud_rate"],
        address=keller_conf["address"],
        timeout=keller_conf["timeout"],
        echo=keller_conf["echo"],
    )

    serial_number = transmitter.get_serial()
    print(f"Transmitter serial number:{serial_number}")
    
    while True:
        try:
            p1 = transmitter.measure_p1()
            print(f"Pressure P1:{p1:.3f}")
            time.sleep(1)
        except KeyboardInterrupt:
            print("Quit!")
            break

        
