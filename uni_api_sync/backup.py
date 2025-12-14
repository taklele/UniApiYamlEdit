"""备份和回滚模块"""

import shutil
from datetime import datetime
from pathlib import Path


def create_backup(config_path: Path, backup_dir: Path) -> Path:
    """创建配置文件备份"""
    backup_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    backup_name = f"api.yaml.{timestamp}.bak"
    backup_path = backup_dir / backup_name
    shutil.copy2(config_path, backup_path)
    return backup_path


def get_latest_backup(backup_dir: Path) -> Path | None:
    """获取最新的备份文件"""
    if not backup_dir.exists():
        return None
    backups = sorted(backup_dir.glob("api.yaml.*.bak"), key=lambda p: p.stat().st_mtime, reverse=True)
    return backups[0] if backups else None


def list_backups(backup_dir: Path) -> list[Path]:
    """列出所有备份文件（按时间倒序）"""
    if not backup_dir.exists():
        return []
    return sorted(backup_dir.glob("api.yaml.*.bak"), key=lambda p: p.stat().st_mtime, reverse=True)


def rollback(config_path: Path, backup_dir: Path) -> bool:
    """回滚到最新备份"""
    latest_backup = get_latest_backup(backup_dir)
    if not latest_backup:
        return False
    shutil.copy2(latest_backup, config_path)
    return True


def cleanup_old_backups(backup_dir: Path, keep_count: int):
    """清理旧备份，只保留最近的 N 个"""
    backups = list_backups(backup_dir)
    for backup in backups[keep_count:]:
        backup.unlink()
