"""
完整工作流API - 整合智能采集V3 + AI改写 + 图片处理 + GitHub推送

流程：
1. 从GitHub仓库读取导航分类
2. DeepSeek AI生成搜索关键词
3. 智能采集V3批量采集文章（XAI Web Search + Bright Data + AI改写）
4. AI改写内容
5. 图片处理 + R2上传
6. 推送到GitHub仓库
"""
from fastapi import APIRouter, HTTPException, BackgroundTasks, WebSocket
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
from datetime import datetime
import asyncio

from ..automation.auto_workflow import AutoWorkflowManager
from ..utils.logger import get_logger
from ..utils.config import config
from src.websocket_manager import websocket_manager

logger = get_logger()
router = APIRouter()


# ==================== 数据模型 ====================

class FullWorkflowRequest(BaseModel):
    """完整工作流请求模型"""
    articles_per_category: int = Field(default=5, description="每个分类采集文章数", ge=1, le=50)
    target_audience: str = Field(default="欧美科技爱好者", description="目标受众")
    use_smart_collection: bool = Field(default=True, description="使用智能采集V3（XAI + Bright Data + AI改写）")
    use_ai_keywords: bool = Field(default=True, description="使用DeepSeek AI生成关键词")
    enable_ai_rewrite: bool = Field(default=True, description="启用AI改写")
    enable_image_processing: bool = Field(default=True, description="启用图片处理")
    enable_github_push: bool = Field(default=True, description="启用GitHub推送")

    class Config:
        json_schema_extra = {
            "example": {
                "articles_per_category": 5,
                "target_audience": "欧美科技爱好者",
                "use_smart_collection": True,
                "use_ai_keywords": True,
                "enable_ai_rewrite": True,
                "enable_image_processing": True,
                "enable_github_push": True
            }
        }


class WorkflowTaskModel(BaseModel):
    """工作流任务模型"""
    task_id: str
    status: str  # pending, running, completed, failed
    progress: int  # 0-100
    current_step: str
    steps_completed: List[str]
    result: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
    created_at: str
    completed_at: Optional[str] = None


class WorkflowResponseModel(BaseModel):
    """工作流响应模型"""
    success: bool
    message: str
    task_id: Optional[str] = None


# ==================== 全局变量 ====================

# 存储工作流任务状态
workflow_tasks: Dict[str, WorkflowTaskModel] = {}


# ==================== 辅助函数 ====================

def generate_task_id() -> str:
    """生成任务ID"""
    from uuid import uuid4
    return f"workflow_{uuid4().hex[:8]}"


async def notify_workflow_progress(
    task_id: str,
    progress: int,
    step: str,
    message: str = ""
):
    """通过WebSocket推送工作流进度"""
    try:
        # 更新任务状态
        if task_id in workflow_tasks:
            workflow_tasks[task_id].progress = progress
            workflow_tasks[task_id].current_step = step

            if step not in workflow_tasks[task_id].steps_completed:
                workflow_tasks[task_id].steps_completed.append(step)

        # 推送到WebSocket
        await websocket_manager.broadcast_to_all({
            "type": "workflow_progress",
            "task_id": task_id,
            "progress": progress,
            "step": step,
            "message": message,
            "timestamp": datetime.now().isoformat()
        })
    except Exception as e:
        logger.error(f"推送工作流进度失败: {e}")


class WorkflowLogger:
    """工作流日志记录器 - 用于实时输出到WebSocket"""

    def __init__(self, task_id: str):
        self.task_id = task_id

    def info(self, message: str):
        logger.info(message)
        asyncio.create_task(notify_workflow_progress(self.task_id, 0, "info", message))

    def success(self, message: str):
        logger.success(message)
        asyncio.create_task(notify_workflow_progress(self.task_id, 0, "success", message))

    def warning(self, message: str):
        logger.warning(message)
        asyncio.create_task(notify_workflow_progress(self.task_id, 0, "warning", message))

    def error(self, message: str):
        logger.error(message)
        asyncio.create_task(notify_workflow_progress(self.task_id, 0, "error", message))


# ==================== 后台执行函数 ====================

async def execute_full_workflow(
    task_id: str,
    task_data: FullWorkflowRequest,
    background_tasks: BackgroundTasks
):
    """
    后台执行完整工作流

    Args:
        task_id: 任务ID
        task_data: 任务数据
        background_tasks: 后台任务
    """
    try:
        logger.info(f"开始执行完整工作流: {task_id}")

        # 创建工作流日志记录器
        workflow_logger = WorkflowLogger(task_id)

        # 创建工作流管理器
        workflow_manager = AutoWorkflowManager(
            github_token=config.github.token,
            github_repo=config.github.repo,
            github_email=config.github.email,
            workflow_logger=workflow_logger
        )

        # 更新进度
        await notify_workflow_progress(task_id, 10, "initializing", "工作流初始化完成")

        # 执行工作流
        if task_data.use_smart_collection:
            # 使用智能采集V3工作流
            result = workflow_manager.run_daily_workflow(
                articles_per_category=task_data.articles_per_category,
                target_audience=task_data.target_audience,
                use_smart_collection=True,
                use_ai_keywords=task_data.use_ai_keywords
            )
        else:
            # 使用RSS工作流
            result = workflow_manager.run_daily_workflow(
                articles_per_category=task_data.articles_per_category,
                target_audience=task_data.target_audience,
                use_smart_collection=False
            )

        # 更新任务状态
        if result.get("success"):
            workflow_tasks[task_id].status = "completed"
            workflow_tasks[task_id].completed_at = datetime.now().isoformat()
            workflow_tasks[task_id].result = result
            workflow_tasks[task_id].progress = 100

            await notify_workflow_progress(
                task_id, 100, "completed",
                f"工作流完成！推送了{result.get('pushed_count', 0)}篇文章"
            )
            logger.success(f"完整工作流执行成功: {task_id}")
        else:
            workflow_tasks[task_id].status = "failed"
            workflow_tasks[task_id].error = result.get("error", "未知错误")
            workflow_tasks[task_id].completed_at = datetime.now().isoformat()

            await notify_workflow_progress(
                task_id, 0, "failed",
                f"工作流失败: {result.get('error', '未知错误')}"
            )
            logger.error(f"完整工作流执行失败: {task_id}")

    except Exception as e:
        logger.error(f"完整工作流执行异常: {task_id}, 错误: {e}")

        # 更新任务状态
        workflow_tasks[task_id].status = "failed"
        workflow_tasks[task_id].error = str(e)
        workflow_tasks[task_id].completed_at = datetime.now().isoformat()

        await notify_workflow_progress(
            task_id, 0, "failed",
            f"工作流异常: {str(e)}"
        )


# ==================== API端点 ====================

@router.post("/start", response_model=WorkflowResponseModel)
async def start_full_workflow(
    task_data: FullWorkflowRequest,
    background_tasks: BackgroundTasks
):
    """
    启动完整工作流（异步执行）

    Args:
        task_data: 工作流参数
        background_tasks: 后台任务

    Returns:
        工作流响应
    """
    task_id = generate_task_id()

    try:
        logger.info(f"创建完整工作流任务: {task_id}")

        # 创建任务记录
        workflow_tasks[task_id] = WorkflowTaskModel(
            task_id=task_id,
            status="pending",
            progress=0,
            current_step="初始化",
            steps_completed=[],
            result=None,
            error=None,
            created_at=datetime.now().isoformat(),
            completed_at=None
        )

        # 通知任务创建
        await notify_workflow_progress(task_id, 0, "created", "工作流任务已创建")

        # 后台执行工作流
        background_tasks.add_task(
            execute_full_workflow,
            task_id,
            task_data,
            background_tasks
        )

        return WorkflowResponseModel(
            success=True,
            message=f"✅ 完整工作流已启动，任务ID: {task_id}",
            task_id=task_id
        )

    except Exception as e:
        logger.error(f"创建工作流任务失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/tasks/{task_id}")
async def get_workflow_task(task_id: str):
    """
    获取工作流任务状态

    Args:
        task_id: 任务ID

    Returns:
        任务状态
    """
    if task_id not in workflow_tasks:
        raise HTTPException(status_code=404, detail="任务不存在")

    return workflow_tasks[task_id]


@router.get("/tasks")
async def list_all_workflow_tasks():
    """
    获取所有工作流任务

    Returns:
        任务列表
    """
    return {
        "tasks": list(workflow_tasks.values()),
        "total": len(workflow_tasks)
    }


@router.delete("/tasks/{task_id}")
async def delete_workflow_task(task_id: str):
    """
    删除工作流任务

    Args:
        task_id: 任务ID

    Returns:
        删除结果
    """
    if task_id not in workflow_tasks:
        raise HTTPException(status_code=404, detail="任务不存在")

    del workflow_tasks[task_id]

    return {
        "success": True,
        "message": f"✅ 任务已删除: {task_id}"
    }


@router.websocket("/ws/workflow")
async def workflow_websocket(websocket: WebSocket):
    """
    WebSocket端点 - 实时推送工作流进度

    Args:
        websocket: WebSocket连接
    """
    await websocket_manager.connect(websocket, "workflow")
    logger.info("工作流WebSocket连接已建立")

    try:
        while True:
            await asyncio.sleep(1)
    except Exception as e:
        logger.error(f"WebSocket错误: {e}")
    finally:
        websocket_manager.disconnect(websocket, "workflow")
