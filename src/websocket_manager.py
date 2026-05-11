"""
WebSocket连接管理器 - 管理任务进度推送
"""
from typing import Dict, Set
from fastapi import WebSocket
from src.utils.logger import get_logger

logger = get_logger()


class WebSocketManager:
    """WebSocket连接管理器"""

    def __init__(self):
        """初始化管理器"""
        # task_id -> WebSocket连接集合
        self.active_connections: Dict[str, Set[WebSocket]] = {}

    async def connect(self, websocket: WebSocket, task_id: str):
        """
        连接WebSocket

        Args:
            websocket: WebSocket连接
            task_id: 任务ID
        """
        await websocket.accept()
        if task_id not in self.active_connections:
            self.active_connections[task_id] = set()
        self.active_connections[task_id].add(websocket)
        logger.info(f"WebSocket连接建立: {task_id}, 当前连接数: {len(self.active_connections[task_id])}")

    def disconnect(self, websocket: WebSocket, task_id: str):
        """
        断开WebSocket连接

        Args:
            websocket: WebSocket连接
            task_id: 任务ID
        """
        if task_id in self.active_connections:
            self.active_connections[task_id].discard(websocket)
            if not self.active_connections[task_id]:
                del self.active_connections[task_id]
            logger.info(f"WebSocket连接断开: {task_id}, 剩余连接数: {len(self.active_connections.get(task_id, set()))}")

    async def broadcast(self, task_id: str, message: dict):
        """
        向指定任务的所有WebSocket连接广播消息

        Args:
            task_id: 任务ID
            message: 消息内容
        """
        if task_id not in self.active_connections:
            return

        # 复制连接集合，避免在迭代过程中修改
        connections = self.active_connections[task_id].copy()
        disconnected = []

        for connection in connections:
            try:
                await connection.send_json(message)
            except Exception as e:
                logger.error(f"发送WebSocket消息失败: {task_id}, 错误: {e}")
                disconnected.append(connection)

        # 清理断开的连接
        for connection in disconnected:
            self.disconnect(connection, task_id)

    def has_connections(self, task_id: str) -> bool:
        """检查指定任务是否有活跃连接"""
        return task_id in self.active_connections and len(self.active_connections[task_id]) > 0


# 全局WebSocket管理器实例
websocket_manager = WebSocketManager()