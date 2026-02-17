# ================= CONFIGURATION =================
DEVICE_ID = "1000"

# --- SMART APN LIST (Auto-Detect) ---
# The script will try these one by one until it works.
APN_LIST = [
    # 1. Movistar (Your current success)
    {"apn": "movistar.es", "user": "MOVISTAR", "pass": "MOVISTAR"},
    
    # 2. Vodafone (Standard)
    {"apn": "airtelwap.es", "user": "vodafone", "pass": "vodafone"},
    
    # 3. Orange
    {"apn": "orangeworld", "user": "orange", "pass": "orange"},
    
    # 4. Generic / Roaming (Used by many 'activar.es' type cards)
    {"apn": "internet", "user": "", "pass": ""},
    
    # 5. Digi
    {"apn": "internet.digimobil.es", "user": "digi", "pass": "digi"}
]

# MQTT Settings
MQTT_BROKER = "costalgo.com"
MQTT_TOPIC = f"devices/{DEVICE_ID}/telemetry"
MQTT_USER = "device_uploader"
MQTT_PASS = "mqttsymfony"
MQTT_CLIENT_ID = f"Pi_{DEVICE_ID}"

# Hardware Pins
SERIAL_PORT = "/dev/ttyS0" 
BAUD_RATE = 115200
POWER_KEY = 4
LED_GREEN = 25
LED_RED = 26
LBO_PIN = 21

# Timings
UPDATE_INTERVAL = 2.0
BOOT_WAIT = 15


#  LEDS 
LED_GREEN = 12 
LED_RED = 26 
LBO_PIN = 21
