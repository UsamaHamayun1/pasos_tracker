import time
import serial
import paho.mqtt.client as mqtt
import config
import RPi.GPIO as GPIO
import json

# Global flag to track MQTT health
mqtt_connected = False

# ==========================================
#             HARDWARE SETUP
# ==========================================
def setup_hardware():
    GPIO.setmode(GPIO.BCM)
    GPIO.setwarnings(False)
    GPIO.setup(config.LED_GREEN, GPIO.OUT)
    GPIO.setup(config.LED_RED, GPIO.OUT)
    GPIO.setup(config.POWER_KEY, GPIO.OUT)
    
    # Blink to confirm start
    GPIO.output(config.LED_GREEN, GPIO.HIGH); GPIO.output(config.LED_RED, GPIO.HIGH)
    time.sleep(1)
    GPIO.output(config.LED_GREEN, GPIO.LOW); GPIO.output(config.LED_RED, GPIO.LOW)
    print("🔌 Hardware Initialized.", flush=True)

def send_at(ser, command, wait=0.2):
    if ser is None: return ""
    try:
        ser.write((command + "\r\n").encode())
        time.sleep(wait)
        if ser.in_waiting:
            return ser.read(ser.in_waiting).decode('utf-8', errors='ignore').strip()
    except:
        return ""
    return ""

def get_signal_strength(ser):
    resp = send_at(ser, "AT+CSQ")
    if "+CSQ:" in resp:
        # Response is usually "+CSQ: 27,99"
        try:
            sig = resp.split(":")[1].strip().split(",")[0]
            return f"{sig}/31"
        except:
            return "?/31"
    return "No Signal"

# MQTT Callbacks
def on_connect(client, userdata, flags, rc):
    global mqtt_connected
    if rc == 0: mqtt_connected = True
def on_disconnect(client, userdata, rc):
    global mqtt_connected
    mqtt_connected = False

# ==========================================
#                 MAIN LOOP
# ==========================================
def main():
    global mqtt_connected
    setup_hardware()
    
    # 1. Setup MQTT with Callbacks
    client_algo = mqtt.Client(client_id=f"Algo_{config.DEVICE_ID}")
    client_algo.username_pw_set(config.MQTT_USER, config.MQTT_PASSWORD)
    client_algo.on_connect = on_connect
    client_algo.on_disconnect = on_disconnect
    
    client_tb = mqtt.Client(client_id=f"TB_{config.DEVICE_ID}")
    client_tb.username_pw_set(config.TB_ACCESS_TOKEN)

    try:
        client_algo.connect(config.MQTT_BROKER, config.MQTT_PORT, 60)
        client_tb.connect(config.TB_BROKER, config.TB_PORT, 60)
        client_algo.loop_start()
        client_tb.loop_start()
        print("✅ MQTT Clients Started.")
    except Exception as e:
        print(f"❌ MQTT Init Error: {e}")

    # 2. Setup Modem
    ser = serial.Serial(config.SERIAL_PORT, config.BAUD_RATE, timeout=1)
    # Ensure GPS is ON
    send_at(ser, "AT+CGNSPWR=1") 
    
    print(f"🚀 Tracker Running. ID: {config.DEVICE_ID}")

    while True:
        try:
            # A. Check Network Signal
            sig_str = get_signal_strength(ser)
            
            # B. Check MQTT Status
            mqtt_status = "ONLINE" if mqtt_connected else "OFFLINE"
            
            # C. Check GPS
            resp = send_at(ser, "AT+CGNSINF", 0.3)
            
            if "+CGNSINF: 1,1," in resp:
                # --- FIX ACQUIRED ---
                parts = resp.split('+CGNSINF: ')[1].split(',')
                lat, lon, speed, sats = parts[3], parts[4], parts[6], parts[14]

                # Publish
                payload_algo = f"{config.DEVICE_ID},100,{lat},{lon},0,0,0,0,25,50"
                client_algo.publish(config.MQTT_TOPIC, payload_algo, qos=0)
                
                payload_tb = {"latitude": float(lat), "longitude": float(lon), "speed": float(speed), "sats": int(sats)}
                client_tb.publish("v1/devices/me/telemetry", json.dumps(payload_tb), qos=0)

                # Log SUCCESS
                print(f"📡 Sig: {sig_str} | ☁️ MQTT: {mqtt_status} | 🌍 FIX: {lat},{lon} (Sats:{sats})", flush=True)
                
                # Green Blink
                GPIO.output(config.LED_RED, GPIO.LOW)
                GPIO.output(config.LED_GREEN, GPIO.HIGH)
                time.sleep(0.2)
                GPIO.output(config.LED_GREEN, GPIO.LOW)
                
            else:
                # --- SEARCHING ---
                sats = "0"
                if "+CGNSINF: 1,0," in resp:
                    p = resp.split(',')
                    if len(p) > 14: sats = p[14]
                
                # Log SEARCHING (This is what you wanted!)
                print(f"📡 Sig: {sig_str} | ☁️ MQTT: {mqtt_status} | ⏳ GPS Searching... (Sats:{sats})", flush=True)
                
                # Red Blink
                GPIO.output(config.LED_GREEN, GPIO.LOW)
                GPIO.output(config.LED_RED, GPIO.HIGH)
                time.sleep(0.1)
                GPIO.output(config.LED_RED, GPIO.LOW)

            # Wait loop
            time.sleep(3)

        except Exception as e:
            print(f"⚠️ Loop Error: {e}", flush=True)
            time.sleep(2)

if __name__ == "__main__":
    main()
