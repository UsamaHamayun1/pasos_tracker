# Pasos Tracker (Raspberry Pi Zero + SIM7080 over UART)

This repository contains a Python tracker that reads GPS data from a SIM7080 module and publishes telemetry using SIM7080 AT commands (mobile data + MQTT handled by the modem itself).

## 1) Hardware target

- Raspberry Pi Zero / Zero W
- SIM7080 NB-IoT/LTE-M HAT connected through UART pins
- Optional status LEDs on GPIO

## 2) UART wiring (Pi header, BCM numbering)

> **Important:** UART is 3.3V TTL only. Do **not** connect RS232 levels directly.

- Pi Pin 8 (GPIO14 / TXD)  -> SIM7080 RX
- Pi Pin 10 (GPIO15 / RXD) -> SIM7080 TX
- Pi GND                  -> SIM7080 GND
- Pi 5V/3V3 (per HAT spec) -> SIM7080 power input

If your HAT has a `PWRKEY` pin, keep it connected to `GPIO4` (default in `config.py`).

## 3) Enable UART on Raspberry Pi OS

Run:

```bash
sudo raspi-config
```

Then:

- `Interface Options` -> `Serial Port`
- `Login shell over serial?` -> **No**
- `Enable serial hardware?` -> **Yes**

Also verify `/boot/firmware/config.txt` (or `/boot/config.txt` depending on OS) contains:

```ini
enable_uart=1
core_freq=250
```

Reboot:

```bash
sudo reboot
```

## 4) Install project dependencies

```bash
cd /workspace/pasos_tracker
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## 5) Configure tracker

Edit `config.py`:

- `DEVICE_ID`
- `SERIAL_PORT` (default: `/dev/serial0`)
- APN and MQTT credentials
- GPIO pins if your wiring is different

Useful check after boot:

```bash
ls -l /dev/serial0
```

## 6) Quick modem sanity checks (UART)

Stop any process using the port, then:

```bash
python3 - <<'PY'
import serial, time
ser = serial.Serial('/dev/serial0', 115200, timeout=1)
for cmd in ['AT', 'ATI', 'AT+CPIN?', 'AT+CSQ', 'AT+CGNSPWR=1', 'AT+CGNSINF']:
    ser.write((cmd+'\r\n').encode())
    time.sleep(0.8)
    print('\n>>>', cmd)
    print(ser.read(ser.in_waiting or 1).decode(errors='ignore'))
ser.close()
PY
```

Expected minimum result: `AT` -> `OK`

## 7) Run tracker

```bash
python3 main.py
```

## 8) Optional systemd service

Create `/etc/systemd/system/pasos_tracker.service`:

```ini
[Unit]
Description=Pasos Tracker Service
After=network.target

[Service]
Type=simple
User=pi
WorkingDirectory=/workspace/pasos_tracker
ExecStart=/usr/bin/python3 -u /workspace/pasos_tracker/main.py
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```

Enable/start:

```bash
sudo systemctl daemon-reload
sudo systemctl enable pasos_tracker
sudo systemctl start pasos_tracker
sudo systemctl status pasos_tracker
```

Logs:

```bash
journalctl -u pasos_tracker -f
```

## 9) Notes specific to SIM7080 NB-IoT/LTE-M

- Ensure your SIM and APN are provisioned for **NB-IoT/LTE-M data**.
- In poor coverage areas, attach can take time; keep antenna connected.
- If MQTT works intermittently, verify APN and radio mode with operator.

---

If you want, next step I can add an automated `modem_doctor.py` script to check UART, SIM, signal, network attach, and GPS in one command.
