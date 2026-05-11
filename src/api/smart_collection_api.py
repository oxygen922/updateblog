"""
智能采集API - 智能采集器V3的Web接口

提供RESTful API接口，支持：
1. 按分类采集（XAI Web Search + Bright Data + AI改写）
2. 实时进度推送（WebSocket）
3. 2026年时效性新闻
"""
from fastapi import APIRouter, HTTPException, BackgroundTasks
from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
from datetime import datetime

from ..collector.smart_collector_v3 import SmartCollectorV3
from ..utils.logger import get_logger
from src.websocket_manager import websocket_manager

logger = get_logger()
router = APIRouter()


# ==================== 数据模型 ====================

class CategoryCollectionModel(BaseModel):
    """按分类采集模型"""
    category_name: str = Field(..., description="分类名称（如：Artificial Intelligence）")
    category_desc: str = Field(..., description="分类描述")
    target_articles: int = Field(default=3, description="目标文章数")

    class Config:
        json_schema_extra = {
            "example": {
                "category_name": "Artificial Intelligence",
                "category_desc": "AI and machine learning news",
                "target_articles": 3
            }
        }


class CollectionTaskModel(BaseModel):
    """采集任务模型"""
    task_id: str
    status: str  # pending, running, completed, failed
    task_type: str  # category
    parameters: Dict[str, Any]
    result: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
    created_at: str
    completed_at: Optional[str] = None


class CollectionResponseModel(BaseModel):
    """采集响应模型"""
    success: bool
    message: str
    task_id: Optional[str] = None
    articles: Optional[List[Dict[str, Any]]] = None


# ==================== 全局变量 ====================

# 存储采集任务状态
collection_tasks: Dict[str, CollectionTaskModel] = {}
collector = SmartCollectorV3()


# ==================== 辅助函数 ====================

def generate_task_id() -> str:
    """生成任务ID"""
    from uuid import uuid4
    return f"collection_{uuid4().hex[:8]}"


async def notify_progress(task_id: str, message: str, data: Dict[str, Any] = None):
    """通过WebSocket推送进度"""
    try:
        await websocket_manager.broadcast_to_all({
            "type": "collection_progress",
            "task_id": task_id,
            "message": message,
            "data": data,
            "timestamp": datetime.now().isoformat()
        })
    except Exception as e:
        logger.error(f"推送进度失败: {e}")


# ==================== API端点 ====================

@router.post("/collect/category", response_model=CollectionResponseModel)
async def collect_by_category(
    task_data: CategoryCollectionModel,
    background_tasks: BackgroundTasks
):
    """
    按分类采集文章（异步执行）

    Args:
        task_data: 分类采集参数
        background_tasks: 后台任务

    Returns:
        采集任务响应
    """
    task_id = generate_task_id()

    try:
        logger.info(f"创建分类采集任务: {task_id}, 分类: {task_data.category_name}")

        # 创建任务记录
        collection_tasks[task_id] = CollectionTaskModel(
            task_id=task_id,
            status="pending",
            task_type="category",
            parameters=task_data.dict(),
            result=None,
            error=None,
            created_at=datetime.now().isoformat(),
            completed_at=None
        )

        # 通知任务创建
        await notify_progress(task_id, "✅ 采集任务已创建", {"status": "pending"})

        # 后台执行采集
        background_tasks.add_task(
            execute_category_collection,
            task_id,
            task_data
        )

        return CollectionResponseModel(
            success=True,
            message=f"✅ 采集任务已创建，任务ID: {task_id}",
            task_id=task_id
        )

    except Exception as e:
        logger.error(f"创建采集任务失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/tasks/{task_id}")
async def get_task_status(task_id: str):
    """
    获取采集任务状态

    Args:
        task_id: 任务ID

    Returns:
        任务状态
    """
    if task_id not in collection_tasks:
        raise HTTPException(status_code=404, detail="任务不存在")

    return collection_tasks[task_id]


@router.get("/tasks")
async def list_all_tasks():
    """
    获取所有采集任务

    Returns:
        任务列表
    """
    return {
        "tasks": list(collection_tasks.values()),
        "total": len(collection_tasks)
    }


@router.delete("/tasks/{task_id}")
async def delete_task(task_id: str):
    """
    删除采集任务

    Args:
        task_id: 任务ID

    Returns:
        删除结果
    """
    if task_id not in collection_tasks:
        raise HTTPException(status_code=404, detail="任务不存在")

    del collection_tasks[task_id]

    return {
        "success": True,
        "message": f"✅ 任务已删除: {task_id}"
    }


# ==================== 后台执行函数 ====================

async def execute_category_collection(task_id: str, task_data: CategoryCollectionModel):
    """
    后台执行分类采集

    Args:
        task_id: 任务ID
        task_data: 任务数据
    """
    try:
        logger.info(f"开始执行分类采集: {task_id}")

        # 更新任务状态
        collection_tasks[task_id].status = "running"
        await notify_progress(task_id, "🔄 正在生成2026年资讯关键词...")

        # 执行采集和改写
        result = collector.collect_and_rewrite(
            category_name=task_data.category_name,
            category_desc=task_data.category_desc,
            target_articles=task_data.target_articles
        )

        if 'error' in result:
            raise Exception(result['error'])

        # 更新任务状态
        collection_tasks[task_id].status = "completed"
        collection_tasks[task_id].completed_at = datetime.now().isoformat()
        collection_tasks[task_id].result = result

        await notify_progress(
            task_id,
            f"✅ 采集完成！共{result['article_count']}篇文章，已改写",
            {
                "status": "completed",
                "method": result['method'],
                "keyword": result['keyword'],
                "articles_count": result['article_count'],
                "total_time": result['total_time'],
                "rewritten_word_count": result['rewritten_article']['word_count']
            }
        )

        logger.success(f"分类采集完成: {task_id}")

    except Exception as e:
        logger.error(f"分类采集失败: {task_id}, 错误: {e}")

        # 更新任务状态
        collection_tasks[task_id].status = "failed"
        collection_tasks[task_id].completed_at = datetime.now().isoformat()
        collection_tasks[task_id].error = str(e)

        await notify_progress(
            task_id,
            f"❌ 采集失败: {str(e)}",
            {"status": "failed", "error": str(e)}
        )
