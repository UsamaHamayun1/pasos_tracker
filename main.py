import time
import serial
import threading
import RPi.GPIO as GPIO

# ================= CONFIGURATION =================
DEVICE_ID = "1000"
MQTT_BROKER = "costalgo.com"
MQTT_TOPIC = f"devices/{DEVICE_ID}/telemetry"

APN = "airtelwap.es"
APN_USER = "vodafone"
APN_PASS = "vodafone"

SERIAL_PORT = "/dev/ttyS0"
BAUD_RATE = 115200
LED_GREEN = 12  # MQTT Status
LED_RED = 26    # GPS Fix Status

# Global State
MQTT_CONNECTED = False
GPS_HAS_FIX = False
CURRENT_LAT = 0.0
CURRENT_LON = 0.0

# ================= LED WORKER =================
def led_worker():
    GPIO.setmode(GPIO.BCM)
    GPIO.setwarnings(False)
    GPIO.setup(LED_GREEN, GPIO.OUT)
    GPIO.setup(LED_RED, GPIO.OUT)

    while True:
        # Green LED: Solid if MQTT is alive
        GPIO.output(LED_GREEN, GPIO.HIGH if MQTT_CONNECTED else GPIO.LOW)

        # Red LED Logic
        if GPS_HAS_FIX:
            # Heartbeat Double-Blink (Fix Found)
            GPIO.output(LED_RED, GPIO.HIGH); time.sleep(0.1); GPIO.output(LED_RED, GPIO.LOW); time.sleep(0.1)
            GPIO.output(LED_RED, GPIO.HIGH); time.sleep(0.1); GPIO.output(LED_RED, GPIO.LOW)
            time.sleep(2.0)
        else:
            # Slow blink (Searching for Satellites)
            GPIO.output(LED_RED, GPIO.HIGH); time.sleep(1.0); GPIO.output(LED_RED, GPIO.LOW); time.sleep(1.0)

# ================= MODEM & GPS ENGINE =================
def send_at(ser, command, wait=1.0):
    ser.write((command + "\r\n").encode())
    time.sleep(wait)
    resp = ""
    if ser.in_waiting:
        resp = ser.read(ser.in_waiting).decode('utf-8', errors='ignore')
    return resp

def setup_modem(ser):
    global MQTT_CONNECTED
    print("🛠️ Initializing Modem & GPS...")
    
    # Power on GPS
    send_at(ser, "AT+CGNSPWR=1", 1)
    # Set GPS to high accuracy mode
    send_at(ser, "AT+CGNSCOLD", 1) 
    
    # Setup Network
    status = send_at(ser, "AT+CNACT?")
    if "0,1" not in status:
        send_at(ser, f'AT+CNCFG=0,1,"{APN}","{APN_USER}","{APN_PASS}",1')
        send_at(ser, "AT+CNACT=0,1", 3)

    # Setup MQTT
    mqtt_status = send_at(ser, "AT+SMSTATE?")
    if "+SMSTATE: 1" not in mqtt_status:
        send_at(ser, f'AT+SMCONF="URL","{MQTT_BROKER}",1883')
        send_at(ser, f'AT+SMCONF="CLIENTID","Pi_GPS_{DEVICE_ID}"')
        send_at(ser, 'AT+SMCONF="USERNAME","device_uploader"')
        send_at(ser, 'AT+SMCONF="PASSWORD","mqttsymfony"')
        if "OK" in send_at(ser, "AT+SMCONN", 5):
            MQTT_CONNECTED = True

def get_actual_gps(ser):
    """Requests GPS info and parses the response"""
    global GPS_HAS_FIX, CURRENT_LAT, CURRENT_LON
    
    resp = send_at(ser, "AT+CGNSINF", 0.5)
    # Response format: +CGNSINF: <GNSS run status>,<Fix status>,<UTC date & Time>,<Latitude>,<Longitude>,<MSL Altitude>,<Speed Over Ground>,<Course Over Ground>,<Fix Mode>,<Reserved1>,<HDOP>,<PDOP>,<VDOP>,<Reserved2>,<GNSS Satellites Used>,<GNSS Satellites Viewed>,<Reserved3>,<C/N0 max>,<HPA>,<VPA>
    
    if "+CGNSINF: 1,1" in resp:
        try:
            parts = resp.split(',')
            CURRENT_LAT = float(parts[3])
            CURRENT_LON = float(parts[4])
            GPS_HAS_FIX = True
            return True
        except (IndexError, ValueError):
            pass
            
    GPS_HAS_FIX = False
    return False

def publish_telemetry(ser, payload):
    cmd = f'AT+SMPUB="{MQTT_TOPIC}","{len(payload)}",1,0'
    ser.write((cmd + "\r\n").encode())
    time.sleep(0.5) 
    ser.write(payload.encode())
    time.sleep(1.0)

# ================= MAIN LOOP =================
def main():
    global MQTT_CONNECTED
    
    threading.Thread(target=led_worker, daemon=True).start()
    ser = serial.Serial(SERIAL_PORT, BAUD_RATE, timeout=1)

    setup_modem(ser)

    print("\n📡 System Active. Waiting for GPS fix...")
    last_pub = 0

    while True:
        try:
            # 1. Update Connection State
            if time.time() - last_pub > 10: # Check status every 10s
                m_state = send_at(ser, "AT+SMSTATE?", 0.2)
                MQTT_CONNECTED = ("+SMSTATE: 1" in m_state)
                if not MQTT_CONNECTED:
                    setup_modem(ser)

            # 2. Get Real GPS Data
            if get_actual_gps(ser) and MQTT_CONNECTED:
                # Format: ID, Battery, Lat, Lon, Speed, Course, Alt, Sats, Temp, Hum
                payload = f"{DEVICE_ID},100,{CURRENT_LAT},{CURRENT_LON},0,0,0,0,25,50"
                
                print(f"📤 Real GPS: {CURRENT_LAT}, {CURRENT_LON}")
                publish_telemetry(ser, payload)
                last_pub = time.time()
                time.sleep(5) 
            else:
                if not GPS_HAS_FIX:
                    print("⏳ No GPS Fix yet. Take the antenna outside!")
                time.sleep(2)

        except KeyboardInterrupt:
            GPIO.cleanup()
            break
        except Exception as e:
            print(f"Error: {e}")
            time.sleep(5)

if __name__ == "__main__":
    main()
