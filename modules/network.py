import time
import config
from modules import modem

def activate_apn(ser, apn_data):
    """Try to connect using one specific APN setting"""
    apn = apn_data["apn"]
    user = apn_data["user"]
    pwd = apn_data["pass"]
    
    print(f"   👉 Trying APN: {apn} ... ", end="")
    
    # 1. Configure APN
    cmd = f'AT+CNCFG=0,1,"{apn}","{user}","{pwd}",0'
    modem.send_at(ser, cmd)
    
    # 2. Activate
    modem.send_at(ser, "AT+CNACT=0,1", 4) # Give it 4 seconds to negotiate
    
    # 3. Check IP
    resp = modem.send_at(ser, "AT+CNACT?", 1)
    if "+CNACT: 0,1," in resp and "0.0.0.0" not in resp:
        print("✅ Success!")
        return True
    
    print("❌ Failed.")
    return False

def restart_internet(ser):
    print("♻️  NETWORK: Starting Auto-Connect Sequence...")
    
    # Reset first
    modem.send_at(ser, "AT+SMDISC", 1)
    modem.send_at(ser, "AT+CNACT=0,0", 1)

    # LOOP through the list in config.py
    for candidate in config.APN_LIST:
        if activate_apn(ser, candidate):
            print(f"🌍 Connected via {candidate['apn']}")
            return True
            
    print("🛑 FATAL: No APN worked. Check SIM card.")
    return False

def connect_mqtt(ser):
    print("🔗 MQTT: Connecting...")
    modem.send_at(ser, "AT+SMDISC", 1, False) 
    modem.send_at(ser, f'AT+SMCONF="URL","{config.MQTT_BROKER}",1883', 0.5)
    modem.send_at(ser, f'AT+SMCONF="USERNAME","{config.MQTT_USER}"', 0.5)
    modem.send_at(ser, f'AT+SMCONF="PASSWORD","{config.MQTT_PASS}"', 0.5)
    modem.send_at(ser, f'AT+SMCONF="CLIENTID","{config.MQTT_CLIENT_ID}"', 0.5)
    
    resp = modem.send_at(ser, "AT+SMCONN", 5)
    if "OK" in resp:
        print("✅ MQTT Connected!")
        return True
    print(f"❌ MQTT Failed: {resp.strip()}")
    return False

def send_mqtt_safe(ser, payload):
    cmd = f'AT+SMPUB="{config.MQTT_TOPIC}","{len(payload)}",1,0'
    ser.write((cmd + "\r\n").encode())
    
    start_time = time.time()
    prompt_found = False
    while time.time() - start_time < 5:
        if ser.in_waiting:
            resp = ser.read(ser.in_waiting).decode('utf-8', errors='ignore')
            if ">" in resp:
                prompt_found = True
                break
        time.sleep(0.05)

    if not prompt_found:
        return False

    ser.write(payload.encode())
    time.sleep(1.5) 
    resp = ser.read(ser.in_waiting).decode('utf-8', errors='ignore')
    
    return "OK" in resp
