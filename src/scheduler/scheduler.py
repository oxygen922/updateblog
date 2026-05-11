"""
定时任务调度器 - 实现持续自动采集
"""
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from datetime import datetime
from typing import Dict, Any, Optional, List
import json

from ..utils.logger import get_logger
from ..utils.config import config
from ..tasks.task_manager import task_manager
from ..github.client import GitHubClient
from ..ai.article_finder import ArticleFinderAI
from ..repository.manager import repository_manager

logger = get_logger()


class AutoScheduler:
    """自动调度器 - 管理所有定时采集任务"""

    def __init__(self):
        """初始化调度器"""
        self.scheduler = AsyncIOScheduler()
        self.article_source_pools = {}  # 文章源池 {repo: {category_id: [sources]}}
        self.collected_urls = {}  # 已采集的URL记录 {repo: set()}

        logger.info("自动调度器初始化完成")

    async def start(self):
        """启动调度器"""
        if not self.scheduler.running:
            self.scheduler.start()
            logger.success("🕒 自动调度器已启动")

    async def stop(self):
        """停止调度器"""
        if self.scheduler.running:
            self.scheduler.shutdown()
            logger.info("自动调度器已停止")

    def remove_repository_jobs(self, repo: str):
        """
        移除仓库的所有定时任务

        Args:
            repo: 仓库名称
        """
        try:
            # 移除所有相关任务
            job_patterns = [
                f"initial_discovery_{repo}",
                f"daily_collection_{repo}",
                f"half_daily_collection_{repo}",
                f"quarter_daily_collection_{repo}",
                f"hourly_collection_{repo}"
            ]

            for pattern in job_patterns:
                # 查找匹配的任务
                jobs = self.scheduler.get_jobs()
                for job in jobs:
                    if job.id.startswith(pattern):
                        self.scheduler.remove_job(job.id)
                        logger.info(f"✅ 已移除任务: {job.id}")

            # 清理文章源池和已采集URL记录
            if repo in self.article_source_pools:
                del self.article_source_pools[repo]
            if repo in self.collected_urls:
                del self.collected_urls[repo]

            logger.success(f"✅ 已移除 {repo} 的所有定时任务")

        except Exception as e:
            logger.error(f"❌ 移除任务失败: {e}")

    def register_repository(self, repo: str):
        """
        为仓库注册定时采集任务

        Args:
            repo: 仓库名称
        """
        repository = repository_manager.get_repository(repo)
        if not repository:
            logger.error(f"❌ 仓库不存在: {repo}")
            return

        # 初始化文章源池
        if repo not in self.article_source_pools:
            self.article_source_pools[repo] = {}
        if repo not in self.collected_urls:
            self.collected_urls[repo] = set()

        logger.info(f"✅ 已注册仓库定时任务: {repo}, 频率: {repository.frequency}")

        # 立即执行一次AI推荐文章源
        self.scheduler.add_job(
            self._initial_source_discovery,
            args=[repo],
            id=f"initial_discovery_{repo}",
            replace_existing=True
        )

        # 根据频率创建定时任务
        self._setup_frequency_jobs(repo, repository.frequency)

        logger.success(f"📅 已为 {repo} 创建定时采集任务（频率: {repository.frequency}）")

    async def _initial_source_discovery(self, repo: str):
        """
        初始文章源发现 - 使用AI为每个分类推荐文章源

        Args:
            repo: 仓库名称
        """
        logger.info(f"🔍 开始为 {repo} 进行AI文章源发现...")

        try:
            config_data = self.user_configs[repo]['github_config']

            # 创建GitHub客户端
            gh_client = GitHubClient(
                token=config_data['token'],
                repo_name=repo,
                email=config_data['email'],
                branch=None  # 自动获取
            )

            # 读取网站配置
            from ..github.config_reader import ConfigReader
            reader = ConfigReader(gh_client)
            site_config = reader.read_site_config()

            if not site_config:
                logger.error(f"❌ 无法读取 {repo} 的网站配置")
                return

            # 使用AI推荐文章源
            ai_finder = ArticleFinderAI()
            recommendations = ai_finder.analyze_site_categories(
                site_name=site_config.name,
                site_description=site_config.description,
                categories=site_config.categories
            )

            # 保存推荐的文章源到源池
            for category_id, rec_data in recommendations.items():
                sources = rec_data.get('recommendations', [])
                if sources:
                    if category_id not in self.article_source_pools[repo]:
                        self.article_source_pools[repo][category_id] = []

                    self.article_source_pools[repo][category_id].extend(sources)

            logger.success(f"✅ AI源发现完成: {repo}, 共 {len(recommendations)} 个分类")

        except Exception as e:
            logger.error(f"❌ AI源发现失败: {e}")

    def _setup_frequency_jobs(self, repo: str, frequency: str):
        """
        根据采集频率设置定时任务

        Args:
            repo: 仓库名称
            frequency: 采集频率
        """
        # 移除旧任务
        job_ids_to_remove = [
            f"daily_collection_{repo}",
            f"half_daily_collection_{repo}",
            f"quarter_daily_collection_{repo}",
            f"hourly_collection_{repo}"
        ]
        for job_id in job_ids_to_remove:
            try:
                self.scheduler.remove_job(job_id)
            except:
                pass

        # 手动模式：不创建定时任务
        if frequency == "manual":
            logger.info(f"📝 {repo} 使用手动模式，不创建定时任务")
            return

        # 高频模式：每6小时（每日4次，每次15篇 = 60篇/天）
        if frequency == "high":
            for hour in [0, 6, 12, 18]:
                self.scheduler.add_job(
                    self._scheduled_collection,
                    trigger=CronTrigger(hour=hour, minute=0),
                    args=[repo, 15],
                    id=f"quarter_daily_collection_{repo}_{hour}",
                    replace_existing=True
                )
            logger.info(f"🔥 {repo} 高频模式：每6小时采集15篇")

        # 中频模式：每12小时（每日2次，每次15篇 = 30篇/天）
        elif frequency == "medium":
            for hour in [2, 14]:
                self.scheduler.add_job(
                    self._scheduled_collection,
                    trigger=CronTrigger(hour=hour, minute=0),
                    args=[repo, 15],
                    id=f"half_daily_collection_{repo}_{hour}",
                    replace_existing=True
                )
            logger.info(f"⚡ {repo} 中频模式：每12小时采集15篇")

        # 低频模式：每天一次（每日1次，15篇/天）
        else:  # low
            schedule_time = config.scheduler.daily_time or "02:00"
            hour, minute = map(int, schedule_time.split(':'))
            self.scheduler.add_job(
                self._scheduled_collection,
                trigger=CronTrigger(hour=hour, minute=minute),
                args=[repo, 15],
                id=f"daily_collection_{repo}",
                replace_existing=True
            )
            logger.info(f"🌱 {repo} 低频模式：每天{schedule_time}采集15篇")

    def _check_and_downgrade_frequency(self, repo: str):
        """
        检查并自动降频 - 当采集总数达到2000篇后降低频率

        Args:
            repo: 仓库名称
        """
        repository = repository_manager.get_repository(repo)
        if not repository:
            return

        total_collected = repository.stats.get('total_collected', 0)
        current_frequency = repository.frequency
        already_downgraded = repository.frequency_downgraded

        # 如果已经降频，不再重复降频
        if already_downgraded:
            return

        # 达到2000篇且当前不是低频模式时，自动降频
        if total_collected >= 2000 and current_frequency != 'low':
            logger.warning(f"⚠️ {repo} 已采集 {total_collected} 篇文章，自动降频到低频模式")

            # 更新仓库配置
            repository_manager.update_repository_frequency(repo, 'low')
            repository.frequency_downgraded = True

            # 重新设置定时任务
            self._setup_frequency_jobs(repo, 'low')

            logger.success(f"✅ {repo} 已降频到低频模式")

    async def _scheduled_collection(self, repo: str, articles_per_category: int):
        """
        定时采集任务 - 通用采集函数

        Args:
            repo: 仓库名称
            articles_per_category: 每个分类采集的文章数
        """
        logger.info(f"🚀 开始定时采集任务: {repo}, 每分类 {articles_per_category} 篇")

        try:
            # 获取仓库配置
            repository = repository_manager.get_repository(repo)
            if not repository:
                logger.error(f"❌ 仓库不存在: {repo}")
                return

            # 检查是否需要降频
            self._check_and_downgrade_frequency(repo)

            config_data = repository.github_config

            # 创建GitHub客户端
            gh_client = GitHubClient(
                token=config_data['token'],
                repo_name=repo,
                email=config_data['email'],
                branch=None
            )

            # 读取网站配置
            from ..github.config_reader import ConfigReader
            reader = ConfigReader(gh_client)
            site_config = reader.read_site_config()

            if not site_config:
                logger.error(f"❌ 无法读取 {repo} 的网站配置")
                return

            # 为每个分类生成采集任务
            total_articles = 0
            category_count = len(site_config.categories)

            # 计算每个分类应该采集多少篇（总数除以分类数）
            articles_per_cat = max(1, articles_per_category // category_count) if category_count > 0 else articles_per_category

            for category in site_config.categories:
                category_id = category['id']

                # 从源池获取文章源
                sources = self.article_source_pools[repo].get(category_id, [])

                if not sources:
                    logger.warning(f"⚠️ 分类 {category_id} 没有可用的文章源，跳过")
                    continue

                # 生成采集URL（智能轮换源）
                urls = self._generate_collection_urls(
                    repo=repo,
                    category_id=category_id,
                    sources=sources,
                    count=articles_per_cat
                )

                if not urls:
                    logger.warning(f"⚠️ 分类 {category_id} 没有生成有效的URL")
                    continue

                # 创建采集任务（使用批量推送模式）
                task_id = task_manager.create_task(
                    github_config=config_data,
                    article_sources=[{
                        'category_id': category_id,
                        'urls': urls
                    }],
                    max_articles_per_category=articles_per_cat,
                    target_year=2026,
                    auto_mode=True,  # 标记为自动模式
                    batch_push=True  # 启用批量推送
                )

                total_articles += len(urls)
                logger.info(f"✅ 为分类 {category_id} 创建采集任务，共 {len(urls)} 篇文章")

            # 更新仓库统计
            repository_manager.update_repository_stats(repo, {
                'last_collection': datetime.now().isoformat(),
                'total_collected': repository.stats.get('total_collected', 0) + total_articles,
                'total_tasks': repository.stats.get('total_tasks', 0) + 1
            })

            logger.success(f"🎉 定时采集任务创建完成: {repo}, 共 {total_articles} 篇文章")

        except Exception as e:
            logger.error(f"❌ 定时采集失败: {e}")
            # 更新仓库状态为错误
            repository_manager.update_repository_status(repo, "error")

    async def _daily_collection(self, repo: str):
        """每日采集（兼容旧版）"""
        await self._scheduled_collection(repo, 15)

    async def _hourly_collection(self, repo: str):
        """每小时小批量采集（兼容旧版）"""
        await self._scheduled_collection(repo, 3)

    def _generate_collection_urls(
        self,
        repo: str,
        category_id: str,
        sources: list,
        count: int
    ) -> list:
        """
        智能生成采集URL - 轮换源并避免重复

        Args:
            repo: 仓库名称
            category_id: 分类ID
            sources: 文章源列表
            count: 需要的URL数量

        Returns:
            URL列表
        """
        urls = []
        collected = self.collected_urls[repo]

        # 轮换使用所有源
        source_idx = 0
        attempts = 0
        max_attempts = count * 3  # 最多尝试3倍数量

        while len(urls) < count and attempts < max_attempts:
            source = sources[source_idx % len(sources)]
            source_idx += 1
            attempts += 1

            # 生成URL（这里简化处理，实际应该从源网站爬取或使用RSS）
            url = f"{source['url_pattern']}article-{attempts}"

            # 避免重复
            if url not in collected:
                urls.append(url)
                collected.add(url)

        logger.info(f"📎 为 {category_id} 生成了 {len(urls)} 个URL（尝试了 {attempts} 次）")
        return urls

    def get_scheduler_status(self) -> Dict[str, Any]:
        """
        获取调度器状态

        Returns:
            调度器状态信息
        """
        jobs = self.scheduler.get_jobs()

        return {
            "running": self.scheduler.running,
            "total_jobs": len(jobs),
            "registered_repos": list(repository_manager.list_repositories()),
            "jobs": [
                {
                    "id": job.id,
                    "name": job.name,
                    "next_run": job.next_run_time.isoformat() if job.next_run_time else None
                }
                for job in jobs
            ]
        }


# 全局调度器实例
scheduler = AutoScheduler()
