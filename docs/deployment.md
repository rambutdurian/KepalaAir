# Deploying the cloud side on GCP

About 45 minutes the first time.

## 1. Create the VM
1. GCP Console → Compute Engine → **Create instance**
   * Name `kepalaair`, region **asia-southeast1 (Singapore)**, machine **e2-small**
   * Boot disk: **Ubuntu 24.04 LTS**, 20 GB
2. VPC network → IP addresses → **Reserve a static external IP** and attach it to the VM.
3. VPC network → Firewall → **Create rule** `kepalaair-in`: targets = the VM, source `0.0.0.0/0`, TCP **8883, 80, 443**.
   (Port 22 is already open by default; restrict it to your own IP if you can.)

## 2. Install everything
```bash
# on the VM (SSH button in the console)
sudo git clone https://github.com/<you>/kepalaair.git /opt/kepalaair
cd /opt/kepalaair
sudo cp .env.example .env && sudo nano .env      # set KA_SECRET_KEY now; MQTT passwords come in the next step
sudo bash cloud/deploy/setup_vm.sh <STATIC_IP>
```
The script prints four MQTT passwords **once**. Put `ingest` and `api` into `/opt/kepalaair/.env`, then
`sudo systemctl restart kepalaair-ingest kepalaair-api`. Put `upstream`/`downstream` into each node's `secrets.h`.

Create a ranger login:
```bash
cd /opt/kepalaair/cloud
sudo -u kepalaair KEPALAAIR_ENV_FILE=/opt/kepalaair/.env ../.venv/bin/python -m kepalaair.api create-ranger ranger1 "Ranger Aina"
```

## 3. Check it
```bash
systemctl status mosquitto mongod kepalaair-ingest kepalaair-api nginx
journalctl -u kepalaair-ingest -f                  # live alert log
curl http://localhost/api/health                    # {"api":true,"db":true,"ingest":true}
```
Open `http://<STATIC_IP>/` in a browser.

## 4. Test without hardware (from a laptop)
```bash
scp <vm>:/opt/kepalaair/cloud/mosquitto/certs/ca.crt .
pip install -r requirements.txt
python tools/simulate.py --host <STATIC_IP> --port 8883 --ca ca.crt \
    --up-pass <upstream pw> --down-pass <downstream pw>
# type s + Enter for a surge, r for rain, u to kill the upstream node, m for the manual alarm
```

## 5. Firmware
Copy `ca.crt` into `MQTT_CA_PEM` in both `firmware/*/include/secrets.h`, set `MQTT_URI "mqtts://<STATIC_IP>:8883"`.

## 6. Optional: HTTPS for the dashboard
Point a free domain (e.g. DuckDNS) at the IP, then `sudo apt install certbot python3-certbot-nginx && sudo certbot --nginx -d <domain>`,
and set `KA_COOKIE_SECURE=1` in `.env`. Not required for the demo, but say so in the report's security section.

## Costs and shutting down
e2-small in Singapore is roughly US$15/month (check the GCP pricing calculator), which the free-trial credit covers.
**Stop the VM** when you are not testing (the static IP costs a little while the VM is stopped).
After grading, delete the VM and release the IP.
