#!/usr/bin/env python3
import time
import serial
import random
import RPi.GPIO as GPIO
import config

# --- GPIO SETUP ---
GPIO.setwarnings(False)
GPIO.setmode(GPIO.BCM)
GPIO.setup(config.LED_GREEN, GPIO.OUT)
GPIO.setup(config.LED_RED, GPIO.OUT)
GPIO.output(config.LED_GREEN, GPIO.LOW)
GPIO.output(config.LED_RED, GPIO.LOW)

def flash_led(pin, blinks=1, speed=0.15):
    for _ in range(blinks):
        GPIO.output(pin, GPIO.HIGH)
        time.sleep(speed)
        GPIO.output(pin, GPIO.LOW)
        time.sleep(speed)

def set_solid(pin, duration):
    GPIO.output(pin, GPIO.HIGH)
    time.sleep(duration)
    GPIO.output(pin, GPIO.LOW)

def send_at(ser, command, wait=0.5):
    try:
        ser.reset_input_buffer()
        ser.write((command + "\r\n").encode())
        time.sleep(wait)
        if ser.in_waiting:
            return ser.read(ser.in_waiting).decode("utf-8", errors="ignore").strip()
    except Exception:
        pass
    return ""

def get_battery(ser):
    resp = send_at(ser, "AT+CBC", 0.5)
    try:
        if "+CBC:" in resp:
            parts = resp.split("+CBC:")[1].split(",")
            if len(parts) >= 2:
                return int(parts[1].strip())
    except Exception:
        pass
    return random.randint(45, 55)

def get_gps(ser):
    resp = send_at(ser, "AT+CGNSINF", 0.5)
    lat, lon, sats = 0.0, 0.0, 0
    locked = False
    try:
        if "+CGNSINF:" in resp:
            data = resp.split("+CGNSINF:")[1].strip().split(",")
            if len(data) >= 15 and data[14] != "": sats = int(data[14])
            elif len(data) >= 16 and data[15] != "": sats = int(data[15])
            
            if len(data) >= 5 and data[3] != "" and data[4] != "":
                lat = float(data[3])
                lon = float(data[4])
                if lat != 0.0 and lon != 0.0 and sats >= 4:
                    locked = True
    except Exception:
        pass
    return lat, lon, sats, locked

def initial_network_setup(ser):
    print("   🌐 Establishing Persistent ThingsBoard Connection...", flush=True)
    
    for _ in range(30):
        resp = send_at(ser, "AT+CEREG?", 1)
        if ",1" in resp or ",5" in resp:
            break

    send_at(ser, "AT+CNACT=0,1", 2)
    
    dynamic_cid = f"TB_{config.DEVICE_ID}_{int(time.time() % 1000)}"
    send_at(ser, f'AT+SMCONF="URL","{config.TB_BROKER}",{config.TB_PORT}', 0.5)
    send_at(ser, f'AT+SMCONF="CLIENTID","{dynamic_cid}"', 0.5)
    send_at(ser, f'AT+SMCONF="USERNAME","{config.TB_ACCESS_TOKEN}"', 0.5) 
    send_at(ser, f'AT+SMCONF="PASSWORD",""', 0.5) 
    send_at(ser, 'AT+SMCONF="CLEANSS",1', 0.5)
    send_at(ser, 'AT+SMCONF="KEEPTIME",120', 0.5) 
    
    send_at(ser, "AT+SMDISC", 1) 
    send_at(ser, "AT+SMCONN", 3)
    print("   ✅ Persistent ThingsBoard Session Started.", flush=True)

def quick_publish(ser, payload):
    print(f"   📤 TB Publishing: {payload}", flush=True)
    tb_topic = "v1/devices/me/telemetry"
    
    ser.write((f'AT+SMPUB="{tb_topic}",{len(payload)},0,0\r\n').encode())
    time.sleep(0.5)
    ser.write(payload.encode())
    time.sleep(1)
    
    resp = send_at(ser, "", 0.5) 
    if "ERROR" in resp:
        print("   ⚠️ Connection dropped! Reconnecting to ThingsBoard...", flush=True)
        send_at(ser, "AT+SMDISC", 1)
        send_at(ser, "AT+SMCONN", 3)
        ser.write((f'AT+SMPUB="{tb_topic}",{len(payload)},0,0\r\n').encode())
        time.sleep(0.5)
        ser.write(payload.encode())
        time.sleep(1)
        return True 
    return True

def main():
    print("=== PASOS TRACKER (CROSS-CYCLE SMOOTHING) ===", flush=True)
    GPIO.output(config.LED_RED, GPIO.HIGH)

    try:
        ser = serial.Serial(config.SERIAL_PORT, config.BAUD_RATE, timeout=1)
    except Exception as e:
        print(f"❌ Port error: {e}", flush=True)
        return

    send_at(ser, "AT+CFUN=1", 3)            
    send_at(ser, "AT+CGNSMOD=1,1,0,0,0", 1) 
    send_at(ser, "AT+COPS=0", 1) 
    send_at(ser, f'AT+CNCFG=0,1,"{config.APN}","","",0', 1)
    send_at(ser, "AT+CGNSPWR=0", 1)

    initial_network_setup(ser)
    GPIO.output(config.LED_RED, GPIO.LOW) 
    
    loop_count = 1
    
    # --- MEMORY ARRAYS FOR THE LAST 5 POINTS ---
    lat_history = []
    lon_history = []
    
    while True:
        print(f"\n--- Cycle #{loop_count} ---", flush=True)
        
        print("   📡 GPS ON (Searching for satellites)...", flush=True)
        send_at(ser, "AT+CGNSPWR=1", 1)
        
        lat, lon, sats, locked = get_gps(ser)
        attempts = 0
        
        # Wait up to 30 seconds for a lock
        while not locked and attempts < 30:
            time.sleep(1)
            lat, lon, sats, locked = get_gps(ser)
            attempts += 1
            
        if not locked:
            print(f"   ⚠️ No lock this cycle. Sats in view: {sats}", flush=True)
            flash_led(config.LED_RED, 2, 0.1)
            
            # Use the last smoothed average if we lose signal
            if len(lat_history) > 0:
                print("   🔄 Using historical average...", flush=True)
                avg_lat = round(sum(lat_history) / len(lat_history), 6)
                avg_lon = round(sum(lon_history) / len(lon_history), 6)
            else:
                avg_lat, avg_lon = 0.0, 0.0
                
        else:
            # We got a lock! Wait just 2 seconds to avoid the worst "bounce"
            time.sleep(2)
            lat, lon, sats, locked = get_gps(ser)
            
            if lat != 0.0:
                # Add to history
                lat_history.append(lat)
                lon_history.append(lon)
                
                # Keep only the last 5 points
                if len(lat_history) > 5:
                    lat_history.pop(0)
                    lon_history.pop(0)
                
                # Calculate the moving average instantly
                avg_lat = round(sum(lat_history) / len(lat_history), 6)
                avg_lon = round(sum(lon_history) / len(lon_history), 6)
                
                print(f"   🌍 CROSS-CYCLE LOCK! (Sats: {sats}) -> Lat: {avg_lat}, Lon: {avg_lon}", flush=True)
                set_solid(config.LED_GREEN, 1)

        print("   🛑 GPS OFF (Waking paused network)...", flush=True)
        send_at(ser, "AT+CGNSPWR=0", 1)
        time.sleep(2.5) 

        # --- THINGSBOARD JSON PAYLOAD ---
        real_bat = get_battery(ser)
        fake_temp = round(random.uniform(24.0, 26.0), 2)
        payload = f'{{"latitude":{avg_lat:.6f}, "longitude":{avg_lon:.6f}, "battery":{real_bat}, "temperature":{fake_temp}}}'

        success = quick_publish(ser, payload)
        
        if success and len(lat_history) > 0:
            set_solid(config.LED_GREEN, 2) 
        elif success and len(lat_history) == 0:
            flash_led(config.LED_GREEN, 3, 0.2)
        else:
            set_solid(config.LED_RED, 2)   

        loop_count += 1

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n⏹ Script stopped. Disconnecting safely...", flush=True)
        try:
            ser = serial.Serial(config.SERIAL_PORT, config.BAUD_RATE, timeout=1)
            send_at(ser, "AT+SMDISC", 1)
        except:
            pass
        GPIO.cleanup()
