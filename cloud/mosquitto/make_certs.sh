#!/usr/bin/env bash
# Create a small private CA and a broker certificate for Mosquitto.
#
#   ./make_certs.sh <VM_EXTERNAL_IP> [dns-name]
#
# Output in ./certs/:  ca.crt (public: goes into firmware secrets.h and the simulator)
#                      ca.key, server.key (PRIVATE: never commit, they are git-ignored)
#                      server.crt
# The broker certificate's SubjectAltName contains the IP (and optional DNS name),
# because the ESP32 verifies the name it connects to.
set -euo pipefail
IP="${1:?usage: $0 <VM_EXTERNAL_IP> [dns-name]}"
DNS="${2:-}"
cd "$(dirname "$0")"
mkdir -p certs && cd certs

SAN="IP:${IP}"
[ -n "$DNS" ] && SAN="${SAN},DNS:${DNS}"

if [ ! -f ca.key ]; then
  openssl req -x509 -newkey rsa:2048 -nodes -days 730 -sha256 \
    -keyout ca.key -out ca.crt -subj "/CN=KepalaAir CA"
fi
openssl req -newkey rsa:2048 -nodes -sha256 -keyout server.key -out server.csr -subj "/CN=${DNS:-$IP}"
printf "subjectAltName=%s\nextendedKeyUsage=serverAuth\n" "$SAN" > server.ext
openssl x509 -req -in server.csr -CA ca.crt -CAkey ca.key -CAcreateserial -days 365 -sha256 \
  -extfile server.ext -out server.crt
rm -f server.csr server.ext
chmod 600 ca.key server.key
echo "done: certs/ca.crt (public), certs/server.crt, certs/server.key"
openssl x509 -in server.crt -noout -subject -ext subjectAltName
