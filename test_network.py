import time
import serial
import RPi.GPIO as GPIO
import config
import random



def send_at(ser, command, wait=1.0):
    try:
        ser.reset_input_buffer()
        ser.write((command + "\r\n").encode())
        time.sleep(wait)
        if ser.in_waiting:
            return ser.read(ser.in_waiting).decode('utf-8', errors='ignore').strip()
    except:
        pass
    return ""

def main():
    print("=== PURE NETWORK & MQTT TEST ===")
    try:
        ser = serial.Serial(config.SERIAL_PORT, config.BAUD_RATE, timeout=1)
    except Exception as e:
        print(f"❌ Failed to open port: {e}")
        return

    print("\n1️⃣ Resetting Radio & Forcing GPS Off...")
    send_at(ser, "AT+CGNSPWR=0", 1)
    send_at(ser, "AT+CNACT=0,0", 2)
    send_at(ser, "AT+SMDISC", 1)

    print("\n2️⃣ Checking Vodafone Attachment...")
    for _ in range(10):
        att = send_at(ser, "AT+CGATT?", 1)
        if "+CGATT: 1" in att:
            print("   ✅ Attached to Network!")
            break
        time.sleep(2)

    print("\n3️⃣ Requesting IP Address...")
    send_at(ser, f'AT+CNCFG=0,1,"{config.APN}","","",0', 1)
    send_at(ser, "AT+CNACT=0,1", 2)

    has_ip = False
    for i in range(15):
        ip_resp = send_at(ser, "AT+CNACT?", 1)
        
        for line in ip_resp.split('\n'):
            line = line.strip()
            if '+CNACT: 0,1,"' in line and "0.0.0.0" not in line:
                print(f"   ✅ SUCCESS! Got IP: {line}")
                has_ip = True
                break
                
        if has_ip:
            break
            
        print(f"   ... waiting for IP (Attempt {i+1}/15)...")
        time.sleep(2)

    if not has_ip:
        print("   ❌ FAILED to get an IP address. Stopping test.")
        return

    print("\n4️⃣ Configuring MQTT (Costalgo)...")
    
    # 🐛 FIX: Replaced colon with a comma, and removed quotes around the port
    cmd_url = f'AT+SMCONF="URL","{config.MQTT_BROKER}",{config.MQTT_PORT}'
    print(f"   URL: {send_at(ser, cmd_url, 1).strip()}")
    
    cmd_cid = f'AT+SMCONF="CLIENTID","{config.DEVICE_ID}"'
    print(f"   CID: {send_at(ser, cmd_cid, 1).strip()}")
    
    cmd_usr = f'AT+SMCONF="USERNAME","{config.MQTT_USER}"'
    print(f"   USR: {send_at(ser, cmd_usr, 1).strip()}")
    
    cmd_pwd = f'AT+SMCONF="PASSWORD","{config.MQTT_PASSWORD}"'
    print(f"   PWD: {send_at(ser, cmd_pwd, 1).strip()}")
    
    cmd_cln = 'AT+SMCONF="CLEANSS",1'
    print(f"   CLN: {send_at(ser, cmd_cln, 1).strip()}")
    
    cmd_kee = 'AT+SMCONF="KEEPTIME",60'
    print(f"   KEE: {send_at(ser, cmd_kee, 1).strip()}")

    print("\n5️⃣ Connecting to Broker (AT+SMCONN)...")
    # Increased wait time just in case the handshake takes a moment
    conn_resp = send_at(ser, "AT+SMCONN", 15) 
    
    if "OK" in conn_resp: # Make sure this matches your variable name (conn or conn_resp)
        print("   ✅ CONNECTED TO BROKER SUCCESSFULLY!")
        
        print("\n6️⃣ Publishing Test Payload...")
        # Generate slightly changing dummy data to bypass server deduplication
        fake_bat = random.randint(85, 100)
        fake_temp = round(random.uniform(24.0, 26.0), 2)  # E.g., 25.34
        fake_humid = random.randint(45, 55)               # Integer! E.g., 50

        # Hardcoding lat/lon to 0.0 for the test script
        lat = 0.0
        lon = 0.0

        # Format matches Arduino: ID, bat, lat, lon, maxG, angZ, angX, altura, temp, humid
        payload = f"{config.DEVICE_ID},{fake_bat},{lat},{lon},0.000,0.00,0.00,0.00,{fake_temp},{fake_humid}"
        
        ser.write((f'AT+SMPUB="{config.MQTT_TOPIC}",{len(payload)},0,0\r\n').encode())
        time.sleep(1)
        ser.write(payload.encode())
        time.sleep(2)
        print("   ✅ Payload Sent!")

    else:
        print(f"   ❌ CONNECTION FAILED! Modem Response: {repr(conn_resp)}")

    print("\n7️⃣ Disconnecting...")
    send_at(ser, "AT+SMDISC", 1)
    send_at(ser, "AT+CNACT=0,0", 1)
    print("=== TEST COMPLETE ===")

if __name__ == "__main__":
    main()
