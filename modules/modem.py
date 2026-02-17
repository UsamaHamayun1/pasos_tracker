import serial
import time
import config

def init_serial():
    try:
        ser = serial.Serial(config.SERIAL_PORT, config.BAUD_RATE, timeout=1)
        ser.flushInput()
        return ser
    except Exception as e:
        print(f"❌ Serial Error: {e}")
        return None

def send_at(ser, command, wait=0.5, verbose=True):
    if not ser: return ""
    try:
        ser.reset_input_buffer()
        if verbose: print(f"Cmd: {command}")
        ser.write((command + "\r\n").encode())
        time.sleep(wait)
        if ser.in_waiting:
            return ser.read(ser.in_waiting).decode('utf-8', errors='ignore')
    except: pass
    return ""

def check_communication(ser):
    """Returns True if modem responds to AT"""
    try:
        resp = send_at(ser, "AT", 0.2, False)
        return "OK" in resp
    except: return False
