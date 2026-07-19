# UniApiYamlEdit

`UniApiYamlEdit` 是一个用来维护 `uni-api` 配置的小工具。它从环境变量读取上游模型服务商，自动拉取模型列表，按规则过滤和重命名，然后写回 `api.yaml`。

我做它的原因很简单：现在模型和中转服务太多，供应商经常新增、下线、改名。手动维护 `api.yaml` 很容易漏，也很难保持命名一致。这个工具把这部分重复活收起来，让配置更稳定，也方便回滚。

## 它解决什么问题

- 多个模型服务商的配置散在不同地方，维护成本高。
- 模型名称经常带日期、版本、供应商前缀，不适合直接暴露给日常使用。
- 手动改 `api.yaml` 容易写错，服务重启后才发现问题。
- 更新模型列表后需要备份、重启、健康检查和通知，不应该每次都手工做。

## 主要功能

- 从 `.env` 自动读取 provider 配置。
- 调用上游 `/v1/models` 获取可用模型。
- 支持模型过滤和重命名，包括精确匹配和正则规则。
- 自动创建或更新 `api.yaml` 中的 providers。
- 写入前备份配置，失败后可以回滚。
- 可选重启 Docker 服务并做健康检查。
- 可选发送 Telegram 通知，方便放在 VPS 定时任务里跑。

## 适合谁用

- 自己部署了 `uni-api`，并且接了多个模型供应商。
- 经常需要调整 OpenAI、Claude、Gemini、DeepSeek、Qwen、Kimi 等模型名称。
- 想让模型配置保持可控，而不是每次都手工复制粘贴。

## 快速开始

### 1. 安装依赖

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 2. 配置上游服务商

在 `.env` 里按下面的格式添加 provider。工具会自动扫描 `PROVIDER_<NAME>_BASE_URL` 和 `PROVIDER_<NAME>_API_KEY`。

```bash
PROVIDER_OPENAI_BASE_URL=https://api.openai.com/v1/chat/completions
PROVIDER_OPENAI_API_KEY=sk-your-key

PROVIDER_DEEPSEEK_BASE_URL=https://api.deepseek.com/v1/chat/completions
PROVIDER_DEEPSEEK_API_KEY=sk-your-key

UNI_API_KEY=your-uni-api-key
```

不要把真实密钥提交到仓库。

### 3. 配置同步规则

编辑 `sync_config.yaml`，指定 `api.yaml` 路径、备份目录、模型重命名和过滤规则。

```yaml
uni_api:
  config_path: ./api.yaml
  backup_dir: ./backups

sync:
  model_renames:
    ^gpt-4o-\d+-\d+-\d+: gpt-4o
    ^gemini-2\.5-pro$: gemini-2.5-pro
    ^Qwen/Qwen3-(\d+)B$: qwen3-\1b

  model_excludes:
    - ".*-vision-preview$"
```

### 4. 先检查，再同步

```bash
python -m uni_api_sync check
python -m uni_api_sync sync --dry-run
python -m uni_api_sync sync
```

如果暂时不想重启服务或发送通知，可以这样跑：

```bash
python -m uni_api_sync sync --no-restart --no-notify
```

## 常用命令

```bash
# 检查环境变量里识别到的 provider
python -m uni_api_sync check

# 模拟同步，不修改文件
python -m uni_api_sync sync --dry-run

# 正式同步
python -m uni_api_sync sync

# 测试 Telegram 通知
python -m uni_api_sync test-notify
```

## 工作流程

1. 读取 `.env` 中的 provider 配置。
2. 对每个 provider 请求模型列表。
3. 根据 `sync_config.yaml` 过滤和重命名模型。
4. 更新 `api.yaml`，保留已有 provider 的部分附加配置。
5. 创建备份，必要时回滚。
6. 按配置重启服务、健康检查并发送通知。

## 定时任务示例

可以把同步放到 VPS 的 crontab 里，定期更新模型列表。

```bash
#!/bin/bash
cd /path/to/UniApiYamlEdit
source venv/bin/activate
python -m uni_api_sync sync
```

```bash
chmod +x run_sync.sh
crontab -e
# 每天凌晨 3 点执行
0 3 * * * /path/to/run_sync.sh >> /var/log/uni-api-sync.log 2>&1
```

## 项目结构

```text
UniApiYamlEdit/
├── sync_config.yaml        # 同步规则和服务配置
├── sample_api.yaml         # api.yaml 示例
├── api.yaml.example        # 示例配置
├── uni_api_sync/
│   ├── config.py           # 配置读取和环境变量解析
│   ├── sync.py             # 模型同步核心逻辑
│   ├── backup.py           # 备份和回滚
│   ├── service.py          # 服务重启和健康检查
│   ├── notify.py           # Telegram 通知
│   └── cli.py              # 命令行入口
└── requirements.txt
```

## 说明

这个工具默认面向个人或小团队自用，不是一个通用后台系统。它的重点是让模型配置可重复、可回滚、可检查。如果你只接一个 provider，手动维护可能更简单；当 provider 多起来以后，它才更有价值。

## License

MIT
