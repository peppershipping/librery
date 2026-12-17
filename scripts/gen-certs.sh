#!/usr/bin/env bash
# Выпуск сертификата для локального HTTPS (ТЗ №22). Создаёт в certs/:
#   ca.crt     — корневой сертификат (установите его в браузер/ОС, чтобы не было предупреждений)
#   server.crt, server.key — сертификат сайта для nginx (подписан корневым)
# Запуск:  bash scripts/gen-certs.sh [дополнительное_имя_или_IP ...]
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
mkdir -p certs && cd certs

SAN="DNS:localhost,IP:127.0.0.1"
for extra in "$@"; do
  if [[ "$extra" =~ ^[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+$ ]]; then SAN="$SAN,IP:$extra"; else SAN="$SAN,DNS:$extra"; fi
done

if [[ ! -f ca.key || ! -f ca.crt ]]; then
  cat > ca.cnf <<'CNF'
[req]
distinguished_name = dn
x509_extensions = v3_ca
prompt = no
[dn]
O = Biblioteka
CN = Biblioteka Local CA
[v3_ca]
basicConstraints = critical, CA:TRUE
keyUsage = critical, keyCertSign, cRLSign
subjectKeyIdentifier = hash
CNF
  openssl genrsa -out ca.key 4096 2>/dev/null
  openssl req -x509 -new -nodes -key ca.key -sha256 -days 3650 -config ca.cnf -out ca.crt
  rm -f ca.cnf
fi

openssl genrsa -out server.key 2048 2>/dev/null
openssl req -new -key server.key -subj "/O=Biblioteka/CN=localhost" -out server.csr
cat > server.ext <<EXT
authorityKeyIdentifier = keyid,issuer
basicConstraints = CA:FALSE
keyUsage = digitalSignature, keyEncipherment
extendedKeyUsage = serverAuth
subjectAltName = ${SAN}
EXT
openssl x509 -req -in server.csr -CA ca.crt -CAkey ca.key -CAcreateserial -out server.crt \
  -days 397 -sha256 -extfile server.ext 2>/dev/null
rm -f server.csr server.ext
chmod 600 ca.key server.key
echo "Готово: certs/server.crt (SAN: ${SAN}). Корневой сертификат для браузера: certs/ca.crt"
