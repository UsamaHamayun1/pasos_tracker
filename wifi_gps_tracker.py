import time
import serial
import json
import threading
import RPi.GPIO as GPIO
import paho.mqtt.client as mqtt

# ================= CONFIGURATION =================
DEVICE_ID = "1000"

# MQTT
MQTT_BROKER = "costalgo.com"
MQTT_PORT = 1883
MQTT_TOPIC = f"devices/{DEVICE_ID}/telemetry"
MQTT_USER = "device_uploader"
MQTT_PASS = "mqttsymfony"
MQTT_CLIENT_ID = f"Pi_WiFi_{DEVICE_ID}"

# Hardware Pins
SERIAL_PORT = "/dev/ttyS0"
BAUD_RATE = 115200
LED_GREEN = 12  # MQTT Status
LED_RED = 26    # GPS Status

# Global State Variables (Shared between threads)
GPS_HAS_FIX = False
MQTT_CONNECTED = False
CURRENT_LAT = 0.0
CURRENT_LON = 0.0

# ================= LED CONTROLLER (Threaded) =================
def led_worker():
    """Handles complex blinking patterns independently"""
    GPIO.setmode(GPIO.BCM)
    GPIO.setwarnings(False)
    GPIO.setup(LED_GREEN, GPIO.OUT)
    GPIO.setup(LED_RED, GPIO.OUT)

    while True:
        # --- 1. HANDLE MQTT LED (Green) ---
        if MQTT_CONNECTED:
            GPIO.output(LED_GREEN, GPIO.HIGH) # Solid ON
        else:
            GPIO.output(LED_GREEN, GPIO.LOW)  # OFF

        # --- 2. HANDLE GPS LED (Red) ---
        if not GPS_HAS_FIX:
            # SEARCHING: Slow Blink (1 sec ON, 1 sec OFF)
            GPIO.output(LED_RED, GPIO.HIGH)
            time.sleep(1.0)
            GPIO.output(LED_RED, GPIO.LOW)
            time.sleep(1.0)
        else:
            # FIXED: Double Blink Heartbeat (Tick-Tick ... Sleep)
            # Blink 1
            GPIO.output(LED_RED, GPIO.HIGH)
            time.sleep(0.1)
            GPIO.output(LED_RED, GPIO.LOW)
            time.sleep(0.1)
            # Blink 2
            GPIO.output(LED_RED, GPIO.HIGH)
            time.sleep(0.1)
            GPIO.output(LED_RED, GPIO.LOW)
            # Wait 2 seconds
            time.sleep(2.0)

# ================= MQTT HANDLERS =================
def on_connect(client, userdata, flags, rc):
    global MQTT_CONNECTED
    if rc == 0:
        print("✅ MQTT Connected!")
        MQTT_CONNECTED = True
    else:
        print(f"❌ MQTT Connection Failed: {rc}")
        MQTT_CONNECTED = False

def on_disconnect(client, userdata, rc):
    global MQTT_CONNECTED
    print("⚠️ MQTT Disconnected")
    MQTT_CONNECTED = False

# ================= GPS PARSER =================
def parse_gps_line(line):
    global GPS_HAS_FIX, CURRENT_LAT, CURRENT_LON
    
    try:
        # We look for $GNGGA or $GPRMC
        if "$GNGGA" in line:
            parts = line.split(',')
            # Check if we have valid coordinates
            # parts[2] = Lat, parts[3] = N/S, parts[4] = Lon, parts[5] = E/W, parts[6] = Quality
            if len(parts) > 6 and parts[2] and parts[4] and parts[6] != '0':
                
                # Convert NMEA (ddmm.mmmm) to Decimal (dd.dddd)
                lat_raw = float(parts[2])
                lon_raw = float(parts[4])
                
                deg_lat = int(lat_raw / 100)
                min_lat = lat_raw % 100
                lat = deg_lat + (min_lat / 60)
                
                deg_lon = int(lon_raw / 100)
                min_lon = lon_raw % 100
                lon = deg_lon + (min_lon / 60)
                
                if parts[3] == 'S': lat = -lat
                if parts[5] == 'W': lon = -lon

                CURRENT_LAT = round(lat, 6)
                CURRENT_LON = round(lon, 6)
                GPS_HAS_FIX = True
            else:
                GPS_HAS_FIX = False

    except Exception:
        pass # Ignore malformed lines

# ================= MAIN =================
def main():
    print(f"\n🚀 STARTING WI-FI TRACKER ({DEVICE_ID})")
    
    # 1. Start LED Thread
    led_thread = threading.Thread(target=led_worker)
    led_thread.daemon = True # Kills thread when main program exits
    led_thread.start()

    # 2. Setup Serial (GPS)
    try:
        ser = serial.Serial(SERIAL_PORT, BAUD_RATE, timeout=1)
        # Turn on GPS Power via AT command just in case
        ser.write(b"AT+CGNSPWR=1\r\n") 
        time.sleep(0.5)
        ser.write(b"AT+CGNSTST=1\r\n") # Stream NMEA
    except Exception as e:
        print(f"❌ Serial Error: {e}")
        return

    # 3. Setup MQTT
    client = mqtt.Client(client_id=MQTT_CLIENT_ID)
    client.username_pw_set(MQTT_USER, MQTT_PASS)
    client.on_connect = on_connect
    client.on_disconnect = on_disconnect

    try:
        client.connect(MQTT_BROKER, MQTT_PORT, 60)
        client.loop_start() # Background network loop
    except Exception as e:
        print(f"❌ MQTT Connection Error: {e}")

    # 4. Main Loop
    print("📡 Listening for GPS...")
    last_publish = time.time()

    while True:
        # A. Read Serial Data
        if ser.in_waiting:
            try:
                line = ser.readline().decode('utf-8', errors='ignore').strip()
                parse_gps_line(line)
            except:
                pass

        # B. Publish every 3 seconds IF we have a fix
        if time.time() - last_publish > 3.0:
            if GPS_HAS_FIX and MQTT_CONNECTED:
                payload = f"{DEVICE_ID},100,{CURRENT_LAT},{CURRENT_LON},0.0,0.0,0.0,0.0,25.0,50"
                print(f"📤 Sent: {payload}")
                client.publish(MQTT_TOPIC, payload)
            elif not GPS_HAS_FIX:
                print("⏳ Searching for Satellites...")
            
            last_publish = time.time()

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n👋 Stopping...")
        GPIO.cleanup()
