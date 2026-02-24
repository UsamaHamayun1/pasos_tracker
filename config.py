# ==========================================
#             HARDWARE SETTINGS
# ==========================================
DEVICE_ID = "1000"
SERIAL_PORT = "/dev/serial0"  # Recommended stable alias on Raspberry Pi
BAUD_RATE = 115200

# GPIO Pins (BCM)
POWER_KEY = 4
LED_GREEN = 12
LED_RED = 26

# ==========================================
#             CELLULAR/APN SETTINGS
# ==========================================
# Keep credentials aligned with your operator/SIM.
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
