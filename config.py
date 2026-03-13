# ==========================================
#             HARDWARE SETTINGS
# ==========================================
DEVICE_ID = "1000"
SERIAL_PORT = "/dev/ttyS0"  # Waveshare HAT on RPi
BAUD_RATE = 115200

# GPIO Pins
POWER_KEY = 4
LED_GREEN = 26
LED_RED = 12

# ==========================================
#         VODAFONE M2M APN SETTINGS
# ==========================================
# Using the new, successful IoT APN!
APN = "m2m.vodafone.es"
APN_USER = "vodafone"
APN_PASS = "vodafone"

# ==========================================
#           COSTALGO MQTT SETTINGS
# ==========================================
MQTT_BROKER = "costalgo.com"
MQTT_PORT = "1883"
MQTT_USER = "device_uploader"
MQTT_PASSWORD = "mqttsymfony"
MQTT_TOPIC = f"devices/{DEVICE_ID}/telemetry"

# ==========================================
#           THINGSBOARD SETTINGS
# ==========================================
TB_BROKER = "demo.thingsboard.io"
TB_PORT = "1883"
TB_ACCESS_TOKEN = "pvplfny0neajl29qyyek"



