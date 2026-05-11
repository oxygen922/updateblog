"""
FastAPI应用主文件 - GitHub文章自动更新系统Web服务
"""
import asyncio
from pathlib import Path
from contextlib import asynccontextmanager
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.middleware.cors import CORSMiddleware
from uuid import uuid4

from .api.routes import router
from .api.task_hierarchy_api import router as task_hierarchy_router
from .api.smart_collection_api import router as smart_collection_router
from .api.full_workflow_api import router as full_workflow_router
from .utils.logger import get_logger
from .utils.config import config
from .tasks.task_manager import task_manager
from .scheduler.scheduler import scheduler
from .repository.manager import repository_manager
from src.websocket_manager import websocket_manager

logger = get_logger()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    logger.info("🚀 GitHub文章自动更新系统启动中...")

    # 确保必要目录存在
    config.ensure_directories()

    # 启动任务管理器
    await task_manager.start()

    # 启动仓库管理器
    await repository_manager.start()

    # 启动调度器（如果启用）
    if config.scheduler.enabled:
        await scheduler.start()
        logger.success("🕒 定时调度器已启动")

    logger.info("✅ 系统启动完成")
    yield

    # 清理
    logger.info("🛑 系统关闭中...")
    await task_manager.stop()
    await repository_manager.stop()

    if config.scheduler.enabled:
        await scheduler.stop()

    logger.info("✅ 系统已关闭")


# 创建FastAPI应用
app = FastAPI(
    title="GitHub文章自动更新系统",
    description="从GitHub仓库自动读取配置，采集并改写文章，然后推送回仓库",
    version="1.0.0",
    lifespan=lifespan
)

# CORS配置
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 挂载API路由
app.include_router(router, prefix="/api")
app.include_router(task_hierarchy_router, prefix="/api/hierarchy", tags=["hierarchy"])
app.include_router(smart_collection_router, prefix="/api/collection", tags=["collection"])
app.include_router(full_workflow_router, prefix="/api/workflow", tags=["workflow"])

# 挂载静态文件目录
static_dir = Path(__file__).parent.parent / "static"
app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")


@app.get("/", response_class=HTMLResponse)
async def root():
    """主页"""
    index_file = static_dir / "index.html"
    if index_file.exists():
        return HTMLResponse(content=index_file.read_text(encoding='utf-8'))
    return HTMLResponse(content="<h1>GitHub文章自动更新系统</h1><p>请先配置系统</p>")


@app.get("/index.html", response_class=HTMLResponse)
async def index_page_redirect():
    """主页（兼容带.html的访问）"""
    return RedirectResponse(url="/", status_code=301)


@app.get("/repositories", response_class=HTMLResponse)
async def repositories_page():
    """仓库管理页面"""
    page_file = static_dir / "repositories.html"
    if page_file.exists():
        return HTMLResponse(content=page_file.read_text(encoding='utf-8'))
    return HTMLResponse(content="页面不存在", status_code=404)


@app.get("/repositories.html", response_class=HTMLResponse)
async def repositories_page_redirect():
    """仓库管理页面（兼容带.html的访问）"""
    return RedirectResponse(url="/repositories", status_code=301)


@app.get("/tasks", response_class=HTMLResponse)
async def tasks_page():
    """任务管理页面"""
    page_file = static_dir / "tasks.html"
    if page_file.exists():
        return HTMLResponse(content=page_file.read_text(encoding='utf-8'))
    return HTMLResponse(content="页面不存在", status_code=404)


@app.get("/tasks.html", response_class=HTMLResponse)
async def tasks_page_redirect():
    """任务管理页面（兼容带.html的访问）"""
    return RedirectResponse(url="/tasks", status_code=301)


@app.get("/settings", response_class=HTMLResponse)
async def settings_page():
    """设置页面"""
    page_file = static_dir / "settings.html"
    if page_file.exists():
        return HTMLResponse(content=page_file.read_text(encoding='utf-8'))
    return HTMLResponse(content="页面不存在", status_code=404)


@app.get("/settings.html", response_class=HTMLResponse)
async def settings_page_redirect():
    """设置页面（兼容带.html的访问）"""
    return RedirectResponse(url="/settings", status_code=301)


@app.get("/progress", response_class=HTMLResponse)
async def progress_page():
    """进度监控页面"""
    page_file = static_dir / "progress.html"
    if page_file.exists():
        return HTMLResponse(content=page_file.read_text(encoding='utf-8'))
    return HTMLResponse(content="页面不存在", status_code=404)


@app.get("/simple_test.html", response_class=HTMLResponse)
async def simple_test_page():
    """简化测试页面"""
    page_file = static_dir / "simple_test.html"
    if page_file.exists():
        return HTMLResponse(content=page_file.read_text(encoding='utf-8'))
    return HTMLResponse(content="页面不存在", status_code=404)

@app.get("/smart_collection", response_class=HTMLResponse)
async def smart_collection_page():
    """智能采集页面"""
    page_file = static_dir / "smart_collection.html"
    if page_file.exists():
        return HTMLResponse(content=page_file.read_text(encoding='utf-8'))
    return HTMLResponse(content="页面不存在", status_code=404)

@app.get("/smart_collection.html", response_class=HTMLResponse)
async def smart_collection_page_redirect():
    """智能采集页面（兼容带.html的访问）"""
    return RedirectResponse(url="/smart_collection", status_code=301)


@app.get("/complete_test.html", response_class=HTMLResponse)
async def complete_test_page():
    """完整功能测试页面"""
    page_file = static_dir / "complete_test.html"
    if page_file.exists():
        return HTMLResponse(content=page_file.read_text(encoding='utf-8'))
    return HTMLResponse(content="页面不存在", status_code=404)


@app.get("/task_test.html", response_class=HTMLResponse)
async def task_test_page():
    """任务数据测试页面"""
    page_file = static_dir / "task_test.html"
    if page_file.exists():
        return HTMLResponse(content=page_file.read_text(encoding='utf-8'))
    return HTMLResponse(content="页面不存在", status_code=404)


@app.get("/full_workflow", response_class=HTMLResponse)
async def full_workflow_page():
    """完整工作流页面"""
    page_file = static_dir / "full_workflow.html"
    if page_file.exists():
        return HTMLResponse(content=page_file.read_text(encoding='utf-8'))
    return HTMLResponse(content="页面不存在", status_code=404)


@app.get("/execution_history", response_class=HTMLResponse)
async def execution_history_page():
    """执行历史页面"""
    page_file = static_dir / "execution_history.html"
    if page_file.exists():
        return HTMLResponse(content=page_file.read_text(encoding='utf-8'))
    return HTMLResponse(content="页面不存在", status_code=404)


@app.get("/health")
async def health_check():
    """健康检查接口"""
    return {
        "status": "healthy",
        "tasks_running": len(task_manager.get_running_tasks()),
        "tasks_completed": len(task_manager.get_completed_tasks())
    }


@app.websocket("/ws/{task_id}")
async def websocket_endpoint(websocket: WebSocket, task_id: str):
    """
    WebSocket端点 - 实时推送任务状态

    Args:
        websocket: WebSocket连接
        task_id: 任务ID
    """
    await websocket_manager.connect(websocket, task_id)
    logger.info(f"WebSocket连接已建立: {task_id}")

    try:
        # 保持连接活跃，等待消息推送
        while True:
            await asyncio.sleep(1)

    except WebSocketDisconnect:
        logger.info(f"WebSocket连接断开: {task_id}")
    except Exception as e:
        logger.error(f"WebSocket错误: {e}")
    finally:
        websocket_manager.disconnect(websocket, task_id)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "src.app:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info"
    )
