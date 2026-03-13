import time
import serial
import RPi.GPIO as GPIO
import config

# --- GPIO SETUP ---
GPIO.setwarnings(False)
GPIO.setmode(GPIO.BCM)
GPIO.setup(config.LED_GREEN, GPIO.OUT)
GPIO.setup(config.LED_RED, GPIO.OUT)
GPIO.output(config.LED_GREEN, GPIO.LOW)
GPIO.output(config.LED_RED, GPIO.LOW)

def send_at(ser, command, wait=1.0):
    try:
        ser.reset_input_buffer()
        ser.write((command + "\r\n").encode())
        time.sleep(wait)
        if ser.in_waiting:
            return ser.read(ser.in_waiting).decode("utf-8", errors="ignore").strip()
    except Exception:
        pass
    return ""

def get_gps(ser):
    resp = send_at(ser, "AT+CGNSINF", 1)
    lat, lon, sats = 0.0, 0.0, 0
    locked = False
    try:
        if "+CGNSINF:" in resp:
            data = resp.split("+CGNSINF:")[1].strip().split(",")
            if len(data) >= 15 and data[14] != "": sats = int(data[14])
            elif len(data) >= 16 and data[15] != "": sats = int(data[15])
            
            if len(data) >= 5 and data[3] != "" and data[4] != "":
                lat = round(float(data[3]), 6)
                lon = round(float(data[4]), 6)
                if lat != 0.0 and lon != 0.0:
                    locked = True
    except Exception:
        pass
    return lat, lon, sats, locked

def main():
    print("=== THE ULTIMATE WALKIE-TALKIE TEST ===")
    GPIO.output(config.LED_RED, GPIO.HIGH)

    try:
        ser = serial.Serial(config.SERIAL_PORT, config.BAUD_RATE, timeout=1)
    except Exception as e:
        print(f"❌ Port error: {e}")
        return

    # --- PHASE 1: FULL AIRPLANE MODE FOR GPS ---
    print("\n1️⃣ Activating Airplane Mode to give GPS 100% power...")
    send_at(ser, "AT+SMDISC", 1)
    send_at(ser, "AT+CNACT=0,0", 1)
    send_at(ser, "AT+CFUN=0", 2) # KILL CELLULAR RADIO COMPLETELY

    print("\n2️⃣ Powering ON GPS and waiting for lock...")
    send_at(ser, "AT+CGNSPWR=1", 1)
    
    lat, lon = 0.0, 0.0
    while True:
        lat, lon, sats, locked = get_gps(ser)
        # Prevent false locks on old coordinates (e.g., 40.43 in Madrid)
        if locked and int(lat) != 40: 
            print(f"   🌍 GPS LOCK ACQUIRED! Sats: {sats} | Lat: {lat}, Lon: {lon}")
            break
        else:
            print(f"   📡 Searching for satellites... (Sats: {sats})")
            time.sleep(3)

    # --- THE CRITICAL HANDOFF ---
    print("\n🛑 TURNING OFF GPS TO FREE UP BATTERY POWER...")
    send_at(ser, "AT+CGNSPWR=0", 1)
    time.sleep(1)

    # --- PHASE 2: WAKE UP CELLULAR ---
    print("\n3️⃣ Waking up Cellular Radio (Airplane Mode OFF)...")
    send_at(ser, "AT+CFUN=1", 5) # Needs a few seconds to boot the radio back up
    
    print("   Requesting IP from Vodafone...")
    send_at(ser, f'AT+CNCFG=0,1,"{config.APN}","","",0', 1)
    send_at(ser, "AT+CNACT=0,1", 3)
    
    ip_ready = False
    for i in range(15):
        resp = send_at(ser, "AT+CNACT?", 1)
        if "10." in resp or "100." in resp or ",1," in resp:
            print(f"   ✅ Network Active! IP acquired.")
            ip_ready = True
            break
        print("   ⏳ Waiting for IP...")
        time.sleep(2)
        
    if not ip_ready:
        print("❌ Failed to get IP. Radio didn't wake up in time.")
        return

    print("\n4️⃣ Connecting to Costalgo MQTT...")
    dynamic_cid = f"{config.DEVICE_ID}_TEST_{int(time.time() % 100)}"
    send_at(ser, f'AT+SMCONF="URL","{config.MQTT_BROKER}",{config.MQTT_PORT}', 1)
    send_at(ser, f'AT+SMCONF="CLIENTID","{dynamic_cid}"', 1)
    send_at(ser, f'AT+SMCONF="USERNAME","{config.MQTT_USER}"', 1)
    send_at(ser, f'AT+SMCONF="PASSWORD","{config.MQTT_PASSWORD}"', 1)

    ser.write(b"AT+SMCONN\r\n")
    conn_resp = ""
    for _ in range(15):
        time.sleep(1)
        if ser.in_waiting:
            conn_resp += ser.read(ser.in_waiting).decode("utf-8", errors="ignore")
        if "OK" in conn_resp or "ERROR" in conn_resp:
            break

    if "OK" in conn_resp:
        print("   ✅ MQTT Connected!")
        GPIO.output(config.LED_RED, GPIO.LOW)
        
        payload = f"{config.DEVICE_ID},100,{lat},{lon},0.000,0.00,0.00,0.00,25.0,50"
        print(f"\n5️⃣ Publishing Data: {payload}")
        ser.write((f'AT+SMPUB="{config.MQTT_TOPIC}",{len(payload)},0,0\r\n').encode())
        time.sleep(1)
        ser.write(payload.encode())
        time.sleep(2)
        
        GPIO.output(config.LED_GREEN, GPIO.HIGH)
        time.sleep(1)
        GPIO.output(config.LED_GREEN, GPIO.LOW)
        print("🎉 SUCCESS! Data sent to dashboard.")
        send_at(ser, "AT+SMDISC", 1) # Disconnect nicely
    else:
        print(f"❌ SMCONN Failed! Modem response: {repr(conn_resp)}")

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n⏹ Stopped.")
        GPIO.cleanup()
