#!/bin/bash
# Uni-API 模型同步定时任务脚本
# 
# 使用方法:
#   1. 修改下面的路径配置
#   2. chmod +x run_sync.sh
#   3. 添加到 crontab: crontab -e
#      例如每天凌晨 3 点执行: 0 3 * * * /path/to/run_sync.sh >> /var/log/uni-api-sync.log 2>&1

set -e

# ========== 配置 ==========
# 项目目录（请修改为实际路径）
PROJECT_DIR="/path/to/UniApiYamlEdit"

# 配置文件路径
CONFIG_FILE="${PROJECT_DIR}/sync_config.yaml"
# ==========================

cd "${PROJECT_DIR}"

# 激活虚拟环境
if [ -d "venv" ]; then
    source venv/bin/activate
else
    echo "错误: 虚拟环境不存在，请先运行: python3 -m venv venv && source venv/bin/activate && pip install -r requirements.txt"
    exit 1
fi

# 执行同步
echo "========================================"
echo "开始同步: $(date '+%Y-%m-%d %H:%M:%S')"
echo "========================================"

python -m uni_api_sync sync --config "${CONFIG_FILE}"

EXIT_CODE=$?

echo "========================================"
echo "同步完成: $(date '+%Y-%m-%d %H:%M:%S')"
echo "退出码: ${EXIT_CODE}"
echo "========================================"

exit ${EXIT_CODE}
