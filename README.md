# Uni-API YAML Sync Tool

自动从环境变量读取上游服务商配置，同步模型列表到 uni-api 的 `api.yaml`。

## 核心特性

✅ **环境变量驱动** - 在 `.env` 中配置 provider，自动写入 `api.yaml`  
✅ **自动同步模型** - 从上游获取可用模型列表  
✅ **模型重命名和过滤** - 支持自定义规则  
✅ **备份和回滚** - 自动备份，失败时回滚  
✅ **服务管理** - 重启 Docker 容器并健康检查  
✅ **Telegram 通知** - 同步结果推送

## 快速开始

### 1. 安装

```bash
cd /Users/x/soft/UniApiYamlEdit
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 2. 配置环境变量

复制 `.env.example` 为 `.env`:

```bash
cp .env.example .env
```

编辑 `.env`，配置上游服务商：

```bash
# Provider 配置（自动写入 api.yaml）
PROVIDER_OPENAI_BASE_URL=https://api.openai.com/v1/chat/completions
PROVIDER_OPENAI_API_KEY=sk-your-key

PROVIDER_OPENROUTER_BASE_URL=https://openrouter.ai/api/v1/chat/completions
PROVIDER_OPENROUTER_API_KEY=sk-or-your-key

# Telegram 通知
TELEGRAM_BOT_TOKEN=your-bot-token
TELEGRAM_CHAT_ID=your-chat-id

# uni-api 健康检查
UNI_API_KEY=your-api-key
```

### 3. 配置同步规则

编辑 `sync_config.yaml`，设置 api.yaml 路径和模型规则：

```yaml
sync:
  # 模型重命名规则
  # 支持两种格式：
  # 1. 精确匹配
  # 2. 正则表达式（以 ^ 开头）
  model_renames:
    # 精确匹配
    gpt-4o-2024-11-20: gpt-4o
    
    # 正则表达式（批量重命名）
    ^claude-3-7-sonnet-\d+: claude-3-7-sonnet
    ^claude-sonnet-4-20\d+: claude-sonnet-4
    ^gemini-.*-flash-\d+: gemini-flash
    
  # 模型过滤（正则表达式）
  model_excludes:
    - ".*-vision-preview$"
    - ".*-instruct$"

uni_api:
  config_path: /path/to/api.yaml
  backup_dir: ./backups
```

**重命名规则说明：**

| 类型 | 格式 | 示例 | 说明 |
|------|------|------|------|
| 精确匹配 | `"原始名": "新名"` | `gpt-4o-2024-11-20: gpt-4o` | 只匹配完全相同的模型名 |
| 正则表达式 | `"^正则": "新名"` | `^claude-.*-sonnet-\d+: claude-sonnet` | 以 `^` 开头，匹配多个模型 |

**正则表达式示例：**
- `^claude-3-7-sonnet-\d+` → 匹配 `claude-3-7-sonnet-20250219`、`claude-3-7-sonnet-20250101` 等
- `^gemini-.*-flash` → 匹配所有包含 `flash` 的 Gemini 模型
- `^gpt-4.*-mini` → 匹配所有 GPT-4 mini 系列模型
service:
  restart_command: "docker restart uni-api"
  health_check_url: "http://localhost:8012/v1/models"
  health_check_api_key: "${UNI_API_KEY}"

### 4. 运行同步

```bash
# 检查环境变量中的 provider 配置
python -m uni_api_sync check

# 模拟运行（不修改文件）
python -m uni_api_sync sync --dry-run

# 执行同步
python -m uni_api_sync sync

# 测试 Telegram 通知
python -m uni_api_sync test-notify
```

## 工作原理

1. **读取环境变量** - 扫描 `.env` 中的 `PROVIDER_<NAME>_BASE_URL` 和 `PROVIDER_<NAME>_API_KEY`
2. **创建/更新 providers** - 自动在 `api.yaml` 中创建或更新对应的 provider 配置
3. **获取模型列表** - 调用 `{base_url}/v1/models` 获取可用模型
4. **应用规则** - 过滤和重命名模型
5. **写入 api.yaml** - 更新 provider 的 model 字段
6. **重启服务** - 重启 Docker 容器并健康检查
7. **发送通知** - 推送同步结果到 Telegram

## VPS 定时任务

创建 `run_sync.sh`:

```bash
#!/bin/bash
cd /path/to/UniApiYamlEdit
source venv/bin/activate
python -m uni_api_sync sync
```

添加到 crontab（每天凌晨 3 点）:

```bash
chmod +x run_sync.sh
crontab -e
# 添加: 0 3 * * * /path/to/run_sync.sh >> /var/log/uni-api-sync.log 2>&1
```

## 项目结构

```
UniApiYamlEdit/
├── .env                    # 环境变量（provider 配置）
├── .env.example            # 环境变量示例
├── sync_config.yaml        # 同步配置
├── requirements.txt        # 依赖
├── uni_api_sync/
│   ├── config.py          # 配置管理（读取 .env）
│   ├── sync.py            # 同步核心（自动创建 providers）
│   ├── backup.py          # 备份回滚
│   ├── service.py         # 服务管理
│   ├── notify.py          # Telegram 通知
│   └── cli.py             # CLI
└── README.md
```

## License

MIT
