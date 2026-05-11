"""
新的任务管理API - 按照用户需求设计
"""
from fastapi import APIRouter, HTTPException
from typing import List, Optional

from ..task_hierarchy_manager import task_hierarchy_manager
from ..task_models import RepositoryStatus, ExecutionStatus
from ..utils.logger import get_logger
from ..rss.rss_source_tracker import rss_source_tracker

logger = get_logger()
router = APIRouter()


@router.get("/repositories")
async def get_repositories_with_task_status():
    """
    获取所有仓库及其任务状态

    返回仓库列表，每个仓库包含：
    - status: enabled(已启动)/paused(已暂停)
    - frequency: 采集频率
    - last_execution_time: 最后执行时间
    - total_executions: 总执行次数
    - total_articles: 总采集文章数
    """
    try:
        from ..repository.manager import repository_manager
        repos = repository_manager.list_repositories()

        # 为每个仓库添加任务状态
        repositories_with_status = []
        for repo_data in repos:
            repo_id = repo_data['repo_id']
            task_status = task_hierarchy_manager.get_repository_task_status(repo_id)

            repositories_with_status.append({
                **repo_data,
                'task_status': task_status.to_dict()
            })

        return {"repositories": repositories_with_status}

    except Exception as e:
        logger.error(f"获取仓库列表失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/repositories/{owner}/{name}/enable")
async def enable_scheduled_task(owner: str, name: str):
    """
    启用定时任务

    只有暂停状态的仓库可以启动定时任务
    """
    repo = f"{owner}/{name}"

    try:
        # 检查当前状态
        task_status = task_hierarchy_manager.get_repository_task_status(repo)

        if task_status.status == RepositoryStatus.ENABLED:
            raise HTTPException(status_code=400, detail="定时任务已经在运行中")

        # 启用定时任务
        success = task_hierarchy_manager.enable_scheduled_task(repo)
        if not success:
            raise HTTPException(status_code=404, detail="仓库不存在")

        # 获取更新后的状态
        new_status = task_hierarchy_manager.get_repository_task_status(repo)

        return {
            "success": True,
            "message": f"✅ 已启动定时任务",
            "new_status": new_status.to_dict()
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"启动定时任务失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/repositories/{owner}/{name}/pause")
async def pause_scheduled_task(owner: str, name: str):
    """
    暂停定时任务

    只有启动状态的仓库可以暂停定时任务
    """
    repo = f"{owner}/{name}"

    try:
        # 检查当前状态
        task_status = task_hierarchy_manager.get_repository_task_status(repo)

        if task_status.status == RepositoryStatus.PAUSED:
            raise HTTPException(status_code=400, detail="定时任务已经是暂停状态")

        # 暂停定时任务
        success = task_hierarchy_manager.pause_scheduled_task(repo)
        if not success:
            raise HTTPException(status_code=404, detail="仓库不存在")

        # 获取更新后的状态
        new_status = task_hierarchy_manager.get_repository_task_status(repo)

        return {
            "success": True,
            "message": f"⏸️ 已暂停定时任务",
            "new_status": new_status.to_dict()
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"暂停定时任务失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/repositories/{owner}/{name}/manual-run")
async def manual_run_workflow(owner: str, name: str, articles_per_category: int = 5):
    """
    手动执行采集工作流

    只有暂停状态的仓库可以手动触发
    """
    repo = f"{owner}/{name}"

    try:
        # 检查当前状态
        task_status = task_hierarchy_manager.get_repository_task_status(repo)

        if task_status.status == RepositoryStatus.ENABLED:
            raise HTTPException(status_code=400, detail="定时任务正在运行中，请先暂停再手动执行")

        # 创建执行记录
        scheduled_task_id = f"scheduled-{repo.replace('/', '-')}"
        execution_record = task_hierarchy_manager.create_execution_record(repo, scheduled_task_id)

        # 在后台执行工作流
        from .routes import run_auto_workflow_background

        import asyncio
        from ..utils.config import config

        # 获取仓库配置
        from ..repository.manager import repository_manager
        repository = repository_manager.get_repository(repo)
        if not repository:
            raise HTTPException(status_code=404, detail="仓库不存在")

        repo_dict = repository.to_dict()
        github_config = repo_dict['github_config']
        r2_config = repo_dict.get('r2_config', {})

        # 创建后台任务（注意：这里使用简单的后台执行，不使用BackgroundTasks）
        import threading
        thread = threading.Thread(
            target=run_workflow_in_thread,
            args=(execution_record.id, execution_record.task_id, repo, github_config, r2_config, articles_per_category)
        )
        thread.daemon = True
        thread.start()

        return {
            "success": True,
            "task_id": execution_record.task_id,
            "execution_record_id": execution_record.id,
            "message": f"✅ 手动采集已启动",
            "repo": repo,
            "articles_per_category": articles_per_category
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"手动执行失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


def run_workflow_in_thread(execution_record_id: str, task_id: str, repo: str, github_config: dict, r2_config: dict, articles_per_category: int):
    """在线程中运行工作流（避免事件循环问题）"""
    try:
        from ..automation.auto_workflow import AutoWorkflowManager
        from ..api.logs import WorkflowLogger
        from ..utils.config import config

        # 创建工作流日志记录器
        workflow_logger = WorkflowLogger(task_id)

        # 更新执行记录为运行中
        task_hierarchy_manager.update_execution_record(
            execution_record_id,  # 使用执行记录ID
            status=ExecutionStatus.RUNNING,
            message="正在执行工作流...",
            progress=10
        )

        workflow_logger.info(f"🚀 开始手动采集工作流: {repo}")

        # 创建工作流管理器（传递R2配置）
        workflow = AutoWorkflowManager(
            github_token=github_config.get('token', ''),
            github_repo=repo,
            github_email=github_config.get('email', ''),
            workflow_logger=workflow_logger,
            r2_config=r2_config if r2_config else None
        )

        # 执行工作流（使用智能采集V3）
        result = workflow.run_daily_workflow(
            articles_per_category=articles_per_category,
            target_audience=config.deepseek.target_audience,
            use_smart_collection=True,  # 使用智能采集V3（XAI + Bright Data + AI改写）
            use_ai_keywords=True  # 使用AI生成2026年时效性关键词
        )

        # 更新执行记录
        if result["success"]:
            task_hierarchy_manager.update_execution_record(
                execution_record_id,
                status=ExecutionStatus.COMPLETED,
                message=f"✅ 手动采集完成",
                progress=100,
                articles_collected=result.get('stats', {}).get('articles_collected', 0),
                articles_processed=result.get('stats', {}).get('articles_rewritten', 0),
                articles_pushed=result.get('stats', {}).get('github_pushed', 0)
            )

            # 更新定时任务的总文章数
            task_hierarchy_manager.scheduled_tasks[
                f"scheduled-{repo.replace('/', '-')}"
            ].total_articles_collected += result.get('stats', {}).get('github_pushed', 0)

            # 安全打印日志（防止emoji编码错误）
            try:
                workflow_logger.success(f"🎉 手动采集完成！推送了 {result.get('pushed_count', 0)} 篇文章")
            except (UnicodeEncodeError, UnicodeDecodeError):
                workflow_logger.success(f"手动采集完成！推送了 {result.get('pushed_count', 0)} 篇文章")
        else:
            task_hierarchy_manager.update_execution_record(
                execution_record_id,
                status=ExecutionStatus.FAILED,
                message=f"❌ 手动采集失败: {result.get('message', 'Unknown error')}",
                error=result.get('message')
            )
            # 安全打印日志
            try:
                workflow_logger.error(f"❌ 手动采集失败: {result.get('message')}")
            except (UnicodeEncodeError, UnicodeDecodeError):
                workflow_logger.error(f"手动采集失败: {result.get('message')}")

    except Exception as e:
        import traceback
        error_trace = traceback.format_exc()

        # 更新执行记录为失败
        task_hierarchy_manager.update_execution_record(
            execution_record_id,
            status=ExecutionStatus.FAILED,
            message=f"❌ 执行异常: {str(e)}",
            error=str(e)
        )

        logger.error(f"手动工作流执行失败: {e}\n{error_trace}")


@router.get("/execution-records/{owner}/{name}")
async def get_execution_records(owner: str, name: str, limit: int = 20):
    """
    获取仓库的执行记录列表

    显示该仓库的所有执行历史，包括：
    - 执行时间
    - 状态
    - 采集文章数
    - 处理文章数
    - 推送文章数
    """
    repo = f"{owner}/{name}"

    try:
        records = task_hierarchy_manager.get_execution_records(repo, limit)
        return {
            "repository": repo,
            "records": [record.to_dict() for record in records],
            "total": len(records)
        }

    except Exception as e:
        logger.error(f"获取执行记录失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/execution-records")
async def clear_execution_records(repository: Optional[str] = None):
    """
    清理执行记录

    Args:
        repository: 可选，指定清理哪个仓库的记录。如果不提供，清理所有记录
    """
    try:
        count = task_hierarchy_manager.clear_execution_records(repository)

        return {
            "success": True,
            "message": f"已清理 {count} 条执行记录",
            "cleared_count": count
        }

    except Exception as e:
        logger.error(f"清理执行记录失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/execution-records")
async def get_all_execution_records(limit: int = 50):
    """
    获取所有执行记录（全局任务列表）

    显示所有仓库的执行历史
    """
    try:
        records = task_hierarchy_manager.get_all_execution_records(limit)
        return {
            "records": [record.to_dict() for record in records],
            "total": len(records)
        }

    except Exception as e:
        logger.error(f"获取执行记录失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/execution-records/{record_id}")
async def get_execution_record_detail(record_id: str):
    """
    获取执行记录的详细信息
    """
    try:
        if record_id not in task_hierarchy_manager.execution_records:
            raise HTTPException(status_code=404, detail="执行记录不存在")

        record = task_hierarchy_manager.execution_records[record_id]
        return record.to_dict()

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"获取执行记录详情失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/rss-sources/{owner}/{name}")
async def get_rss_source_stats(owner: str, name: str):
    """
    获取仓库的RSS源状态统计

    返回：
    - total: 总源数
    - available: 可用源数
    - unavailable: 不可用源数
    - timeout: 超时源数
    - unknown: 未知源数
    - sources: 每个源的详细信息
    """
    repo = f"{owner}/{name}"

    try:
        stats = rss_source_tracker.get_repository_stats(repo)
        return {
            "repository": repo,
            **stats
        }

    except Exception as e:
        logger.error(f"获取RSS源统计失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/rss-sources/{owner}/{name}")
async def clear_rss_source_history(owner: str, name: str):
    """
    清理仓库的RSS源历史记录

    这会重置所有RSS源的状态，重新开始测试
    """
    repo = f"{owner}/{name}"

    try:
        # 删除仓库的RSS源记录
        if repo in rss_source_tracker.sources:
            del rss_source_tracker.sources[repo]
            rss_source_tracker._save()

        return {
            "success": True,
            "message": f"已清理 {repo} 的RSS源历史记录"
        }

    except Exception as e:
        logger.error(f"清理RSS源历史失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))
