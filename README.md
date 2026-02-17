

### **1. Git Push Commands**

Run these inside your `pasos_tracker` folder to save your Master Script to GitHub:

```bash
git add main.py
git commit -m "Final Master Script: Real-time dual-cloud + Status LEDs + Verbose Logging"
git push

```

---

### **2. The `README.md` File**

Create this file so anyone (including future you) knows exactly how to set up the tracker.

**File Name:** `README.md`

```markdown
# ✝️ Pasos Tracker - Semana Santa (Real-Time)

This project is a high-frequency GPS tracker designed for Semana Santa processions. It uses a **Raspberry Pi + SIM7080G** to send location data every 3 seconds to **CostAlgo** and **ThingsBoard**.

## 🚀 Features
* **Real-Time Tracking:** ~3-second updates.
* **Dual-Cloud:** Sends data to CostAlgo (CSV) and ThingsBoard (JSON) simultaneously.
* **Resilient:** Auto-restarts on crash or reboot.
* **Visual Status:** * 🔴 **Red Blink:** Searching for GPS / No Fix.
    * 🟢 **Green Blink:** GPS Fixed & Data Sent.
* **Live Monitoring:** Reports Signal Strength (RSSI) and Satellite count in logs.

---

## ⚙️ Configuration
All settings are stored in `config.py`.

### **How to Change Device ID**
1. Open the configuration file:
   ```bash
   nano config.py

```

2. Change the line:
```python
DEVICE_ID = "1000"  # Change this number for each Paso (e.g., 1001, 1002)

```


3. Save and Exit (`Ctrl+O`, `Enter`, `Ctrl+X`).
4. Restart the service:
```bash
sudo systemctl restart pasos_tracker

```



---

## 🔋 Power Management (Critical)

The Raspberry Pi WiFi chip can shut down if voltage drops during a GSM transmission. **You must disable Power Save.**

### **Check Status**

```bash
iw dev wlan0 get power_save

```

### **Turn OFF Power Save (Manual)**

```bash
sudo iw dev wlan0 set power_save off

```

### **Make it Permanent (Boot)**

Add the line `/sbin/iw dev wlan0 set power_save off` to `/etc/rc.local` before `exit 0`.

---

## 🛠️ Service Installation (Auto-Start)

To make the tracker start automatically when the battery is plugged in:

### **1. Create Service File**

```bash
sudo nano /etc/systemd/system/pasos_tracker.service

```

**Paste this content:**

```ini
[Unit]
Description=Pasos Tracker Service
After=network.target multi-user.target

[Service]
Type=simple
User=root
WorkingDirectory=/home/semanasanta/pasos_tracker
ExecStart=/usr/bin/python3 -u /home/semanasanta/pasos_tracker/main.py
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target

```

### **2. Enable & Start**

```bash
sudo systemctl daemon-reload
sudo systemctl enable pasos_tracker.service
sudo systemctl start pasos_tracker.service

```

---

## 📡 Monitoring & Debugging

### **View Live Logs**

See what the tracker is doing in real-time (Signal, GPS, MQTT):

```bash
journalctl -u pasos_tracker -f

```

*Example Output:*

> `📡 Sig: 27/31 | ☁️ MQTT: ONLINE | ⏳ GPS Searching... (Sats:0)`

### **LED Codes**

| LED | Pattern | Meaning |
| --- | --- | --- |
| 🔴 **RED** | Short Blink (3s) | System Running, Searching for Satellites |
| 🟢 **GREEN** | Short Blink (3s) | **Success!** GPS Fixed & Data Sent |
| 🔴 **RED** | Fast Double Blink | Error / Retrying |

---

## 🔌 Wiring (GPIO BCM)

* **Green LED:** Pin 12 (Phys 32)
* **Red LED:** Pin 26 (Phys 37)
* **Power Key:** Pin 4

```

---

### **3. Commit the README**
Once you have created the file, push it to GitHub too:

```bash
git add README.md
git commit -m "Added comprehensive documentation and setup guide"
git push

```
