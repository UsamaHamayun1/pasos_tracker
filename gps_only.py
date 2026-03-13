import time
import serial
import config

def send_at(ser, command, wait=1.0):
    try:
        ser.reset_input_buffer()
        ser.write((command + "\r\n").encode())
        time.sleep(wait)
        if ser.in_waiting:
            return ser.read(ser.in_waiting).decode("utf-8", errors="ignore").strip()
    except Exception:
        pass
    return ""

def get_gps(ser):
    resp = send_at(ser, "AT+CGNSINF", 1)
    lat, lon, sats = 0.0, 0.0, 0
    locked = False
    try:
        if "+CGNSINF:" in resp:
            data = resp.split("+CGNSINF:")[1].strip().split(",")
            
            # Extract Sats (usually index 14 or 15 on SIM7080)
            if len(data) >= 15 and data[14] != "": 
                sats = int(data[14])
            elif len(data) >= 16 and data[15] != "": 
                sats = int(data[15])
            
            # Extract Lat/Lon (index 3 and 4)
            if len(data) >= 5 and data[3] != "" and data[4] != "":
                lat = round(float(data[3]), 6)
                lon = round(float(data[4]), 6)
                if lat != 0.0 and lon != 0.0:
                    locked = True
    except Exception:
        pass
    return lat, lon, sats, locked

def main():
    print("=== PURE GPS ISOLATION TEST (WITH COLD START) ===")

    try:
        ser = serial.Serial(config.SERIAL_PORT, config.BAUD_RATE, timeout=1)
    except Exception as e:
        print(f"❌ Port error: {e}")
        return

    print("1️⃣ Shutting down cellular network to maximize battery for GPS...")
    send_at(ser, "AT+CNACT=0,0", 1)
    send_at(ser, "AT+CFUN=0", 2) # Airplane mode (shuts off network radio completely)

    print("2️⃣ Powering ON GPS Antenna...")
    send_at(ser, "AT+CGNSPWR=1", 2)
    
    # --- GPS COLD START ---
    print("   🥶 Wiping old satellite memory (AT+CGNSCOLD)...")
    send_at(ser, "AT+CGNSCOLD", 2)

    print("\n📡 Entering tracking loop (updating every 5 seconds). Press Ctrl+C to stop.\n")
    
    while True:
        lat, lon, sats, locked = get_gps(ser)
        
        # Checking if sats > 0 to prevent printing ghost locks
        if locked and sats > 0:
            print(f"✅ GPS LOCKED | Sats: {sats:02d} | Lat: {lat}, Lon: {lon}")
        else:
            print(f"⏳ Searching for satellites... | Sats in view: {sats}")
            
        time.sleep(5)

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n⏹ Script stopped by user.")
        print("🛑 Turning OFF GPS and restoring Cellular Radio to save battery...")
        try:
            ser = serial.Serial(config.SERIAL_PORT, config.BAUD_RATE, timeout=1)
            send_at(ser, "AT+CGNSPWR=0", 1) # Turn off GPS
            send_at(ser, "AT+CFUN=1", 2)    # Turn network radio back on for future tests
        except:
            pass
        print("Goodbye!")
