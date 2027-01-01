# Deploying the cloud side on GCP

Allow about 45 minutes the first time. Everything runs in the browser, so nothing needs to be installed on the laptop.

Keep a private note (not in this repo and not in a chat) for the **static IP**, the **four MQTT passwords** and the **ranger login**.

## 1. Create the VM

1. Open the [Google Cloud console](https://console.cloud.google.com), choose or create a project, and make sure billing (free trial or course credit) is active.
2. **Compute Engine → VM instances → Create instance.** Enable the Compute Engine API if it asks.
   * Name `kepalaair`
   * Region **asia-southeast1 (Singapore)**
   * Machine type **e2-small**
   * Boot disk: **Ubuntu 24.04 LTS, x86/64**, 20 GB. Do not use 26.04: the setup script installs MongoDB for 24.04.
   * Firewall: tick **Allow HTTP traffic** and **Allow HTTPS traffic**.
3. **VPC network → IP addresses:** find the VM's external address and change it from *Ephemeral* to **Static**. Write it down as `<STATIC_IP>`. Do this **before** step 2, because the broker certificate contains the IP.
4. **VPC network → Firewall → Create firewall rule:**
   * Name `kepalaair-mqtts`, direction Ingress, targets **All instances in the network**
   * Source `0.0.0.0/0`, protocol TCP, port **8883**
   * Do not open 1883 or 27017. Those stay inside the VM.

## 2. Install everything

On the VM instances page, click **SSH** next to `kepalaair`. Then run these lines one at a time:

```bash
sudo apt-get update && sudo apt-get install -y git openssl curl nano   # the minimal Ubuntu image has no git
sudo git clone https://github.com/rambutdurian/KepalaAir.git /opt/kepalaair
cd /opt/kepalaair
sudo cp .env.example .env
sudo sed -i "s/^KA_SECRET_KEY=.*/KA_SECRET_KEY=$(openssl rand -hex 32)/" .env
sudo bash cloud/deploy/setup_vm.sh <STATIC_IP>
```

Near the end, the script prints four MQTT passwords **once** (`upstream`, `downstream`, `ingest`, `api`). Save all four in the private note.

Now give the two cloud services their passwords:

```bash
sudo nano /opt/kepalaair/.env
```

Replace `change-me` after `KA_MQTT_INGEST_PASS=` and `KA_MQTT_API_PASS=`. Save with Ctrl+O, Enter, then Ctrl+X. Then restart them:

```bash
sudo systemctl restart kepalaair-ingest kepalaair-api
```

Create a ranger login (it asks for a password of at least 8 characters, and shows nothing while you type):

```bash
cd /opt/kepalaair/cloud
sudo -u kepalaair KEPALAAIR_ENV_FILE=/opt/kepalaair/.env ../.venv/bin/python -m kepalaair.api create-ranger ranger1 "Ranger 1"
```

## 3. Check it

```bash
systemctl is-active mosquitto mongod kepalaair-ingest kepalaair-api nginx   # five times "active"
curl http://localhost/api/health                                             # {"api":true,"db":true,"ingest":true}
```

Then open `http://<STATIC_IP>/` in a browser. Type `http://`, because HTTPS is not set up.

| Problem | Look at |
|---|---|
| `mosquitto` is not active | `sudo journalctl -u mosquitto -n 30` and `sudo tail /var/log/mosquitto/mosquitto.log` |
| `"ingest":false` | `sudo journalctl -u kepalaair-ingest -n 30`. Usually a wrong password in `.env` |
| The page does not open | Is "Allow HTTP traffic" ticked on the VM? Did the address change to `https://`? |
| The boards cannot connect | Firewall rule for 8883, and the IP in `secrets.h` must be the one given to `setup_vm.sh` |

If the IP changes, run `setup_vm.sh` again with the new one. The CA and the passwords stay the same.

## 4. Test without hardware

The simulator pretends to be both boards. Run it on the VM:

```bash
cd /opt/kepalaair
.venv/bin/python tools/simulate.py --up-pass <upstream password> --down-pass <downstream password>
```

Type `s` + Enter for a surge, `r` for rain, `u` to take the upstream node offline, `m` for the manual alarm and `q` to quit. Watch the dashboard at the same time. **Quit the simulator before connecting the real boards**, because it uses the same names.

To test the public TLS port from a laptop instead, copy `ca.crt` (section 5) and add `--host <STATIC_IP> --port 8883 --ca ca.crt`.

## 5. Connect the boards

Show the public certificate on the VM and copy all of it, including the BEGIN and END lines:

```bash
cat /opt/kepalaair/cloud/mosquitto/certs/ca.crt
```

In each board's `secrets.h`, fill in:

* `WIFI_SSID` and `WIFI_PASS`: a 2.4 GHz network, such as a phone hotspot. Networks with a login page do not work.
* `MQTT_URI`: `"mqtts://<STATIC_IP>:8883"`
* `MQTT_USER` and `MQTT_PASS`: `upstream` or `downstream`, with its own password
* `MQTT_CA_PEM`: the certificate text

`secrets.h` is git-ignored. Never commit it or send it in a chat. Never copy `ca.key` or `server.key` off the VM.

Then upload the full firmware (not the bench build) to each board. Build it with Arduino-ESP32 **3.0.5** or newer: the broker certificate is issued for an IP address, and the older 2.0.17 core cannot check that kind of certificate.

Clear any simulated alarm first (ACKNOWLEDGE, then ALL-CLEAR), or the real siren starts as soon as the board connects.

## 6. Update the VM after a code change

```bash
sudo -u kepalaair git -C /opt/kepalaair pull
sudo systemctl restart kepalaair-ingest kepalaair-api
```

If anything in `cloud/mosquitto/` or `cloud/deploy/` changed, run `setup_vm.sh <STATIC_IP>` again. It keeps the passwords and the CA.

## 7. Optional: HTTPS for the dashboard

Point a free domain (e.g. DuckDNS) at the IP, then `sudo apt install certbot python3-certbot-nginx && sudo certbot --nginx -d <domain>`,
and set `KA_COOKIE_SECURE=1` in `.env`. Not required for the demo. Without it, the ranger password travels unencrypted, so use a password you use nowhere else and say so in the report's security section.

## Costs and shutting down

e2-small in Singapore is roughly US$15/month (check the GCP pricing calculator).
**Stop the VM** when you are not testing. The static IP costs a little while the VM is stopped.
After grading, delete the VM and release the IP.
