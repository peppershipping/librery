#!/usr/bin/env bash
# Первичная настройка VPS Ubuntu LTS (ТЗ 16.2, 25.2). Запускать от root ОДИН раз на чистом сервере:
#   sudo DEPLOY_PUBKEY="ssh-ed25519 AAAA... user@host" bash server-setup.sh
# ВАЖНО: перед отключением парольного входа и root-login скрипт требует публичный ключ
# (DEPLOY_PUBKEY). После выполнения проверьте вход deploy@сервер ПО КЛЮЧУ в ОТДЕЛЬНОЙ сессии,
# не закрывая текущую.
set -euo pipefail

[ "$(id -u)" -eq 0 ] || { echo "Запустите от root (sudo)"; exit 1; }
: "${DEPLOY_PUBKEY:?Укажите публичный SSH-ключ: DEPLOY_PUBKEY='ssh-ed25519 ...'}"
DEPLOY_USER="${DEPLOY_USER:-deploy}"
SSH_PORT="${SSH_PORT:-22}"
export DEBIAN_FRONTEND=noninteractive

echo "== 1. Обновление ОС и автоматические обновления безопасности =="
apt-get update
apt-get -y upgrade
apt-get -y install unattended-upgrades ca-certificates curl gnupg ufw fail2ban
dpkg-reconfigure -f noninteractive unattended-upgrades

echo "== 2. Пользователь ${DEPLOY_USER} (без повседневной работы от root) =="
if ! id "$DEPLOY_USER" >/dev/null 2>&1; then
  adduser --disabled-password --gecos "" "$DEPLOY_USER"
fi
install -d -m 700 -o "$DEPLOY_USER" -g "$DEPLOY_USER" "/home/${DEPLOY_USER}/.ssh"
AUTH="/home/${DEPLOY_USER}/.ssh/authorized_keys"
grep -qxF "$DEPLOY_PUBKEY" "$AUTH" 2>/dev/null || echo "$DEPLOY_PUBKEY" >>"$AUTH"
chown "$DEPLOY_USER:$DEPLOY_USER" "$AUTH" && chmod 600 "$AUTH"

echo "== 3. Docker Engine и Docker Compose plugin (официальный репозиторий) =="
if ! command -v docker >/dev/null 2>&1; then
  install -m 0755 -d /etc/apt/keyrings
  curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
  chmod a+r /etc/apt/keyrings/docker.asc
  echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu $(. /etc/os-release && echo "$VERSION_CODENAME") stable" \
    >/etc/apt/sources.list.d/docker.list
  apt-get update
  apt-get -y install docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
fi
usermod -aG docker "$DEPLOY_USER"   # доступ к docker без sudo (эквивалентно root-правам: ограничьте круг лиц)

echo "== 4. SSH: только ключи, без root-login =="
cat >/etc/ssh/sshd_config.d/99-hardening.conf <<SSHD
PasswordAuthentication no
KbdInteractiveAuthentication no
PermitRootLogin no
PubkeyAuthentication yes
SSHD
sshd -t                      # проверка конфигурации до перезапуска
systemctl reload ssh || systemctl reload sshd

echo "== 5. Межсетевой экран UFW: deny incoming, открыты 22/80/443 =="
ufw default deny incoming
ufw default allow outgoing
ufw allow "${SSH_PORT}/tcp"
ufw allow 80/tcp
ufw allow 443/tcp
# По возможности ограничьте SSH доверенным IP:  ufw delete allow 22/tcp && ufw allow from <ВАШ_IP> to any port 22 proto tcp
ufw --force enable

echo "== 6. fail2ban для SSH =="
cat >/etc/fail2ban/jail.d/sshd.local <<JAIL
[sshd]
enabled = true
port = ${SSH_PORT}
maxretry = 5
findtime = 10m
bantime = 1h
JAIL
systemctl enable --now fail2ban
systemctl restart fail2ban

echo
echo "Готово. Проверьте в ОТДЕЛЬНОЙ сессии:  ssh ${DEPLOY_USER}@<IP>"
echo "Статус:  ufw status verbose;  fail2ban-client status sshd"
