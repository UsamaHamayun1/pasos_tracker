import time
import serial
import threading
import RPi.GPIO as GPIO

# --- CONFIG ---
DEVICE_ID = "1000"
MQTT_TOPIC = f"devices/{DEVICE_ID}/telemetry"

def send_at(ser, command, wait=1.5):
    ser.write((command + "\r\n").encode())
    time.sleep(wait)
    resp = ""
    if ser.in_waiting:
        resp = ser.read(ser.in_waiting).decode('utf-8', errors='ignore')
    return resp

def main():
    ser = serial.Serial("/dev/ttyS0", 115200, timeout=1)
    print("🚀 Starting Smart Tracker...")

    # 1. Check if already active
    status = send_at(ser, "AT+CNACT?")
    if "0,1" not in status:
        print("🌍 Activating Network...")
        send_at(ser, 'AT+CNCFG=0,1,"airtelwap.es","vodafone","vodafone",1')
        send_at(ser, "AT+CNACT=0,1", 3)
    else:
        print("✅ Network already active.")

    # 2. Check MQTT Status
    mqtt_status = send_at(ser, "AT+SMSTATE?")
    if "+SMSTATE: 1" not in mqtt_status:
        print("🔗 Connecting MQTT...")
        send_at(ser, f'AT+SMCONF="URL","costalgo.com",1883')
        send_at(ser, f'AT+SMCONF="CLIENTID","Pi_Vodafone_{DEVICE_ID}"')
        send_at(ser, 'AT+SMCONF="USERNAME","device_uploader"')
        send_at(ser, 'AT+SMCONF="PASSWORD","mqttsymfony"')
        send_at(ser, "AT+SMCONN", 5)
    else:
        print("✅ MQTT already connected.")

    # 3. Data Loop
    lat, lon = 40.4168, -3.7038
    while True:
        lat += 0.0001
        payload = f"{DEVICE_ID},100,{round(lat,6)},{round(lon,6)},0,0,0,0,25,50"
        print(f"📤 {payload}")
        
        # Publish
        send_at(ser, f'AT+SMPUB="{MQTT_TOPIC}","{len(payload)}",1,0', 0.5)
        ser.write(payload.encode())
        time.sleep(5)

if __name__ == "__main__":
    main()
