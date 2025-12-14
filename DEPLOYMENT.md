# VPS 部署指南

## 📦 部署步骤

### 1. 上传项目到 VPS

```bash
# 在本地打包项目（排除虚拟环境和备份）
cd /Users/x/soft
tar -czf UniApiYamlEdit.tar.gz \
  --exclude='UniApiYamlEdit/venv' \
  --exclude='UniApiYamlEdit/backups' \
  --exclude='UniApiYamlEdit/__pycache__' \
  --exclude='UniApiYamlEdit/.env' \
  UniApiYamlEdit/

# 上传到 VPS
scp UniApiYamlEdit.tar.gz user@your-vps-ip:/path/to/
```

### 2. 在 VPS 上解压和安装

```bash
# SSH 登录 VPS
ssh user@your-vps-ip

# 解压项目
cd /path/to/
tar -xzf UniApiYamlEdit.tar.gz
cd UniApiYamlEdit

# 创建虚拟环境
python3 -m venv venv
source venv/bin/activate

# 安装依赖
pip install -r requirements.txt
```

### 3. 配置环境变量

```bash
# 复制环境变量模板
cp .env.example .env

# 编辑 .env 文件
nano .env
```

配置内容：
```bash
# Telegram 通知
TELEGRAM_BOT_TOKEN=your-actual-bot-token
TELEGRAM_CHAT_ID=your-actual-chat-id

# uni-api 健康检查
UNI_API_KEY=your-uni-api-key

# 上游服务商配置
PROVIDER_HLWY2025_BASE_URL=https://aiapi.hlwy2025.me/v1/models
PROVIDER_HLWY2025_API_KEY=sk-your-actual-key
```

### 4. 配置同步规则

编辑 `sync_config.yaml`：

```bash
nano sync_config.yaml
```

**重要：必须使用绝对路径！**

```yaml
uni_api:
  # ⚠️ 必须使用绝对路径，不能使用相对路径
  config_path: /root/uni-api/api.yaml      # 修改为实际的绝对路径
  backup_dir: /root/uni-api/backups        # 修改为实际的绝对路径
  backup_keep_count: 10

service:
  container_name: uni-api                     # Docker 容器名
  restart_command: "docker restart uni-api"  # 重启命令
  health_check_url: "http://localhost:8012/v1/models"
  health_check_api_key: "${UNI_API_KEY}"
```

**路径示例：**
- ✅ 正确：`/root/uni-api/api.yaml`
- ✅ 正确：`/home/user/uni-api/api.yaml`
- ❌ 错误：`./api.yaml`（相对路径在 cron 中会出错）
- ❌ 错误：`~/uni-api/api.yaml`（波浪号在某些情况下不展开）

### 5. 测试运行

```bash
# 激活虚拟环境
source venv/bin/activate

# 检查配置
python -m uni_api_sync check

# 模拟运行
python -m uni_api_sync sync --dry-run

# 测试 Telegram 通知
python -m uni_api_sync test-notify

# 实际运行（不重启服务）
python -m uni_api_sync sync --no-restart
```

### 6. 设置定时任务

```bash
# 编辑 run_sync.sh，修改路径
nano run_sync.sh
```

`run_sync.sh` 内容：
```bash
#!/bin/bash
set -e

# 项目目录（修改为实际路径）
PROJECT_DIR="/path/to/UniApiYamlEdit"
CONFIG_FILE="${PROJECT_DIR}/sync_config.yaml"

cd "${PROJECT_DIR}"
source venv/bin/activate

echo "========================================"
echo "开始同步: $(date '+%Y-%m-%d %H:%M:%S')"
echo "========================================"

python -m uni_api_sync sync --config "${CONFIG_FILE}"

echo "========================================"
echo "同步完成: $(date '+%Y-%m-%d %H:%M:%S')"
echo "========================================"
```

```bash
# 添加执行权限
chmod +x run_sync.sh

# 测试脚本
./run_sync.sh
```

### 7. 配置 Crontab

```bash
# 编辑 crontab
crontab -e
```

添加定时任务：
```bash
# 每天凌晨 3 点执行同步
0 3 * * * /path/to/UniApiYamlEdit/run_sync.sh >> /var/log/uni-api-sync.log 2>&1

# 或者每 6 小时执行一次
0 */6 * * * /path/to/UniApiYamlEdit/run_sync.sh >> /var/log/uni-api-sync.log 2>&1

# 或者每小时执行一次
0 * * * * /path/to/UniApiYamlEdit/run_sync.sh >> /var/log/uni-api-sync.log 2>&1
```

### 8. 查看日志

```bash
# 查看同步日志
tail -f /var/log/uni-api-sync.log

# 查看最近的同步记录
tail -100 /var/log/uni-api-sync.log

# 查看备份文件
ls -lh /path/to/backups/
```

## 🔧 常见问题

### 1. 权限问题

```bash
# 确保脚本有执行权限
chmod +x run_sync.sh

# 确保日志文件可写
sudo touch /var/log/uni-api-sync.log
sudo chown $USER:$USER /var/log/uni-api-sync.log
```

### 2. Python 版本

```bash
# 检查 Python 版本（需要 3.9+）
python3 --version

# 如果版本太低，安装新版本
# Ubuntu/Debian:
sudo apt update
sudo apt install python3.11 python3.11-venv

# CentOS/RHEL:
sudo yum install python311
```

### 3. Docker 权限

```bash
# 如果 docker restart 需要 sudo
# 方法1: 将用户添加到 docker 组
sudo usermod -aG docker $USER
# 重新登录生效

# 方法2: 修改 restart_command
# sync_config.yaml:
restart_command: "sudo docker restart uni-api"
```

### 4. 手动回滚

```bash
# 如果同步出错，手动回滚
cd /path/to/UniApiYamlEdit
source venv/bin/activate
python -m uni_api_sync rollback
```

## 📊 监控建议

### 1. 设置告警

Telegram 通知已经包含了成功/失败消息，建议：
- 关注失败通知
- 定期检查日志文件

### 2. 日志轮转

```bash
# 创建 logrotate 配置
sudo nano /etc/logrotate.d/uni-api-sync
```

内容：
```
/var/log/uni-api-sync.log {
    daily
    rotate 30
    compress
    delaycompress
    missingok
    notifempty
}
```

## 🎯 快速命令参考

```bash
# 进入项目目录
cd /path/to/UniApiYamlEdit && source venv/bin/activate

# 检查配置
python -m uni_api_sync check

# 查看当前模型
python -m uni_api_sync list

# 模拟同步
python -m uni_api_sync sync --dry-run

# 执行同步（完整流程）
python -m uni_api_sync sync

# 仅同步不重启
python -m uni_api_sync sync --no-restart

# 测试通知
python -m uni_api_sync test-notify

# 查看备份
ls -lh backups/

# 手动回滚
python -m uni_api_sync rollback
```

## ✅ 部署检查清单

- [ ] 项目已上传到 VPS
- [ ] 虚拟环境已创建
- [ ] 依赖已安装
- [ ] `.env` 已配置（敏感信息）
- [ ] `sync_config.yaml` 路径已修改
- [ ] `run_sync.sh` 路径已修改
- [ ] 脚本有执行权限
- [ ] 测试运行成功
- [ ] Telegram 通知正常
- [ ] Crontab 已配置
- [ ] 日志文件可写
- [ ] Docker 权限正常（如需重启）

完成以上步骤后，工具将自动定时同步模型列表！🎉
