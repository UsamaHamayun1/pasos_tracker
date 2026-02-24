import time
import serial
import json
import config
import RPi.GPIO as GPIO


# ==========================================
#             HARDWARE SETUP
# ==========================================
def setup_hardware():
    GPIO.setmode(GPIO.BCM)
    GPIO.setwarnings(False)
    GPIO.setup(config.LED_GREEN, GPIO.OUT)
    GPIO.setup(config.LED_RED, GPIO.OUT)
    GPIO.setup(config.POWER_KEY, GPIO.OUT)

    GPIO.output(config.LED_GREEN, GPIO.HIGH)
    GPIO.output(config.LED_RED, GPIO.HIGH)
    time.sleep(1)
    GPIO.output(config.LED_GREEN, GPIO.LOW)
    GPIO.output(config.LED_RED, GPIO.LOW)
    print("🔌 Hardware Initialized.", flush=True)


def send_at(ser, command, wait=0.5, clear_input=True):
    if ser is None:
        return ""
    try:
        if clear_input:
            ser.reset_input_buffer()
        ser.write((command + "\r\n").encode())
        time.sleep(wait)
        if ser.in_waiting:
            return ser.read(ser.in_waiting).decode("utf-8", errors="ignore")
    except Exception:
        return ""
    return ""


def get_signal_strength(ser):
    resp = send_at(ser, "AT+CSQ", 0.3)
    if "+CSQ:" in resp:
        try:
            sig = resp.split(":")[1].strip().split(",")[0]
            return f"{sig}/31"
        except Exception:
            return "?/31"
    return "No Signal"


def ensure_data_session(ser):
    status = send_at(ser, "AT+CNACT?", 1.0)
    if "+CNACT: 0,1," in status and "0.0.0.0" not in status:
        return True

    print("🌍 Activating mobile data via SIM7080...", flush=True)
    send_at(ser, "AT+SMDISC", 1)
    send_at(ser, "AT+CNACT=0,0", 1)
    send_at(
        ser,
        f'AT+CNCFG=0,1,"{config.APN}","{config.APN_USER}","{config.APN_PASS}",0',
        0.8,
    )
    send_at(ser, "AT+CNACT=0,1", 4.5)
    status = send_at(ser, "AT+CNACT?", 1.0)
    ok = "+CNACT: 0,1," in status and "0.0.0.0" not in status
    print("✅ Data session active." if ok else "❌ Data session failed.", flush=True)
    return ok


def ensure_mqtt_connected(ser):
    mqtt_state = send_at(ser, "AT+SMSTATE?", 0.5)
    if "+SMSTATE: 1" in mqtt_state:
        return True

    print("🔗 Connecting MQTT through SIM7080 AT stack...", flush=True)
    send_at(ser, "AT+SMDISC", 1, clear_input=False)
    send_at(ser, f'AT+SMCONF="URL","{config.MQTT_BROKER}",{config.MQTT_PORT}', 0.5)
    send_at(ser, f'AT+SMCONF="USERNAME","{config.MQTT_USER}"', 0.5)
    send_at(ser, f'AT+SMCONF="PASSWORD","{config.MQTT_PASSWORD}"', 0.5)
    send_at(ser, f'AT+SMCONF="CLIENTID","Pi_{config.DEVICE_ID}"', 0.5)

    resp = send_at(ser, "AT+SMCONN", 5)
    ok = "OK" in resp
    print("✅ MQTT connected." if ok else f"❌ MQTT connect failed: {resp.strip()}", flush=True)
    return ok


def publish_mqtt(ser, topic, payload):
    cmd = f'AT+SMPUB="{topic}","{len(payload)}",1,0'
    ser.write((cmd + "\r\n").encode())

    start = time.time()
    while time.time() - start < 5:
        if ser.in_waiting:
            resp = ser.read(ser.in_waiting).decode("utf-8", errors="ignore")
            if ">" in resp:
                ser.write(payload.encode())
                time.sleep(1.2)
                ack = ser.read(ser.in_waiting).decode("utf-8", errors="ignore")
                return "OK" in ack
        time.sleep(0.05)
    return False


def parse_gps_fix(resp):
    if "+CGNSINF: 1,1," not in resp:
        return None
    try:
        parts = resp.split("+CGNSINF: ")[1].split(",")
        lat = float(parts[3])
        lon = float(parts[4])
        speed = float(parts[6] or 0)
        sats = int(parts[14] or 0)
        return lat, lon, speed, sats
    except Exception:
        return None


def get_sat_count_no_fix(resp):
    if "+CGNSINF: 1,0," not in resp:
        return 0
    p = resp.split(",")
    if len(p) > 14:
        try:
            return int(p[14] or 0)
        except Exception:
            return 0
    return 0


def main():
    setup_hardware()

    ser = serial.Serial(config.SERIAL_PORT, config.BAUD_RATE, timeout=1)
    send_at(ser, "AT")
    send_at(ser, "AT+CGNSPWR=1")

    if not ensure_data_session(ser):
        print("🛑 Cannot continue without mobile data session.", flush=True)
        return

    if not ensure_mqtt_connected(ser):
        print("🛑 Cannot continue without MQTT connection over SIM7080.", flush=True)
        return

    print(f"🚀 Tracker Running via SIM7080. ID: {config.DEVICE_ID}", flush=True)

    while True:
        try:
            if not ensure_data_session(ser):
                time.sleep(3)
                continue
            if not ensure_mqtt_connected(ser):
                time.sleep(3)
                continue

            sig_str = get_signal_strength(ser)
            resp = send_at(ser, "AT+CGNSINF", 0.4)
            fix = parse_gps_fix(resp)

            if fix:
                lat, lon, speed, sats = fix
                payload_algo = f"{config.DEVICE_ID},100,{lat},{lon},0,0,0,0,25,50"
                sent = publish_mqtt(ser, config.MQTT_TOPIC, payload_algo)

                if sent:
                    print(
                        f"📡 Sig: {sig_str} | ☁️ MQTT(AT): ONLINE | 🌍 FIX: {lat},{lon} (Sats:{sats})",
                        flush=True,
                    )
                    GPIO.output(config.LED_RED, GPIO.LOW)
                    GPIO.output(config.LED_GREEN, GPIO.HIGH)
                    time.sleep(0.2)
                    GPIO.output(config.LED_GREEN, GPIO.LOW)
                else:
                    print("⚠️ GPS fix available but publish failed, will retry.", flush=True)

                # Optional TB payload kept in log only while transport is AT MQTT single broker.
                tb_payload = {"latitude": lat, "longitude": lon, "speed": speed, "sats": sats}
                _ = json.dumps(tb_payload)
            else:
                sats = get_sat_count_no_fix(resp)
                print(
                    f"📡 Sig: {sig_str} | ☁️ MQTT(AT): ONLINE | ⏳ GPS Searching... (Sats:{sats})",
                    flush=True,
                )
                GPIO.output(config.LED_GREEN, GPIO.LOW)
                GPIO.output(config.LED_RED, GPIO.HIGH)
                time.sleep(0.1)
                GPIO.output(config.LED_RED, GPIO.LOW)

            time.sleep(3)
        except Exception as e:
            print(f"⚠️ Loop Error: {e}", flush=True)
            time.sleep(2)


if __name__ == "__main__":
    main()
