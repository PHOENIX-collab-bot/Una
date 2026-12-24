#!/usr/bin/env bash
set -euo pipefail

# Una × Eva — 7x24 Twin-Soul Companion Linux 一键部署/升级脚本（Debian & Ubuntu）
# 用法：sudo bash install.sh [安装目录，默认 /opt/studybot]

INSTALL_DIR="${1:-/opt/studybot}"
SERVICE_NAME="studybot"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "=================================================="
echo "  Una × Eva — 一键部署 / 升级向导"
echo "  目标目录: ${INSTALL_DIR}"
echo "=================================================="

if [ "${EUID}" -ne 0 ]; then
  echo "[ERR] 请使用 root 权限运行（例如：sudo bash install.sh）"
  exit 1
fi

# 1. 小内存环境按需创建 2G Swap（容错容器/Btrfs 不支持 swapon 的情况，不中止安装）
MEM_MB=$(awk '/MemTotal/ {print int($2/1024)}' /proc/meminfo)
SWAP_MB=$(awk '/SwapTotal/ {print int($2/1024)}' /proc/meminfo)
if [ "${MEM_MB}" -lt 1500 ] && [ "${SWAP_MB}" -lt 512 ]; then
  echo "[1/5] 检测到可用内存较少且未配置 Swap，尝试创建 2G Swap..."
  if [ ! -f /swapfile ]; then
    if (fallocate -l 2G /swapfile 2>/dev/null || dd if=/dev/zero of=/swapfile bs=1M count=2048 status=none) \
      && chmod 600 /swapfile \
      && mkswap /swapfile >/dev/null 2>&1 \
      && swapon /swapfile 2>/dev/null; then
      grep -q '/swapfile' /etc/fstab || echo '/swapfile none swap sw 0 0' >> /etc/fstab
      echo "      2G Swap 已启用并加入开机自动挂载。"
    else
      rm -f /swapfile
      echo "      [WARN] 当前虚拟化环境或文件系统不支持 Swapfile，已安全跳过。"
    fi
  fi
else
  echo "[1/5] 内存与 Swap 状态正常，跳过创建。"
fi

# 2. 精确检查 ensurepip / python3-venv 与编译工具链（避免 venv --help 在 Debian/Ubuntu 误判）
echo "[2/5] 检查并安装 python3-venv、python3-pip 与基础编译工具..."
NEED_PKGS=()
if ! python3 -c "import ensurepip" >/dev/null 2>&1; then
  NEED_PKGS+=(python3-venv python3-pip)
fi
if ! command -v gcc >/dev/null 2>&1; then
  NEED_PKGS+=(gcc libc6-dev python3-dev)
fi
if [ "${#NEED_PKGS[@]}" -gt 0 ]; then
  if command -v apt-get >/dev/null 2>&1; then
    apt-get update -qq
    apt-get install -y -qq "${NEED_PKGS[@]}"
  else
    echo "      [WARN] 未检测到 apt-get，请确认已安装：${NEED_PKGS[*]}"
  fi
fi

# 3. 同步核心代码到安装目录（自动识别源码与安装目录同路径，避免 cp 同文件报错）
echo "[3/5] 同步 Una × Eva 程序文件到 ${INSTALL_DIR}..."
mkdir -p "${INSTALL_DIR}/data"
SCRIPT_REAL="$(readlink -f "${SCRIPT_DIR}")"
INSTALL_REAL="$(readlink -f "${INSTALL_DIR}")"
if [ "${SCRIPT_REAL}" != "${INSTALL_REAL}" ]; then
  for f in bot.py core.py interview_mode.py memory_rag.py news_digest.py telegram_adapter.py wild_modes.py requirements.txt .env.example; do
    if [ -f "${SCRIPT_DIR}/${f}" ]; then
      cp "${SCRIPT_DIR}/${f}" "${INSTALL_DIR}/${f}"
    fi
  done
else
  echo "      当前已在目标目录内运行，跳过重复文件复制。"
fi

if [ ! -f "${INSTALL_DIR}/.env" ] && [ -f "${INSTALL_DIR}/.env.example" ]; then
  cp "${INSTALL_DIR}/.env.example" "${INSTALL_DIR}/.env"
  chmod 600 "${INSTALL_DIR}/.env"
  NEED_ENV_EDIT=1
else
  NEED_ENV_EDIT=0
fi

# 4. 创建/修复虚拟环境并安装依赖（检测 venv/bin/pip 可执行，自动修复上次中断留下的残缺目录）
echo "[4/5] 配置独立 Python 虚拟环境并安装依赖..."
if [ ! -x "${INSTALL_DIR}/venv/bin/pip" ]; then
  rm -rf "${INSTALL_DIR}/venv"
  python3 -m venv "${INSTALL_DIR}/venv"
fi
"${INSTALL_DIR}/venv/bin/pip" install -q --upgrade pip
"${INSTALL_DIR}/venv/bin/pip" install -q -r "${INSTALL_DIR}/requirements.txt"

# 5. 注册 systemd 7x24 后台服务（显式注入 DATA_DIR 并给路径加引号）
echo "[5/5] 写入 systemd 服务 /etc/systemd/system/${SERVICE_NAME}.service..."
cat > "/etc/systemd/system/${SERVICE_NAME}.service" <<EOF
[Unit]
Description=Una x Eva 24/7 Twin-Soul AI Companion & Interviewer
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
WorkingDirectory="${INSTALL_DIR}"
Environment="DATA_DIR=${INSTALL_DIR}/data"
ExecStart="${INSTALL_DIR}/venv/bin/python" "${INSTALL_DIR}/bot.py"
Restart=always
RestartSec=10
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload
systemctl enable "${SERVICE_NAME}" >/dev/null

echo ""
echo "=================================================="
if [ "${NEED_ENV_EDIT}" -eq 1 ]; then
  echo "  安装完成！下一步仅需填写配置即可上线："
  echo "  1. 编辑配置：nano \"${INSTALL_DIR}/.env\""
  echo "     （必填：LLM_API_KEY，以及 TELEGRAM_BOT_TOKEN/TELEGRAM_ALLOWED_USER_IDS 或 QQ_APPID/QQ_SECRET）"
  echo "  2. 启动服务：systemctl restart ${SERVICE_NAME}"
  echo "  3. 查看日志：journalctl -u ${SERVICE_NAME} -n 30 -f"
else
  echo "  检测到已有 .env，正在平滑重启服务..."
  systemctl restart "${SERVICE_NAME}"
  echo "  升级完成！运行以下命令查看实时日志："
  echo "  journalctl -u ${SERVICE_NAME} -n 30 -f"
fi
echo "=================================================="
