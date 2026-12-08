#!/usr/bin/env bash
# Create /etc/mosquitto/passwd with one random password per identity and print them ONCE.
# Copy the printed values into: .env (ingest, api) and each node's secrets.h (upstream, downstream).
#
#   sudo ./make_passwords.sh
set -euo pipefail
FILE=/etc/mosquitto/passwd
: > "$FILE"
for user in upstream downstream ingest api; do
  pw="$(openssl rand -base64 18 | tr -d '/+=' | cut -c1-20)"
  mosquitto_passwd -b "$FILE" "$user" "$pw"
  printf "%-11s %s\n" "$user" "$pw"
done
chown mosquitto:mosquitto "$FILE"
chmod 640 "$FILE"
echo "written $FILE  (passwords above are not stored anywhere else: save them now)"
