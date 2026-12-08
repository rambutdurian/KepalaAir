#!/usr/bin/env bash
# One-time setup of the KepalaAir GCP VM (Ubuntu 24.04 LTS). Run from the cloned repo:
#
#   git clone https://github.com/<you>/kepalaair.git /opt/kepalaair
#   cd /opt/kepalaair && sudo bash cloud/deploy/setup_vm.sh <VM_EXTERNAL_IP>
#
# Each step is safe to re-run. Read docs/deployment.md first.
set -euo pipefail
IP="${1:?usage: sudo bash cloud/deploy/setup_vm.sh <VM_EXTERNAL_IP>}"
REPO="$(cd "$(dirname "$0")/../.." && pwd)"
echo "== repo: $REPO, external IP: $IP"

echo "== packages"
apt-get update -q
apt-get install -y -q mosquitto mosquitto-clients nginx python3-venv python3-pip openssl curl gnupg

echo "== MongoDB 8.0 Community (official repo)"
if ! command -v mongod >/dev/null; then
  curl -fsSL https://www.mongodb.org/static/pgp/server-8.0.asc | gpg --dearmor -o /usr/share/keyrings/mongodb-server-8.0.gpg
  echo "deb [ arch=amd64,arm64 signed-by=/usr/share/keyrings/mongodb-server-8.0.gpg ] https://repo.mongodb.org/apt/ubuntu noble/mongodb-org/8.0 multiverse" \
    > /etc/apt/sources.list.d/mongodb-org-8.0.list
  apt-get update -q && apt-get install -y -q mongodb-org
fi
# default mongod.conf already binds to 127.0.0.1 only: keep it that way
systemctl enable --now mongod

echo "== service user + Python venv"
id kepalaair >/dev/null 2>&1 || useradd --system --home "$REPO" --shell /usr/sbin/nologin kepalaair
python3 -m venv "$REPO/.venv"
"$REPO/.venv/bin/pip" install -q -r "$REPO/requirements.txt"
[ -f "$REPO/.env" ] || { cp "$REPO/.env.example" "$REPO/.env"; echo "!! edit $REPO/.env (passwords, secret key) then re-run"; }
chown -R kepalaair:kepalaair "$REPO"
chmod 600 "$REPO/.env"

echo "== Mosquitto (TLS + passwords + ACL)"
bash "$REPO/cloud/mosquitto/make_certs.sh" "$IP"
install -d -o mosquitto -g mosquitto /etc/mosquitto/certs
install -o mosquitto -g mosquitto -m 644 "$REPO/cloud/mosquitto/certs/ca.crt" "$REPO/cloud/mosquitto/certs/server.crt" /etc/mosquitto/certs/
install -o mosquitto -g mosquitto -m 600 "$REPO/cloud/mosquitto/certs/server.key" /etc/mosquitto/certs/
install -m 644 "$REPO/cloud/mosquitto/kepalaair.conf" /etc/mosquitto/conf.d/kepalaair.conf
install -m 644 "$REPO/cloud/mosquitto/kepalaair.acl" /etc/mosquitto/kepalaair.acl
if [ ! -s /etc/mosquitto/passwd ]; then
  echo "== generating MQTT passwords (SAVE THESE):"
  bash "$REPO/cloud/mosquitto/make_passwords.sh"
fi
systemctl restart mosquitto
systemctl enable mosquitto

echo "== systemd services"
sed "s#/opt/kepalaair#$REPO#g" "$REPO/cloud/deploy/kepalaair-ingest.service" > /etc/systemd/system/kepalaair-ingest.service
sed "s#/opt/kepalaair#$REPO#g" "$REPO/cloud/deploy/kepalaair-api.service" > /etc/systemd/system/kepalaair-api.service
systemctl daemon-reload
systemctl enable --now kepalaair-ingest kepalaair-api

echo "== nginx"
sed "s#/opt/kepalaair#$REPO#g" "$REPO/cloud/deploy/nginx-kepalaair.conf" > /etc/nginx/sites-available/kepalaair
ln -sf /etc/nginx/sites-available/kepalaair /etc/nginx/sites-enabled/kepalaair
rm -f /etc/nginx/sites-enabled/default
nginx -t && systemctl reload nginx

echo
echo "== done. Next:"
echo "   1. create a ranger login:  cd $REPO/cloud && sudo -u kepalaair KEPALAAIR_ENV_FILE=$REPO/.env $REPO/.venv/bin/python -m kepalaair.api create-ranger ranger1"
echo "   2. open http://$IP/  (add HTTPS later, see docs/deployment.md)"
echo "   3. copy $REPO/cloud/mosquitto/certs/ca.crt into both firmware secrets.h files"
systemctl --no-pager --lines=0 status mosquitto mongod kepalaair-ingest kepalaair-api nginx | grep -E "●|Active"
