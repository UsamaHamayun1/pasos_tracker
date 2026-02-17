# ==========================================
#             HARDWARE SETTINGS
# ==========================================
DEVICE_ID = "1000"
SERIAL_PORT = "/dev/ttyS0"  # Keep S0 for Waveshare HAT on RPi
BAUD_RATE = 115200

# GPIO Pins
LED_PIN = 25
LBO_PIN = 21
POWER_KEY = 4
LED_GREEN = 12  # From our earlier status logic
LED_RED = 26    # From our earlier status logic

# ==========================================
#             VODAFONE APN SETTINGS
# ==========================================
APN = "airtelwap.es"
APN_USER = "vodafone"
APN_PASS = "vodafone"

# ==========================================
#           COSTALGO MQTT SETTINGS
# ==========================================
MQTT_BROKER = "costalgo.com"
MQTT_PORT = 1883
MQTT_USER = "device_uploader"
MQTT_PASSWORD = "mqttsymfony"
MQTT_TOPIC = "devices/1000/telemetry"

# ==========================================
#           THINGSBOARD SETTINGS
# ==========================================
TB_BROKER = "demo.thingsboard.io"
TB_PORT = 1883
TB_ACCESS_TOKEN = "pvplfny0neajl29qyyek"


## LEDS 
LED_GREEN =26
LED_RED = 12
