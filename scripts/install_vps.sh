#!/usr/bin/env bash
set -euo pipefail

REPO_URL="${REPO_URL:-https://github.com/phuongau07-vni/TOCVoice.git}"
INSTALL_DIR="${INSTALL_DIR:-/opt/tocvoice}"
SERVICE_NAME="tocvoice"
RUN_USER="${SUDO_USER:-$(whoami)}"

if [[ "${EUID}" -ne 0 ]]; then
  echo "Vui lòng chạy script bằng sudo: sudo bash install_vps.sh"
  exit 1
fi

echo "=== [1/5] Cài đặt gói hệ thống (Python, FFmpeg, Opus, Git) ==="
export DEBIAN_FRONTEND=noninteractive
apt-get -o DPkg::Lock::Timeout=120 update -y
apt-get -o DPkg::Lock::Timeout=120 install -y --no-install-recommends \
  git \
  python3 \
  python3-venv \
  python3-pip \
  ffmpeg \
  libopus0 \
  libsodium23 \
  ca-certificates

echo "=== [2/5] Tải mã nguồn TOCVoice về ${INSTALL_DIR} ==="
if [[ -d "${INSTALL_DIR}/.git" ]]; then
  git -C "${INSTALL_DIR}" fetch --all
  git -C "${INSTALL_DIR}" reset --hard origin/main
else
  rm -rf "${INSTALL_DIR}"
  git clone "${REPO_URL}" "${INSTALL_DIR}"
fi

echo "=== [3/5] Tạo môi trường ảo Python và cài thư viện ==="
python3 -m venv "${INSTALL_DIR}/.venv"
"${INSTALL_DIR}/.venv/bin/pip" install --upgrade pip
"${INSTALL_DIR}/.venv/bin/pip" install -r "${INSTALL_DIR}/requirements.txt"

echo "=== [4/5] Cấu hình DISCORD_TOKEN ==="
ENV_FILE="${INSTALL_DIR}/.env"
TOKEN_VALUE="${DISCORD_TOKEN:-}"
GUILD_VALUE="${DISCORD_GUILD_ID:-}"

if [[ -z "${TOKEN_VALUE}" && -f "${ENV_FILE}" ]]; then
  echo "Đã phát hiện file ${ENV_FILE} có sẵn, giữ nguyên cấu hình hiện tại."
else
  if [[ -z "${TOKEN_VALUE}" ]]; then
    if [[ -r /dev/tty ]]; then
      read -rsp "Nhập DISCORD_TOKEN của TOCVoice (ẩn khi gõ): " TOKEN_VALUE < /dev/tty
      echo ""
      read -rp "Nhập DISCORD_GUILD_ID (Enter để bỏ qua - sync toàn cầu): " GUILD_VALUE < /dev/tty
    else
      echo "Thiếu biến môi trường DISCORD_TOKEN. Hãy chạy lại với: sudo DISCORD_TOKEN=... bash install_vps.sh"
      exit 1
    fi
  fi

  if [[ -z "${TOKEN_VALUE}" ]]; then
    echo "DISCORD_TOKEN không được để trống."
    exit 1
  fi

  cat > "${ENV_FILE}" <<EOF
DISCORD_TOKEN=${TOKEN_VALUE}
DISCORD_GUILD_ID=${GUILD_VALUE}
DEFAULT_VOICE=vi_female
DEFAULT_RATE=+0%
MAX_TEXT_LENGTH=300
IDLE_TIMEOUT_SECONDS=300
EOF
  chmod 600 "${ENV_FILE}"
fi

chown -R "${RUN_USER}:${RUN_USER}" "${INSTALL_DIR}"

echo "=== [5/5] Tạo dịch vụ systemd để TOCVoice chạy 24/7 ==="
cat > "/etc/systemd/system/${SERVICE_NAME}.service" <<EOF
[Unit]
Description=TOCVoice Discord Text-to-Speech Bot
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=${RUN_USER}
WorkingDirectory=${INSTALL_DIR}
EnvironmentFile=${ENV_FILE}
ExecStart=${INSTALL_DIR}/.venv/bin/python ${INSTALL_DIR}/bot.py
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload
systemctl enable "${SERVICE_NAME}"
systemctl restart "${SERVICE_NAME}"

sleep 2
echo ""
echo "=== HOÀN TẤT! TRẠNG THÁI DỊCH VỤ TOCVoice ==="
systemctl --no-pager -l status "${SERVICE_NAME}" | head -n 20 || true
echo ""
echo "Các lệnh quản lý nhanh:"
echo "  Xem log realtime : sudo journalctl -u ${SERVICE_NAME} -f"
echo "  Khởi động lại    : sudo systemctl restart ${SERVICE_NAME}"
echo "  Dừng bot         : sudo systemctl stop ${SERVICE_NAME}"
echo "  Cập nhật code    : sudo bash ${INSTALL_DIR}/scripts/install_vps.sh"
