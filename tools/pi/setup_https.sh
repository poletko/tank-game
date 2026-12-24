#!/bin/bash
# Adds https://ADDRESS:8443 beside the existing http server. Run on the Pi:  sudo bash setup_https.sh [ADDRESS]
# Makes a certificate for this one address. The key that signed it is destroyed, so trusting it can't be used for anything else.
# Running it again changes nothing, except with RENEW=1, which makes a new certificate (to be trusted again on each device).
set -euo pipefail
IP=${1:-192.168.1.50}; PORT=8443
WEB=/srv/games
HERE=$(cd "$(dirname "$0")" && pwd)
ETC=${ETC:-/etc/tank-arena}; LIB=${LIB:-/usr/local/lib/tank-arena}; UNIT=${UNIT:-/etc/systemd/system/tank-arena-https.service}
[ "$(id -u)" = 0 ] || { echo "Please run it with sudo."; exit 1; }
[ -d "$WEB/tank-arena/v3" ] || { echo "$WEB/tank-arena/v3 not found, nothing changed."; exit 1; }
OWNER=$(stat -c %U "$WEB/tank-arena/v3"); GROUP=$(id -gn "$OWNER")
[ "$OWNER" != root ] || { OWNER=${SUDO_USER:-root}; GROUP=$(id -gn "$OWNER"); }

if [ ! -s "$ETC/server.key" ] || [ "${RENEW:-}" = 1 ]; then
    T=$(mktemp -d); trap 'rm -rf "$T"' EXIT; chmod 700 "$T"
    cat > "$T/ca.cnf" <<C
[req]
distinguished_name = dn
prompt = no
x509_extensions = ca
[dn]
CN = Tank Arena home server
[ca]
basicConstraints = critical, CA:TRUE, pathlen:0
keyUsage = critical, keyCertSign
subjectKeyIdentifier = hash
nameConstraints = permitted;IP:$IP/255.255.255.255
[server]
basicConstraints = critical, CA:FALSE
keyUsage = critical, digitalSignature
extendedKeyUsage = serverAuth
subjectAltName = IP:$IP
subjectKeyIdentifier = hash
authorityKeyIdentifier = keyid
C
    for k in ca server; do openssl ecparam -name prime256v1 -genkey -noout -out "$T/$k.key"; done
    openssl req -x509 -new -sha256 -days 820 -config "$T/ca.cnf" -key "$T/ca.key" -out "$T/ca.crt"
    openssl req -new -sha256 -config "$T/ca.cnf" -key "$T/server.key" -subj "/CN=$IP" -out "$T/server.csr"
    openssl x509 -req -sha256 -days 820 -in "$T/server.csr" -CA "$T/ca.crt" -CAkey "$T/ca.key" -set_serial "0x$(openssl rand -hex 15)" \
        -extfile "$T/ca.cnf" -extensions server -out "$T/server.crt" 2>/dev/null
    openssl verify -CAfile "$T/ca.crt" "$T/server.crt" >/dev/null
    install -d -m 755 "$ETC"
    install -m 644 "$T/server.crt" "$ETC/server.crt"
    install -m 644 "$T/ca.crt" "$ETC/tank-arena.crt"
    install -m 600 -o "$OWNER" -g "$GROUP" "$T/server.key" "$ETC/server.key"
    shred -u "$T/ca.key"
fi
install -m 644 "$ETC/tank-arena.crt" "$WEB/tank-arena.crt"      # the public part, for the iPad to fetch
install -d -m 755 "$LIB"; install -m 644 "$HERE/https_server.py" "$LIB/https_server.py"
cat > "$UNIT" <<U
[Unit]
Description=Tank Arena over https
After=network.target
RequiresMountsFor=$WEB

[Service]
User=$OWNER
ExecStart=/usr/bin/python3 $LIB/https_server.py $WEB $PORT $ETC/server.crt $ETC/server.key
Restart=on-failure
RestartSec=5
NoNewPrivileges=yes
ProtectSystem=strict
PrivateTmp=yes

[Install]
WantedBy=multi-user.target
U
systemctl daemon-reload
systemctl enable -q tank-arena-https
systemctl restart tank-arena-https
sleep 2
if curl -sf --cacert "$ETC/tank-arena.crt" -o /dev/null "https://$IP:$PORT/tank-arena/v3/"; then
    echo "OK: https://$IP:$PORT/ works"
else
    echo "NOT WORKING, please send this:"; systemctl --no-pager -n 15 status tank-arena-https || true; exit 1
fi
