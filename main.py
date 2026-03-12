import time
import serial
import random
import RPi.GPIO as GPIO
import config

# --- GPIO SETUP FOR LEDS ---
GPIO.setwarnings(False)
GPIO.setmode(GPIO.BCM)
GPIO.setup(config.LED_GREEN, GPIO.OUT)
GPIO.setup(config.LED_RED, GPIO.OUT)

# Start with LEDs off
GPIO.output(config.LED_GREEN, GPIO.LOW)
GPIO.output(config.LED_RED, GPIO.LOW)

def send_at(ser, command, wait=1.0):
    """Sends an AT command and returns the response."""
    try:
        ser.reset_input_buffer()
        ser.write((command + "\r\n").encode())
        time.sleep(wait)
        if ser.in_waiting:
            return ser.read(ser.in_waiting).decode('utf-8', errors='ignore').strip()
    except Exception as e:
        print(f"Serial Error: {e}")
    return ""

def blink_led(pin, blink_time=0.2):
    """Flashes an LED on and off quickly."""
    GPIO.output(pin, GPIO.HIGH)
    time.sleep(blink_time)
    GPIO.output(pin, GPIO.LOW)

def get_network_signal(ser):
    """Checks Cellular Signal Quality (CSQ)."""
    resp = send_at(ser, "AT+CSQ", 1)
    if "+CSQ:" in resp:
        try:
            csq = int(resp.split("+CSQ:")[1].split(",")[0].strip())
            if csq == 99:
                return "Unknown/No Signal"
            dbm = -113 + (csq * 2)
            return f"{csq}/31 ({dbm} dBm)"
        except:
            pass
    return "Unknown"

def get_gps(ser):
    """Checks GPS status. Returns (lat, lon, status, sats)."""
    resp = send_at(ser, "AT+CGNSINF", 1)
    lat, lon, status, sats = 0.0, 0.0, "Searching...", "0"
    
    try:
        if "+CGNSINF:" in resp:
            data = resp.split("+CGNSINF:")[1].strip().split(",")
            
            # Extract Satellite Count (usually at index 14 or 15 on SIM7080)
            if len(data) >= 15 and data[14] != "":
                sats = data[14]
            elif len(data) >= 16 and data[15] != "":
                sats = data[15]
            
            # Extract Coordinates
            if len(data) >= 5 and data[3] != "" and data[4] != "":
                lat = round(float(data[3]), 6)
                lon = round(float(data[4]), 6)
                status = "Locked"
    except Exception:
        pass
    
    return lat, lon, status, sats

def get_battery(ser):
    """Gets real battery percentage from the modem."""
    resp = send_at(ser, "AT+CBC", 1)
    # Expected format: +CBC: 0,95,4100 (Status, %, Voltage in mV)
    try:
        if "+CBC:" in resp:
            data = resp.split("+CBC:")[1].strip().split(",")
            if len(data) >= 2:
                return int(data[1])
    except Exception:
        pass
    return 100 # Fallback if error

def get_temperature(ser):
    """Gets real internal modem temperature."""
    resp = send_at(ser, "AT+CPMUTEMP", 1)
    # Expected format: +CPMUTEMP: 32
    try:
        if "+CPMUTEMP:" in resp:
            temp = float(resp.split("+CPMUTEMP:")[1].strip())
            return round(temp, 2)
    except Exception:
        pass
    return 25.0 # Fallback if error

def main():
    print("=== STARTING TRACKER (COSTALGO + LEDS + SENSORS) ===")
    
    GPIO.output(config.LED_RED, GPIO.HIGH)
    
    try:
        ser = serial.Serial(config.SERIAL_PORT, config.BAUD_RATE, timeout=1)
    except Exception as e:
        print(f"❌ Failed to open port: {e}")
        return

    print("\n1️⃣ Initializing Network & GPS...")
    send_at(ser, "AT+SMDISC", 1)
    send_at(ser, "AT+CNACT=0,0", 2)
    
    print("   Toggling Cellular Radio (Airplane Mode)...")
    send_at(ser, "AT+CFUN=0", 3)
    send_at(ser, "AT+CFUN=1", 5) 
    
    # Turn ON GPS
    send_at(ser, "AT+CGNSPWR=1", 1)
    
    print("   Requesting IP Address from Vodafone...")
    send_at(ser, f'AT+CNCFG=0,1,"{config.APN}","","",0', 1)
    send_at(ser, "AT+CNACT=0,1", 3)
    
    ip_ready = False
    for i in range(10):
        resp = send_at(ser, "AT+CNACT?", 1)
        if "+CNACT: 0,1" in resp or "+CNACT: 1,1" in resp or "10." in resp:
            print(f"   ✅ Network Active: {resp}")
            ip_ready = True
            break
        print("   ⏳ Waiting for network...")
        time.sleep(2)
        
    if not ip_ready:
        print("❌ Failed to get IP from Vodafone. Restarting script...")
        return
    
    print("\n2️⃣ Configuring MQTT (Costalgo)...")
    dynamic_cid = f"{config.DEVICE_ID}_{int(time.time() % 1000)}"
    send_at(ser, f'AT+SMCONF="URL","{config.MQTT_BROKER}",{config.MQTT_PORT}', 1)
    send_at(ser, f'AT+SMCONF="CLIENTID","{dynamic_cid}"', 1)
    send_at(ser, f'AT+SMCONF="USERNAME","{config.MQTT_USER}"', 1)
    send_at(ser, f'AT+SMCONF="PASSWORD","{config.MQTT_PASSWORD}"', 1)
    send_at(ser, 'AT+SMCONF="CLEANSS",1', 1)

    print("\n3️⃣ Connecting to Broker...")
    ser.reset_input_buffer()
    ser.write(b"AT+SMCONN\r\n")
    conn_resp = ""
    for _ in range(15):
        time.sleep(1)
        if ser.in_waiting:
            conn_resp += ser.read(ser.in_waiting).decode('utf-8', errors='ignore')
        if "OK" in conn_resp or "ERROR" in conn_resp:
            break

    if "OK" not in conn_resp:
        print(f"❌ Failed to connect to Costalgo. Modem Response: {repr(conn_resp)}")
        return

    print("✅ Connected to Costalgo! Entering tracking loop...\n")
    GPIO.output(config.LED_RED, GPIO.LOW)

    # === MAIN TRACKING LOOP ===
    loop_count = 1
    while True:
        print(f"--- Transmission #{loop_count} ---")
        
        # 1. Check Signal & Sensors
        signal = get_network_signal(ser)
        real_bat = get_battery(ser)
        real_temp = get_temperature(ser)
        fake_humid = random.randint(45, 55) # No humidity sensor on HAT
        
        print(f"   📶 Signal: {signal} | 🔋 Bat: {real_bat}% | 🌡️ Temp: {real_temp}°C")
        
        # 2. Check GPS Status
        lat, lon, status, sats = get_gps(ser)
        if lat == 0.0 and lon == 0.0:
            print(f"   📡 GPS Status: {status} (Satellites in view: {sats})")
            blink_led(config.LED_RED, 0.2)
        else:
            print(f"   🌍 GPS LOCK AQUIRED! (Satellites: {sats}) -> Lat: {lat}, Lon: {lon}")

        # 3. Build Payload
        payload = f"{config.DEVICE_ID},{real_bat},{lat},{lon},0.000,0.00,0.00,0.00,{real_temp},{fake_humid}"
        
        # 4. Publish to Costalgo
        print(f"   📤 Sending: {payload}")
        ser.write((f'AT+SMPUB="{config.MQTT_TOPIC}",{len(payload)},0,0\r\n').encode())
        time.sleep(1)
        ser.write(payload.encode())
        time.sleep(2)
        
        blink_led(config.LED_GREEN, 0.5)
        
        print("   ⏳ Waiting 10 seconds...\n")
        time.sleep(10)
        loop_count += 1

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n⏹ Script stopped by user. Cleaning up and turning off GPS...")
        # Cleanly shut down the GPS to save battery when the script ends!
        try:
            ser = serial.Serial(config.SERIAL_PORT, config.BAUD_RATE, timeout=1)
            send_at(ser, "AT+CGNSPWR=0", 1) 
        except:
            pass
        GPIO.cleanup()
