import RPi.GPIO as GPIO
import time

# Waveshare SIM7080G HAT uses BCM GPIO 4 for the Power Key
PWR_KEY = 4

print("Configuring GPIO...")
GPIO.setmode(GPIO.BCM)
GPIO.setwarnings(False)
GPIO.setup(PWR_KEY, GPIO.OUT)

print("Toggling SIM7080G Power...")
# Simulate holding down the power button
GPIO.output(PWR_KEY, GPIO.HIGH)
time.sleep(0.5)
GPIO.output(PWR_KEY, GPIO.LOW)   # Press button
time.sleep(2)                    # Hold for 2 seconds
GPIO.output(PWR_KEY, GPIO.HIGH)  # Release button

print("Wake-up signal sent!")
print("Please wait 10-15 seconds for the modem to boot and register on the network.")

# Clean up GPIO so it doesn't interfere with your main script later
GPIO.cleanup()
