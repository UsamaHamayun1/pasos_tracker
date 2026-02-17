import serial
import time
import sys

# --- CONFIG ---
SERIAL_PORT = "/dev/ttyS0"
BAUD_RATE = 115200

# MQTT (CostAlgo)
BROKER = "costalgo.com"
TOPIC = "devices/1000/telemetry"
USER = "device_uploader"
PASS = "mqttsymfony"
CLIENT_ID = "Pi_Test_1000"

# APN Candidates (Auto-Detect)
APN_LIST = [
    {"apn": "movistar.es", "user": "MOVISTAR", "pass": "MOVISTAR", "auth": 2}, # CHAP
    {"apn": "movistar.es", "user": "MOVISTAR", "pass": "MOVISTAR", "auth": 1}, # PAP
    {"apn": "airtelwap.es", "user": "vodafone", "pass": "vodafone", "auth": 1},
    {"apn": "orangeworld", "user": "orange", "pass": "orange", "auth": 1},
    {"apn": "internet.digimobil.es", "user": "digi", "pass": "digi", "auth": 2},
    {"apn": "internet", "user": "", "pass": "", "auth": 0}
]

# --- HELPERS ---

def send_at(ser, command, wait=1.0):
    ser.reset_input_buffer()
    print(f"   Cmd: {command}")
    ser.write((command + "\r\n").encode())
    time.sleep(wait)
    if ser.in_waiting:
        response = ser.read(ser.in_waiting).decode('utf-8', errors='ignore')
        print(f"   Resp: {response.strip()}")
        return response
    return ""

def connect_internet(ser):
    print("\n🌍 1. STARTING INTERNET...")
    
    # Reset
    send_at(ser, "AT+SMDISC", 1)
    send_at(ser, "AT+CNACT=0,0", 1)

    for item in APN_LIST:
        print(f"\n👉 Trying APN: {item['apn']} (Auth: {item['auth']})...")
        
        # Configure
        cmd = f'AT+CNCFG=0,1,"{item["apn"]}","{item["user"]}","{item["pass"]}",{item["auth"]}'
        send_at(ser, cmd)
        
        # Activate
        send_at(ser, "AT+CNACT=0,1", 4)
        
        # Check
        resp = send_at(ser, "AT+CNACT?", 1)
        if "+CNACT: 0,1," in resp and "0.0.0.0" not in resp:
            print("✅ INTERNET CONNECTED!")
            return True
        else:
            print("❌ Failed.")
            
    return False

def connect_mqtt(ser):
    print("\n🔗 2. CONNECTING MQTT...")
    send_at(ser, f'AT+SMCONF="URL","{BROKER}",1883', 0.5)
    send_at(ser, f'AT+SMCONF="USERNAME","{USER}"', 0.5)
    send_at(ser, f'AT+SMCONF="PASSWORD","{PASS}"', 0.5)
    send_at(ser, f'AT+SMCONF="CLIENTID","{CLIENT_ID}"', 0.5)
    
    resp = send_at(ser, "AT+SMCONN", 5)
    if "OK" in resp:
        print("✅ MQTT CONNECTED!")
        return True
    return False

def check_mqtt_alive(ser):
    """Returns True if still connected"""
    resp = send_at(ser, "AT+SMSTATE?", 0.5)
    return "+SMSTATE: 1" in resp

# --- MAIN LOOP ---

def main():
    try:
        ser = serial.Serial(SERIAL_PORT, BAUD_RATE, timeout=1)
    except:
        print("❌ Serial Port Error")
        return

    # 1. Setup
    if not connect_internet(ser):
        print("💀 Fatal: No Internet.")
        return

    if not connect_mqtt(ser):
        print("💀 Fatal: MQTT Failed.")
        return

    # 2. The Loop
    print("\n🚀 STARTING LOOP TEST (10 Packets)")
    
    for i in range(1, 11):
        print(f"\n--- 📦 PACKET {i} ---")
        
        # A. Check Connection
        if not check_mqtt_alive(ser):
            print("⚠️ MQTT Dropped! Reconnecting...")
            if not connect_mqtt(ser):
                print("❌ Reconnect Failed. Stopping.")
                break

        # B. Prepare Payload
        payload = f"1000,100,40.416{i},-3.703{i},1.2,0,0,0,25,50"
        
        # C. Send Command
        send_at(ser, f'AT+SMPUB="{TOPIC}","{len(payload)}",1,0', 0.5)
        
        # D. Send Data
        ser.write(payload.encode())
        time.sleep(1.5)
        resp = ser.read(ser.in_waiting).decode('utf-8', errors='ignore')
        
        if "OK" in resp:
            print(f"✅ PACKET {i} SENT SUCCESS!")
        else:
            print(f"❌ PACKET {i} FAILED: {resp.strip()}")

        time.sleep(3) # Wait 3 seconds before next

    print("\n🏁 TEST FINISHED.")

if __name__ == "__main__":
    main()
