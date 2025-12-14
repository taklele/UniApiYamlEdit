"""配置管理和环境变量处理"""

import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv
from ruamel.yaml import YAML

# 加载 .env 文件
load_dotenv()


@dataclass
class SyncConfig:
    """同步配置"""
    model_renames: dict[str, str] = field(default_factory=dict)
    model_excludes: list[str] = field(default_factory=list)


@dataclass
class UniApiConfig:
    """uni-api 配置"""
    config_path: Path
    backup_dir: Path
    backup_keep_count: int = 10


@dataclass
class ServiceConfig:
    """服务管理配置"""
    container_name: str = "uni-api"
    restart_command: str = "docker restart uni-api"
    health_check_url: str = "http://localhost:8012/v1/models"
    health_check_api_key: str = ""
    health_check_timeout: int = 30
    health_check_retries: int = 3


@dataclass
class TelegramConfig:
    """Telegram 通知配置"""
    enabled: bool = False
    bot_token: str = ""
    chat_id: str = ""


@dataclass
class ProviderConfig:
    """Provider 配置（从环境变量读取）"""
    name: str
    base_url: str
    api_key: str


@dataclass
class Config:
    """完整配置"""
    sync: SyncConfig
    uni_api: UniApiConfig
    service: ServiceConfig
    telegram: TelegramConfig


def _expand_env_vars(value: str) -> str:
    """展开环境变量 ${VAR_NAME}"""
    if not isinstance(value, str):
        return value
    
    pattern = r'\$\{([^}]+)\}'
    
    def replace(match):
        var_name = match.group(1)
        return os.environ.get(var_name, match.group(0))
    
    return re.sub(pattern, replace, value)


def _expand_env_vars_recursive(obj):
    """递归展开所有字符串中的环境变量"""
    if isinstance(obj, str):
        return _expand_env_vars(obj)
    elif isinstance(obj, dict):
        return {k: _expand_env_vars_recursive(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [_expand_env_vars_recursive(item) for item in obj]
    return obj


def get_providers_from_env() -> list[ProviderConfig]:
    """从环境变量中读取 provider 配置
    
    格式: PROVIDER_<NAME>_BASE_URL 和 PROVIDER_<NAME>_API_KEY
    
    Returns:
        Provider 配置列表
    """
    providers = {}
    
    for key, value in os.environ.items():
        if key.startswith('PROVIDER_') and key.endswith('_BASE_URL'):
            # 提取 provider 名称
            name = key[9:-9]  # 去掉 PROVIDER_ 和 _BASE_URL
            if name:
                providers.setdefault(name, {})['base_url'] = value
        
        elif key.startswith('PROVIDER_') and key.endswith('_API_KEY'):
            # 提取 provider 名称
            name = key[9:-8]  # 去掉 PROVIDER_ 和 _API_KEY
            if name:
                providers.setdefault(name, {})['api_key'] = value
    
    # 转换为 ProviderConfig 列表
    result = []
    for name, config in providers.items():
        if 'base_url' in config and 'api_key' in config:
            result.append(ProviderConfig(
                name=name.lower(),  # 转为小写
                base_url=config['base_url'],
                api_key=config['api_key']
            ))
    
    return result


def load_config(config_path: Path) -> Config:
    """加载配置文件"""
    yaml = YAML()
    yaml.preserve_quotes = True
    
    with open(config_path, 'r', encoding='utf-8') as f:
        raw_config = yaml.load(f)
    
    # 展开环境变量
    raw_config = _expand_env_vars_recursive(raw_config)
    
    # 解析 sync 配置
    sync_raw = raw_config.get('sync', {})
    sync_config = SyncConfig(
        model_renames=sync_raw.get('model_renames', {}),
        model_excludes=sync_raw.get('model_excludes', []),
    )
    
    # 解析 uni_api 配置
    uni_api_raw = raw_config.get('uni_api', {})
    uni_api_config = UniApiConfig(
        config_path=Path(uni_api_raw.get('config_path', 'api.yaml')),
        backup_dir=Path(uni_api_raw.get('backup_dir', 'backups')),
        backup_keep_count=uni_api_raw.get('backup_keep_count', 10),
    )
    
    # 解析 service 配置
    service_raw = raw_config.get('service', {})
    service_config = ServiceConfig(
        container_name=service_raw.get('container_name', 'uni-api'),
        restart_command=service_raw.get('restart_command', 'docker restart uni-api'),
        health_check_url=service_raw.get('health_check_url', 'http://localhost:8012/v1/models'),
        health_check_api_key=service_raw.get('health_check_api_key', ''),
        health_check_timeout=service_raw.get('health_check_timeout', 30),
        health_check_retries=service_raw.get('health_check_retries', 3),
    )
    
    # 解析 telegram 配置
    telegram_raw = raw_config.get('telegram', {})
    telegram_config = TelegramConfig(
        enabled=telegram_raw.get('enabled', False),
        bot_token=telegram_raw.get('bot_token', ''),
        chat_id=telegram_raw.get('chat_id', ''),
    )
    
    return Config(
        sync=sync_config,
        uni_api=uni_api_config,
        service=service_config,
        telegram=telegram_config,
    )
