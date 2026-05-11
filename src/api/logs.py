"""
实时日志输出API - 为工作流提供实时日志流
"""
from fastapi import APIRouter, BackgroundTasks
from typing import Dict, Any
import asyncio
import logging
import time
from collections import deque

from ..utils.logger import get_logger

logger = get_logger()

router = APIRouter()

# 全局日志缓冲区
class LogBuffer:
    """日志缓冲区"""
    def __init__(self, max_size=1000):
        self.logs = deque(maxlen=max_size)
        self.subscribers = set()
        self._log_id_counter = 0  # 添加日志ID计数器

    def add_log(self, task_id: str, level: str, message: str):
        """添加日志"""
        self._log_id_counter += 1  # 递增ID计数器
        log_entry = {
            "id": self._log_id_counter,  # 添加唯一ID
            "task_id": task_id,
            "level": level,
            "message": message,
            "timestamp": time.time()
        }
        self.logs.append(log_entry)
        logger.info(f"[{task_id}] {level}: {message}")

    def get_logs(self, task_id: str, last_id: int = 0):
        """获取指定任务的日志"""
        return [log for log in self.logs if log["task_id"] == task_id and log.get("id", 0) > last_id]

    def subscribe(self, task_id: str):
        """订阅任务日志"""
        if task_id not in self.subscribers:
            self.subscribers.add(task_id)

    def unsubscribe(self, task_id: str):
        """取消订阅"""
        self.subscribers.discard(task_id)

# 全局日志缓冲区
log_buffer = LogBuffer()


class WorkflowLogger:
    """工作流日志记录器"""

    def __init__(self, task_id: str):
        self.task_id = task_id
        self.log_count = 0

    def info(self, message: str):
        """记录信息日志"""
        self.log_count += 1
        log_buffer.add_log(self.task_id, "INFO", f"[{self.log_count}] {message}")

    def error(self, message: str):
        """记录错误日志"""
        self.log_count += 1
        log_buffer.add_log(self.task_id, "ERROR", f"[{self.log_count}] ❌ {message}")

    def success(self, message: str):
        """记录成功日志"""
        self.log_count += 1
        log_buffer.add_log(self.task_id, "SUCCESS", f"[{self.log_count}] ✅ {message}")

    def warning(self, message: str):
        """记录警告日志"""
        self.log_count += 1
        log_buffer.add_log(self.task_id, "WARNING", f"[{self.log_count}] ⚠️ {message}")


@router.get("/logs/{task_id}")
async def get_workflow_logs(task_id: str, last_id: int = 0):
    """
    获取工作流实时日志

    Args:
        task_id: 任务ID
        last_id: 最后获取的日志ID

    Returns:
        日志列表
    """
    logs = log_buffer.get_logs(task_id, last_id)
    return {"task_id": task_id, "logs": logs, "has_more": len(logs) > 0}


@router.get("/logs/{task_id}/stream")
async def stream_logs(task_id: str):
    """
    流式获取工作流日志（使用轮询）

    Args:
        task_id: 任务ID

    Returns:
    流式日志响应
    """
    from fastapi.responses import StreamingResponse

    async def generate_logs():
        last_id = 0
        while True:
            logs = log_buffer.get_logs(task_id, last_id)
            if logs:
                last_id = logs[-1].get("id", 0)
                for log in logs:
                    yield f"data: {log['level']} - {log['message']}\n\n"

            # 检查任务是否完成
            # 这里可以添加逻辑来检测任务状态
            await asyncio.sleep(1)  # 每秒检查一次

    return StreamingResponse(
        generate_logs(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
        }
    )


@router.post("/logs/{task_id}/add")
async def add_test_log(task_id: str, message: dict):
    """
    添加测试日志（用于测试）
    """
    log_buffer.add_log(task_id, "INFO", message.get("message", ""))
    return {"success": True, "message": "日志已添加"}
