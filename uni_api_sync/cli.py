"""命令行入口"""

import sys
from pathlib import Path

import click

from . import __version__
from .backup import create_backup, rollback, cleanup_old_backups, list_backups
from .config import load_config, get_providers_from_env
from .notify import send_telegram_message, format_success_message, format_failure_message, format_test_message
from .service import restart_service, wait_for_service_ready
from .sync import sync_models


@click.group()
@click.version_option(version=__version__)
def cli():
    """Uni-API YAML Sync Tool - 从环境变量读取 provider 配置并同步模型"""
    pass


@cli.command()
@click.option('--config', '-c', type=click.Path(exists=True, path_type=Path), default='sync_config.yaml', help='配置文件路径')
@click.option('--dry-run', '-n', is_flag=True, help='模拟运行，不修改文件')
@click.option('--no-restart', is_flag=True, help='不重启服务')
@click.option('--no-notify', is_flag=True, help='不发送通知')
def sync(config: Path, dry_run: bool, no_restart: bool, no_notify: bool):
    """执行模型同步"""
    click.echo(f"📦 Uni-API Sync v{__version__}")
    
    if dry_run:
        click.echo("🔍 模拟运行模式")
    
    try:
        cfg = load_config(config)
    except Exception as e:
        click.echo(f"❌ 加载配置失败: {e}", err=True)
        sys.exit(1)
    
    # 显示从环境变量读取的 providers
    env_providers = get_providers_from_env()
    click.echo(f"\n📋 从环境变量读取到 {len(env_providers)} 个 providers:")
    for p in env_providers:
        click.echo(f"   • {p.name}")
    
    backup_path = None
    
    try:
        # 创建备份（如果文件存在）
        if not dry_run and cfg.uni_api.config_path.exists():
            click.echo("\n💾 创建备份...")
            backup_path = create_backup(cfg.uni_api.config_path, cfg.uni_api.backup_dir)
            click.echo(f"   {backup_path}")
            cleanup_old_backups(cfg.uni_api.backup_dir, cfg.uni_api.backup_keep_count)
        elif not dry_run:
            click.echo("\n📝 首次运行，将创建新的 api.yaml")
        
        click.echo("\n🔄 同步模型...")
        sync_result = sync_models(cfg, dry_run=dry_run)
        
        for pr in sync_result.provider_results:
            if pr.success:
                status = "🆕 新建" if pr.is_new_provider else "✅ 更新"
                click.echo(f"\n   {status} {pr.provider_name}:")
                click.echo(f"      新增: {len(pr.added_models)} 个模型")
                if pr.added_models:
                    for m in pr.added_models[:10]:  # 显示前10个
                        click.echo(f"        + {m}")
                    if len(pr.added_models) > 10:
                        click.echo(f"        ... 还有 {len(pr.added_models) - 10} 个")
                
                if pr.removed_models:
                    click.echo(f"      移除: {len(pr.removed_models)} 个模型")
                    for m in pr.removed_models[:10]:
                        click.echo(f"        - {m}")
                    if len(pr.removed_models) > 10:
                        click.echo(f"        ... 还有 {len(pr.removed_models) - 10} 个")
            else:
                click.echo(f"   ❌ {pr.provider_name}: {pr.error}")
        
        if not sync_result.success:
            # 检查是否有任何 provider 成功
            any_success = any(r.success for r in sync_result.provider_results)
            if any_success:
                # 至少有一个成功，显示警告但继续
                click.echo(f"\n⚠️ 警告: 部分 provider 同步失败，但至少有一个成功，继续执行")
            else:
                # 全部失败，抛出异常
                raise Exception(sync_result.error or "所有 provider 同步失败")
        
        if not dry_run and not no_restart:
            click.echo("\n🔄 重启服务...")
            success, msg = restart_service(cfg.service.restart_command)
            if not success:
                raise Exception(f"重启失败: {msg}")
            
            click.echo("🏥 健康检查...")
            is_healthy, msg = wait_for_service_ready(
                cfg.service.health_check_url,
                cfg.service.health_check_api_key,
                max_wait=cfg.service.health_check_timeout,
            )
            if not is_healthy:
                raise Exception(f"健康检查失败: {msg}")
            click.echo(f"   {msg}")
        
        click.echo("\n✅ 同步完成!")
        
        if not no_notify and cfg.telegram.enabled and not dry_run:
            message = format_success_message(sync_result, health_check_passed=True)
            send_telegram_message(cfg.telegram.bot_token, cfg.telegram.chat_id, message)
        
    except Exception as e:
        click.echo(f"\n❌ 错误: {e}", err=True)
        
        if backup_path and not dry_run:
            click.echo("↩️ 回滚...")
            if rollback(cfg.uni_api.config_path, cfg.uni_api.backup_dir):
                click.echo("   回滚成功")
                if not no_restart:
                    restart_service(cfg.service.restart_command)
        
        if not no_notify and cfg.telegram.enabled and not dry_run:
            message = format_failure_message(str(e), rolled_back=backup_path is not None)
            send_telegram_message(cfg.telegram.bot_token, cfg.telegram.chat_id, message)
        
        sys.exit(1)


@cli.command()
@click.option('--config', '-c', type=click.Path(exists=True, path_type=Path), default='sync_config.yaml')
def check(config: Path):
    """检查环境变量中的 provider 配置"""
    click.echo(f"📦 Uni-API Sync v{__version__}\n")
    
    env_providers = get_providers_from_env()
    
    if not env_providers:
        click.echo("❌ 未找到 provider 配置")
        click.echo("\n请在 .env 文件中配置:")
        click.echo("  PROVIDER_<NAME>_BASE_URL=...")
        click.echo("  PROVIDER_<NAME>_API_KEY=...")
        sys.exit(1)
    
    click.echo(f"找到 {len(env_providers)} 个 providers:\n")
    for p in env_providers:
        click.echo(f"📦 {p.name}")
        click.echo(f"   URL: {p.base_url}")
        click.echo(f"   Key: {p.api_key[:10]}..." if len(p.api_key) > 10 else f"   Key: {p.api_key}")
        click.echo()


@cli.command()
@click.option('--config', '-c', type=click.Path(exists=True, path_type=Path), default='sync_config.yaml')
def test_notify(config: Path):
    """测试 Telegram 通知"""
    try:
        cfg = load_config(config)
    except Exception as e:
        click.echo(f"❌ 加载配置失败: {e}", err=True)
        sys.exit(1)
    
    if not cfg.telegram.enabled:
        click.echo("❌ Telegram 通知未启用")
        sys.exit(1)
    
    click.echo("📤 发送测试通知...")
    message = format_test_message()
    success, msg = send_telegram_message(cfg.telegram.bot_token, cfg.telegram.chat_id, message)
    
    if success:
        click.echo("✅ 发送成功!")
    else:
        click.echo(f"❌ 发送失败: {msg}")
        sys.exit(1)


def main():
    cli()


if __name__ == '__main__':
    main()
