import random
import config
from modules import modem

def get_data(ser):
    # --- REAL GPS CHECK ---
    # resp = modem.send_at(ser, "AT+CGNSINF", 0.2, False)
    # if "+CGNSINF: 1,1," in resp:
    #     try:
    #         parts = resp.split('+CGNSINF: ')[1].split(',')
    #         return {"lat": parts[3], "lon": parts[4], "speed": parts[6], "source": "REAL 🛰️"}
    #     except: pass
    
    # --- FAKE / RAIN MODE ---
    # Simulates a Paso moving in Madrid
    lat = 40.4168 + random.uniform(-0.0005, 0.0005)
    lon = -3.7038 + random.uniform(-0.0005, 0.0005)
    return {"lat": f"{lat:.6f}", "lon": f"{lon:.6f}", "speed": "1.2", "source": "TEST ☔"}
