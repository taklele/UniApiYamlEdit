"""模型同步核心模块 - 从环境变量读取 provider 配置并同步模型"""

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

import httpx
from ruamel.yaml import YAML

from .config import Config, SyncConfig, ProviderConfig, get_providers_from_env


@dataclass
class ProviderSyncResult:
    """单个 provider 的同步结果"""
    provider_name: str
    success: bool
    added_models: list[str] = field(default_factory=list)
    removed_models: list[str] = field(default_factory=list)
    is_new_provider: bool = False
    error: Optional[str] = None


@dataclass
class SyncResult:
    """完整同步结果"""
    success: bool
    provider_results: list[ProviderSyncResult] = field(default_factory=list)
    error: Optional[str] = None


def fetch_models_from_provider(base_url: str, api_key: str, timeout: int = 30) -> list[str]:
    """从上游服务商获取模型列表"""
    url = base_url.rstrip('/')
    
    # 移除常见的后缀
    for suffix in ['/chat/completions', '/completions', '/responses']:
        if url.endswith(suffix):
            url = url[:-len(suffix)]
            break
    
    # 确保有 /v1
    if not url.endswith('/v1'):
        if '/v1' in url:
            url = url[:url.index('/v1') + 3]
        else:
            url = url + '/v1'
    
    models_url = url + '/models'
    
    headers = {
        'Authorization': f'Bearer {api_key}',
        'Content-Type': 'application/json',
    }
    
    with httpx.Client(timeout=timeout) as client:
        response = client.get(models_url, headers=headers)
        response.raise_for_status()
        data = response.json()
    
    # 提取模型 ID
    models = []
    if 'data' in data:
        for model in data['data']:
            if 'id' in model:
                models.append(model['id'])
    
    return models


def filter_models(models: list[str], excludes: list[str]) -> list[str]:
    """根据排除规则过滤模型"""
    if not excludes:
        return models
    
    patterns = [re.compile(pattern) for pattern in excludes]
    
    filtered = []
    for model in models:
        should_exclude = False
        for pattern in patterns:
            if pattern.match(model):
                should_exclude = True
                break
        if not should_exclude:
            filtered.append(model)
    
    return filtered


def apply_renames(models: list[str], renames: dict[str, str]) -> list[dict | str]:
    """应用重命名规则
    
    支持两种格式：
    1. 精确匹配: "gpt-4o-2024-11-20": "gpt-4o"
    2. 正则表达式: "^claude-.*-sonnet-\\d+": "claude-sonnet"
       (以 ^ 开头的 key 会被当作正则表达式)
    """
    result = []
    
    # 分离精确匹配和正则表达式规则
    exact_renames = {}
    regex_renames = []
    
    for pattern, new_name in renames.items():
        if pattern.startswith('^'):
            # 正则表达式规则
            regex_renames.append((re.compile(pattern), new_name))
        else:
            # 精确匹配规则
            exact_renames[pattern] = new_name
    
    for model in models:
        renamed = False
        
        # 先尝试精确匹配（优先级更高）
        if model in exact_renames:
            result.append({model: exact_renames[model]})
            renamed = True
        else:
            # 尝试正则表达式匹配
            for pattern, new_name_template in regex_renames:
                match = pattern.match(model)
                if match:
                    # 使用 pattern.sub() 来正确处理捕获组
                    new_name = pattern.sub(new_name_template, model)
                    result.append({model: new_name})
                    renamed = True
                    break
        
        # 如果没有匹配到任何规则，保持原名
        if not renamed:
            result.append(model)
    
    return result


def load_api_yaml(config_path: Path) -> dict:
    """加载 api.yaml 配置文件"""
    yaml = YAML()
    yaml.preserve_quotes = True
    
    if not config_path.exists():
        # 如果文件不存在，创建基本结构
        return {
            'providers': [],
            'api_keys': [],
            'preferences': {}
        }
    
    with open(config_path, 'r', encoding='utf-8') as f:
        return yaml.load(f) or {'providers': [], 'api_keys': [], 'preferences': {}}


def save_api_yaml(config_path: Path, data: dict):
    """保存 api.yaml 配置文件"""
    yaml = YAML()
    yaml.preserve_quotes = True
    yaml.indent(mapping=2, sequence=4, offset=2)
    yaml.default_flow_style = False
    
    # 确保目录存在
    config_path.parent.mkdir(parents=True, exist_ok=True)
    
    with open(config_path, 'w', encoding='utf-8') as f:
        yaml.dump(data, f)


def sync_provider_models(
    provider_config: ProviderConfig,
    sync_config: SyncConfig,
    existing_provider: Optional[dict] = None,
) -> tuple[dict, ProviderSyncResult]:
    """同步单个 provider 的模型
    
    Args:
        provider_config: 从环境变量读取的 provider 配置
        sync_config: 同步配置
        existing_provider: api.yaml 中已存在的 provider 配置（如果有）
        
    Returns:
        (更新后的 provider 配置, 同步结果)
    """
    provider_name = provider_config.name
    is_new = existing_provider is None
    
    try:
        # 获取当前模型列表（用于对比）
        current_models = existing_provider.get('model', []) if existing_provider else []
        current_model_names = set()
        for m in current_models:
            if isinstance(m, str):
                current_model_names.add(m)
            elif isinstance(m, dict):
                # 对于重命名的模型，使用重命名后的名称（value）
                current_model_names.update(m.values())
        
        # 从上游获取模型列表
        upstream_models = fetch_models_from_provider(
            provider_config.base_url,
            provider_config.api_key
        )
        
        # 过滤模型
        filtered_models = filter_models(upstream_models, sync_config.model_excludes)
        
        # 应用重命名
        new_models = apply_renames(filtered_models, sync_config.model_renames)
        
        # 计算新增和移除的模型（使用重命名后的名称）
        new_model_names = set()
        for m in new_models:
            if isinstance(m, str):
                new_model_names.add(m)
            elif isinstance(m, dict):
                # 对于重命名的模型，使用重命名后的名称（value）
                new_model_names.update(m.values())
        
        added = list(new_model_names - current_model_names)
        removed = list(current_model_names - new_model_names)
        
        # 创建或更新 provider 配置
        updated_provider = {
            'provider': provider_name,
            'base_url': provider_config.base_url,
            'api': provider_config.api_key,
            'model': new_models,
        }
        
        # 如果是已存在的 provider，保留其他配置
        if existing_provider:
            for key in ['tools', 'notes', 'preferences']:
                if key in existing_provider:
                    updated_provider[key] = existing_provider[key]
        
        return updated_provider, ProviderSyncResult(
            provider_name=provider_name,
            success=True,
            added_models=added,
            removed_models=removed,
            is_new_provider=is_new,
        )
        
    except httpx.HTTPStatusError as e:
        return None, ProviderSyncResult(
            provider_name=provider_name,
            success=False,
            error=f"HTTP error: {e.response.status_code}",
            is_new_provider=is_new,
        )
    except Exception as e:
        return None, ProviderSyncResult(
            provider_name=provider_name,
            success=False,
            error=str(e),
            is_new_provider=is_new,
        )


def sync_models(config: Config, dry_run: bool = False) -> SyncResult:
    """执行模型同步
    
    从环境变量读取 provider 配置，自动创建或更新 api.yaml 中的 providers
    
    Args:
        config: 完整配置
        dry_run: 是否为模拟运行（不实际修改文件）
        
    Returns:
        同步结果
    """
    try:
        # 从环境变量读取 provider 配置
        env_providers = get_providers_from_env()
        
        if not env_providers:
            return SyncResult(
                success=False,
                error="No providers found in environment variables (PROVIDER_<NAME>_BASE_URL and PROVIDER_<NAME>_API_KEY)"
            )
        
        # 加载 api.yaml
        api_yaml = load_api_yaml(config.uni_api.config_path)
        
        # 获取现有的 providers
        existing_providers = {p.get('provider', ''): p for p in api_yaml.get('providers', [])}
        
        # 同步每个 provider
        provider_results = []
        updated_providers = []
        
        for env_provider in env_providers:
            existing = existing_providers.get(env_provider.name)
            updated_provider, result = sync_provider_models(
                env_provider,
                config.sync,
                existing
            )
            
            provider_results.append(result)
            
            if result.success and updated_provider:
                updated_providers.append(updated_provider)
            elif existing:
                # 如果同步失败但 provider 已存在，保留原配置
                updated_providers.append(existing)
        
        # 保留不在环境变量中的 providers
        for name, provider in existing_providers.items():
            if name not in [p.name for p in env_providers]:
                updated_providers.append(provider)
        
        # 更新 api.yaml
        api_yaml['providers'] = updated_providers
        
        # 检查是否全部成功
        all_success = all(r.success for r in provider_results)
        
        # 如果不是 dry_run，保存文件
        if not dry_run:
            save_api_yaml(config.uni_api.config_path, api_yaml)
        
        return SyncResult(
            success=all_success,
            provider_results=provider_results,
        )
        
    except Exception as e:
        return SyncResult(
            success=False,
            error=str(e)
        )
