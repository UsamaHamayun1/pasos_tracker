import RPi.GPIO as GPIO
import time
import config

def setup():
    GPIO.setmode(GPIO.BCM)
    GPIO.setwarnings(False)
    
    # Setup Pins
    GPIO.setup(config.POWER_KEY, GPIO.OUT)
    GPIO.setup(config.LED_GREEN, GPIO.OUT)
    GPIO.setup(config.LED_RED, GPIO.OUT)
    GPIO.setup(config.LBO_PIN, GPIO.IN, pull_up_down=GPIO.PUD_UP)
    
    # Start: Red ON (Booting), Green OFF
    GPIO.output(config.LED_RED, GPIO.HIGH)
    GPIO.output(config.LED_GREEN, GPIO.LOW)

def get_battery():
    if GPIO.input(config.LBO_PIN) == GPIO.LOW: return 30
    return 100

def hard_reboot_modem():
    print("💀 HARDWARE: Toggling Power Key...")
    # Signal Error: Red ON
    GPIO.output(config.LED_RED, GPIO.HIGH)
    
    GPIO.output(config.POWER_KEY, GPIO.HIGH)
    time.sleep(1.2) 
    GPIO.output(config.POWER_KEY, GPIO.LOW)
    
    print(f"   ⏳ Waiting {config.BOOT_WAIT}s for boot...")
    time.sleep(config.BOOT_WAIT)

# --- LED VISUALS ---

def signal_success():
    """Quick Green Flash: Data Sent"""
    GPIO.output(config.LED_GREEN, GPIO.HIGH)
    time.sleep(0.1)
    GPIO.output(config.LED_GREEN, GPIO.LOW)

def signal_error():
    """Red Flash: Packet Failed"""
    GPIO.output(config.LED_RED, GPIO.HIGH)
    time.sleep(0.1)
    GPIO.output(config.LED_RED, GPIO.LOW)

def set_network_status(is_connected):
    """
    False = Red ON (Searching/Error)
    True  = Red OFF (Connected/OK)
    """
    if is_connected:
        GPIO.output(config.LED_RED, GPIO.LOW)
    else:
        GPIO.output(config.LED_RED, GPIO.HIGH)
