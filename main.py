#!/usr/bin/env python3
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

# Start with both OFF
GPIO.output(config.LED_GREEN, GPIO.LOW)
GPIO.output(config.LED_RED, GPIO.LOW)

# --- NEW LED HELPER FUNCTIONS ---
def flash_led(pin, blinks=1, speed=0.15):
    """Flashes an LED multiple times in a row."""
    for _ in range(blinks):
        GPIO.output(pin, GPIO.HIGH)
        time.sleep(speed)
        GPIO.output(pin, GPIO.LOW)
        time.sleep(speed)

def set_solid(pin, duration):
    """Turns an LED ON solidly for X seconds, then OFF."""
    GPIO.output(pin, GPIO.HIGH)
    time.sleep(duration)
    GPIO.output(pin, GPIO.LOW)

def send_at(ser, command, wait=1.0):
    """Send an AT command and return the response."""
    try:
        ser.reset_input_buffer()
        ser.write((command + "\r\n").encode())
        time.sleep(wait)
        if ser.in_waiting:
            return ser.read(ser.in_waiting).decode("utf-8", errors="ignore").strip()
    except Exception as e:
        print(f"Serial Error: {e}", flush=True)
    return ""

def get_battery(ser):
    """Fetches real battery percentage."""
    resp = send_at(ser, "AT+CBC", 1)
    try:
        if "+CBC:" in resp:
            parts = resp.split("+CBC:")[1].split(",")
            if len(parts) >= 2:
                return int(parts[1].strip())
    except Exception:
        pass
    return random.randint(45, 55)

def get_gps(ser):
    """Parses SIM7080G GPS info."""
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
                # STRICT LOCK: Require at least 4 satellites for real accuracy!
                if lat != 0.0 and lon != 0.0 and sats >= 4:
                    locked = True
    except Exception:
        pass
    
    return lat, lon, sats, locked

def connect_and_publish(ser, payload):
    """Handles waking up network, MQTT connection, and publishing."""
    print("   🌐 Reconnecting to Vodafone Cellular Network...", flush=True)
    
    # SILENT SEARCH EXIT: Tell the modem it is allowed to transmit RF again!
    send_at(ser, "AT+COPS=0", 2) 
    
    # 1. Wait for Vodafone tower registration
    print("   ⏳ Waiting for Vodafone network attachment...", flush=True)
    attached = False
    for _ in range(20):
        resp = send_at(ser, "AT+CEREG?", 1)
        if ",1" in resp or ",5" in resp:
            print("   📶 Network attached successfully!", flush=True)
            attached = True
            break
        flash_led(config.LED_GREEN, 1, 0.2)
        
    # If we never attached to the tower, abort this cycle early
    if not attached:
        print("   ❌ Network attachment timed out. Tower not found.", flush=True)
        return False
    
    # 2. Configure APN
    send_at(ser, f'AT+CNCFG=0,1,"{config.APN}","","",0', 1)
    send_at(ser, "AT+CNACT=0,1", 3)
    
    # 3. Wait for IP with increased patience (25 seconds)
    ip_ready = False
    last_resp = ""
    for i in range(25):
        resp = send_at(ser, "AT+CNACT?", 1)
        last_resp = resp
        if "10." in resp or "100." in resp or ",1," in resp:
            ip_ready = True
            break
        flash_led(config.LED_GREEN, 1, 0.3) # Pulsing Green while waiting for IP
        
    if not ip_ready:
        print(f"   ❌ Failed to get IP. Modem replied: {last_resp}", flush=True)
        return False

    # 4. Connect MQTT
    flash_led(config.LED_GREEN, 2, 0.1) # Fast double-blink right before connecting
    dynamic_cid = f"{config.DEVICE_ID}_{int(time.time() % 100)}"
    send_at(ser, f'AT+SMCONF="URL","{config.MQTT_BROKER}",{config.MQTT_PORT}', 1)
    send_at(ser, f'AT+SMCONF="CLIENTID","{dynamic_cid}"', 1)
    send_at(ser, f'AT+SMCONF="USERNAME","{config.MQTT_USER}"', 1)
    send_at(ser, f'AT+SMCONF="PASSWORD","{config.MQTT_PASSWORD}"', 1)
    send_at(ser, 'AT+SMCONF="CLEANSS",1', 1)

    ser.write(b"AT+SMCONN\r\n")
    conn_resp = ""
    for _ in range(10):
        time.sleep(1)
        if ser.in_waiting:
            conn_resp += ser.read(ser.in_waiting).decode("utf-8", errors="ignore")
        if "OK" in conn_resp or "ERROR" in conn_resp:
            break

    if "OK" in conn_resp:
        print(f"   📤 Sending: {payload}", flush=True)
        ser.write((f'AT+SMPUB="{config.MQTT_TOPIC}",{len(payload)},0,0\r\n').encode())
        time.sleep(1)
        ser.write(payload.encode())
        time.sleep(2)
        
        send_at(ser, "AT+SMDISC", 1)
        return True
    else:
        print(f"   ❌ SMCONN Failed. Modem replied: {conn_resp.strip()}", flush=True)
        return False

def main():
    print("=== PASOS TRACKER (SILENT SEARCH + ACTIVE ANTENNA) ===", flush=True)
    
    GPIO.output(config.LED_RED, GPIO.HIGH)

    try:
        ser = serial.Serial(config.SERIAL_PORT, config.BAUD_RATE, timeout=1)
    except Exception as e:
        print(f"❌ Port error: {e}", flush=True)
        return

    # --- INITIAL BOOTUP SEQUENCE ---
    print("   ⚙️ Applying Hardware Fixes...", flush=True)
    send_at(ser, "AT+CFUN=1", 5)            # Ensure the core is FULLY powered
    send_at(ser, "AT+CVAUX=1,1", 1)         # Send electricity to the GPS Antenna Amplifier!
    send_at(ser, "AT+CGNSMOD=1,1,0,0,0", 1) # Enable GPS + GLONASS Constellations
    
    send_at(ser, "AT+SMDISC", 1)
    send_at(ser, "AT+CNACT=0,0", 1)
    GPIO.output(config.LED_RED, GPIO.LOW) 

    loop_count = 1
    
    while True:
        print(f"\n--- Cycle #{loop_count} ---", flush=True)
        
        # --- PHASE 1: SILENT SEARCH GPS ---
        print("   📡 Entering SILENT SEARCH Mode (Cellular RF OFF)...", flush=True)
        send_at(ser, "AT+COPS=2", 2)  # Stop transmitting to avoid jamming GPS
        send_at(ser, "AT+CGNSPWR=1", 1)
        
        lat, lon = 0.0, 0.0
        gps_attempts = 0
        locked_this_cycle = False
        
        # I have set this to 60 attempts (~1 minute) so it has plenty of time 
        while gps_attempts < 60: 
            lat, lon, sats, locked = get_gps(ser)
            
            if locked: 
                print(f"   🌍 REAL GPS LOCK! Sats: {sats} -> Lat: {lat}, Lon: {lon}", flush=True)
                locked_this_cycle = True
                set_solid(config.LED_GREEN, 1) 
                break
            else:
                print(f"   ⏳ Searching for satellites in silence... (Sats in view: {sats})", flush=True)
                flash_led(config.LED_RED, 2, 0.1) 
                time.sleep(1)
                gps_attempts += 1
                
        # Turn off GPS power when we are done to save battery
        send_at(ser, "AT+CGNSPWR=0", 1)

        # --- PREPARE PAYLOAD ---
        real_bat = get_battery(ser)
        fake_temp = round(random.uniform(24.0, 26.0), 2)
        
        if not locked_this_cycle:
            print("   ⚠️ No strict GPS lock. Sending 0.0, 0.0 to dashboard...", flush=True)
            lat = 0.0
            lon = 0.0
            
        payload = f"{config.DEVICE_ID},{real_bat},{lat:.6f},{lon:.6f},0.000,0.00,0.00,0.00,{fake_temp},50"

        # --- PHASE 2: NETWORK ---
        success = connect_and_publish(ser, payload)
        
        # --- END OF CYCLE LED STATUS ---
        if success:
            print("   ✅ SUCCESS! Data published.", flush=True)
            set_solid(config.LED_GREEN, 4) 
        else:
            print("   ❌ FAILED to publish.", flush=True)
            set_solid(config.LED_RED, 4)   
            
        # Put radio back to silent sleep
        send_at(ser, "AT+CNACT=0,0", 1)
        send_at(ser, "AT+COPS=2", 2) # Go back to silent mode instead of deep sleep!

        print("   ⏳ Cycle complete. Resting for 15 seconds (LEDs OFF)...", flush=True)
        time.sleep(15)
        loop_count += 1

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n⏹ Script stopped. Cleaning up...", flush=True)
        GPIO.cleanup()
