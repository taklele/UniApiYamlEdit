"""Telegram 通知模块"""

from datetime import datetime
from typing import Optional

import httpx

from .sync import SyncResult


def send_telegram_message(bot_token: str, chat_id: str, message: str, parse_mode: str = "HTML") -> tuple[bool, str]:
    """发送 Telegram 消息"""
    url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    payload = {"chat_id": chat_id, "text": message, "parse_mode": parse_mode}
    
    try:
        with httpx.Client(timeout=30) as client:
            response = client.post(url, json=payload)
            if response.status_code == 200:
                return True, "Message sent"
            else:
                return False, f"HTTP {response.status_code}: {response.text}"
    except Exception as e:
        return False, str(e)


def format_success_message(sync_result: SyncResult, health_check_passed: bool = True) -> str:
    """格式化成功消息"""
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    lines = ["✅ <b>Uni-API 模型同步成功</b>", ""]
    
    lines.append("📊 <b>同步结果:</b>")
    for pr in sync_result.provider_results:
        if pr.success:
            status = "🆕 新建" if pr.is_new_provider else "✓"
            added = len(pr.added_models)
            removed = len(pr.removed_models)
            lines.append(f"  • {pr.provider_name}: {status} (+{added}, -{removed})")
        else:
            lines.append(f"  • {pr.provider_name}: ❌ {pr.error}")
    
    lines.append("")
    if health_check_passed:
        lines.append("🔄 服务已重启并通过健康检查")
    else:
        lines.append("⚠️ 服务重启后健康检查未完成")
    
    lines.append(f"⏰ {now}")
    return "\n".join(lines)


def format_failure_message(error: str, sync_result: Optional[SyncResult] = None, rolled_back: bool = False) -> str:
    """格式化失败消息"""
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    lines = ["❌ <b>Uni-API 模型同步失败</b>", ""]
    lines.append(f"🔴 <b>错误:</b> {error}")
    lines.append("")
    
    if rolled_back:
        lines.append("↩️ 已回滚到上一版本")
    
    if sync_result and sync_result.provider_results:
        lines.append("")
        lines.append("📋 <b>详情:</b>")
        for pr in sync_result.provider_results:
            status = "✓" if pr.success else "✗"
            lines.append(f"  • {pr.provider_name}: {status}")
            if pr.error:
                lines.append(f"    └ {pr.error}")
    
    lines.append(f"⏰ {now}")
    return "\n".join(lines)


def format_test_message() -> str:
    """格式化测试消息"""
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    return f"🔔 <b>Uni-API Sync 测试通知</b>\n\n这是一条测试消息。\n⏰ {now}"
