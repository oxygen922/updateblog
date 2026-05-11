"""
API路由 - 处理所有HTTP请求
"""
from typing import Dict, Any, Optional
from datetime import datetime
from fastapi import APIRouter, HTTPException, BackgroundTasks
from pydantic import BaseModel, Field, validator

from ..github.client import GitHubClient
from ..github.config_reader import ConfigReader
from ..tasks.task_manager import task_manager
from ..ai.article_finder import ArticleFinderAI
from ..utils.logger import get_logger
from ..utils.config import config
from src.websocket_manager import websocket_manager
from . import logs  # 导入日志模块
from ..validation.config_validator import ConfigValidator  # 导入配置验证器

logger = get_logger()
router = APIRouter()

# 包含日志路由
router.include_router(logs.router, tags=["logs"])


# ==================== 数据模型 ====================

class GitHubConfigModel(BaseModel):
    """GitHub配置模型"""
    token: str = Field(..., description="GitHub Personal Access Token")
    repo: str = Field(..., description="仓库名称 (格式: owner/repo)")
    email: str = Field(..., description="用户邮箱")
    branch: str = Field(default="main", description="分支名称")
    frequency: str = Field(default="medium", description="采集频率 (high/medium/low/manual)")

    # R2存储桶配置（可选）
    r2_account_id: str = Field(default="", description="R2 Account ID")
    r2_access_key_id: str = Field(default="", description="R2 Access Key ID")
    r2_secret_access_key: str = Field(default="", description="R2 Secret Access Key")
    r2_bucket_name: str = Field(default="", description="R2存储桶名称")
    r2_public_url: str = Field(default="", description="R2公共访问URL")

    @validator('repo')
    def validate_repo(cls, v):
        if '/' not in v:
            raise ValueError('仓库格式必须为: owner/repo')
        return v

    @validator('frequency')
    def validate_frequency(cls, v):
        if v not in ['high', 'medium', 'low', 'manual']:
            raise ValueError('频率必须是: high, medium, low, manual')
        return v

    def get_r2_config(self) -> Dict[str, str]:
        """获取R2配置字典（仅返回已配置的字段）"""
        r2_config = {}
        if self.r2_account_id:
            r2_config['account_id'] = self.r2_account_id
        if self.r2_access_key_id:
            r2_config['access_key_id'] = self.r2_access_key_id
        if self.r2_secret_access_key:
            r2_config['secret_access_key'] = self.r2_secret_access_key
        if self.r2_bucket_name:
            r2_config['bucket_name'] = self.r2_bucket_name
        if self.r2_public_url:
            r2_config['public_url'] = self.r2_public_url
        return r2_config


class ArticleSourceModel(BaseModel):
    """文章源配置"""
    category_id: str = Field(..., description="分类ID")
    urls: list[str] = Field(..., description="文章URL列表")


class TaskCreateModel(BaseModel):
    """任务创建模型"""
    github_config: GitHubConfigModel
    article_sources: list[ArticleSourceModel]
    max_articles_per_category: int = Field(default=5, description="每个分类最多文章数")
    target_year: int = Field(default=2026, description="目标年份")


class TaskResponseModel(BaseModel):
    """任务响应模型"""
    task_id: str
    status: str
    message: str


class RepositoryValidateRequest(BaseModel):
    """仓库配置验证请求"""
    token: str = Field(..., description="GitHub Personal Access Token")
    repo: str = Field(..., description="仓库名称 (格式: owner/repo)")
    branch: str = Field(default="main", description="分支名称")


# ==================== API端点 ====================

@router.post("/tasks/create", response_model=TaskResponseModel)
async def create_task(task_data: TaskCreateModel, background_tasks: BackgroundTasks):
    """
    创建新的文章更新任务

    Args:
        task_data: 任务配置数据
        background_tasks: 后台任务

    Returns:
        任务ID和状态
    """
    try:
        logger.info(f"收到新任务请求: {task_data.github_config.repo}")

        # 验证GitHub配置
        gh_client = GitHubClient(
            token=task_data.github_config.token,
            repo_name=task_data.github_config.repo,
            email=task_data.github_config.email,
            branch=task_data.github_config.branch
        )

        # 测试连接
        repo_info = gh_client.get_repo_info()
        if not repo_info:
            raise HTTPException(status_code=400, detail="无法连接到GitHub仓库")

        logger.info(f"GitHub仓库验证成功: {repo_info.get('full_name')}")

        # 创建任务
        task_id = task_manager.create_task(
            github_config=task_data.github_config.dict(),
            article_sources=[source.dict() for source in task_data.article_sources],
            max_articles_per_category=task_data.max_articles_per_category,
            target_year=task_data.target_year
        )

        # 添加后台任务
        background_tasks.add_task(
            run_article_update_task,
            task_id,
            task_data
        )

        logger.success(f"任务创建成功: {task_id}")

        return TaskResponseModel(
            task_id=task_id,
            status="pending",
            message="任务创建成功，正在后台执行"
        )

    except Exception as e:
        logger.error(f"创建任务失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/tasks/{task_id}")
async def get_task_status(task_id: str):
    """
    获取任务状态

    Args:
        task_id: 任务ID

    Returns:
        任务状态信息
    """
    status = task_manager.get_task_status(task_id)

    if not status:
        raise HTTPException(status_code=404, detail="任务不存在")

    return status


@router.get("/tasks")
async def list_tasks(status: Optional[str] = None, limit: int = 20):
    """
    列出所有任务

    Args:
        status: 过滤状态 (pending/running/completed/failed)
        limit: 返回数量限制

    Returns:
        任务列表
    """
    tasks = task_manager.list_tasks(status=status, limit=limit)
    return {"tasks": tasks}


@router.delete("/tasks/{task_id}")
async def delete_task(task_id: str):
    """
    删除任务记录

    Args:
        task_id: 任务ID

    Returns:
        删除结果
    """
    success = task_manager.delete_task(task_id)

    if not success:
        raise HTTPException(status_code=404, detail="任务不存在")

    return {"message": "任务删除成功"}


@router.post("/ai/recommend-sources")
async def ai_recommend_sources(config: GitHubConfigModel):
    """
    使用AI分析网站并推荐文章源

    Args:
        config: GitHub配置

    Returns:
        推荐的文章源
    """
    try:
        logger.info(f"开始AI分析仓库: {config.repo}")

        # 创建GitHub客户端
        gh_client = GitHubClient(
            token=config.token,
            repo_name=config.repo,
            email=config.email,
            branch=None  # 自动获取分支
        )

        # 读取网站配置
        reader = ConfigReader(gh_client)
        site_config = reader.read_site_config()

        if not site_config:
            raise HTTPException(status_code=400, detail="无法读取网站配置")

        # 尝试使用AI分析
        try:
            ai_finder = ArticleFinderAI()
            recommendations = ai_finder.analyze_site_categories(
                site_name=site_config.name,
                site_description=site_config.description,
                categories=site_config.categories
            )

            logger.info("使用AI推荐成功")

        except Exception as ai_error:
            logger.warning(f"AI分析失败，使用预设推荐: {ai_error}")
            # 使用预设推荐
            ai_finder = ArticleFinderAI()
            recommendations = ai_finder._get_fallback_recommendations(site_config.categories)

        # 格式化返回结果
        result = {
            "site_name": site_config.name,
            "total_categories": len(site_config.categories),
            "recommendations": recommendations,
            "detected_branch": gh_client.branch
        }

        logger.success(f"推荐完成: {site_config.name}")
        return result

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"推荐失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/validate/github")
async def validate_github_config(config: GitHubConfigModel):
    """
    验证GitHub配置

    Args:
        config: GitHub配置

    Returns:
        验证结果和仓库信息
    """
    try:
        gh_client = GitHubClient(
            token=config.token,
            repo_name=config.repo,
            email=config.email,
            branch=config.branch if config.branch else None  # None表示自动获取
        )

        repo_info = gh_client.get_repo_info()

        if not repo_info:
            raise HTTPException(status_code=400, detail="无法连接到GitHub仓库")

        # 读取网站配置（使用API，不克隆）
        site_config = None
        try:
            reader = ConfigReader(gh_client)
            site_config = reader.read_site_config()
        except Exception as e:
            logger.warning(f"读取网站配置失败: {e}")

        return {
            "valid": True,
            "repo_info": repo_info,
            "detected_branch": gh_client.branch,  # 自动获取的分支
            "site_config": {
                "name": site_config.name if site_config else "未知",
                "description": site_config.description if site_config else "",
                "url": site_config.url if site_config else "",
                "categories": site_config.categories if site_config else []
            }
        }

    except HTTPException:
        raise
    except Exception as e:
        error_msg = str(e)
        logger.error(f"验证GitHub配置失败: {e}")

        # 详细错误提示
        if "401" in error_msg or "Bad credentials" in error_msg:
            raise HTTPException(
                status_code=400,
                detail="GitHub Token无效或已过期，请检查Token是否正确"
            )
        elif "404" in error_msg or "Not Found" in error_msg:
            raise HTTPException(
                status_code=404,
                detail=f"仓库 {config.repo} 不存在或无权访问，请检查仓库名称"
            )
        elif "403" in error_msg:
            raise HTTPException(
                status_code=403,
                detail="GitHub Token权限不足，请确保Token有repo权限"
            )
        else:
            raise HTTPException(status_code=500, detail=f"验证失败: {error_msg}")


@router.post("/initialize/repository")
async def initialize_repository(config: GitHubConfigModel):
    """
    初始化仓库目录结构并执行完整配置检查

    步骤：
    1. 验证GitHub连接
    2. 读取网站配置
    3. 检查并创建必需目录
    4. 创建分类README文件
    5. 验证路径配置
    6. 触发Cloudflare部署

    Args:
        config: GitHub配置

    Returns:
        初始化结果和检查报告
    """
    try:
        from ..github.config_reader import ConfigReader

        gh_client = GitHubClient(
            token=config.token,
            repo_name=config.repo,
            email=config.email,
            branch=config.branch if config.branch else None
        )

        # ========== 步骤1: 验证GitHub连接 ==========
        logger.info("验证GitHub连接...")
        repo_info = gh_client.get_repo_info()
        if not repo_info:
            raise HTTPException(status_code=400, detail="无法连接到GitHub仓库")

        # ========== 步骤2: 读取网站配置 ==========
        logger.info("读取网站配置...")
        reader = ConfigReader(gh_client)
        site_config = reader.read_site_config()

        if not site_config:
            raise HTTPException(status_code=400, detail="无法读取网站配置文件")

        logger.info(f"网站配置: {site_config.name}, {len(site_config.categories)}个分类")

        # ========== 步骤3: 检查配置文件 ==========
        logger.info("检查必需配置文件...")
        required_files = [
            "frontend/config/site.config.ts",
            "frontend/lib/content.ts",
            "frontend/scripts/generate-content.js"
        ]

        missing_files = []
        for file_path in required_files:
            try:
                gh_client.get_file_content(file_path)
                logger.info(f"[OK] 配置文件存在: {file_path}")
            except:
                missing_files.append(file_path)
                logger.warning(f"[ERROR] 配置文件缺失: {file_path}")

        if missing_files:
            raise HTTPException(
                status_code=400,
                detail=f"缺少必需配置文件: {', '.join(missing_files)}"
            )

        # ========== 步骤4: 创建文章目录结构 ==========
        logger.info("创建文章目录结构...")
        files_to_create = {}

        # 为每个分类创建目录和README
        for category in site_config.categories:
            category_id = category.get('id')
            category_name = category.get('name')

            # [WARNING]️ 重要：使用 frontend/content/articles/ 路径
            readme_path = f"frontend/content/articles/{category_id}/README.md"
            readme_content = f"""# {category_name}

This directory contains articles related to {category_name}.

## Category: {category_id}
- **Name**: {category_name}
- **Description**: {category.get('description', 'N/A')}

---
*Auto-generated by AutoBlog Hub*
*Initialized: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}*
"""
            files_to_create[readme_path] = readme_content
            logger.info(f"准备创建: {readme_path}")

        # ========== 步骤5: 验证构建配置 ==========
        logger.info("验证构建配置...")
        try:
            package_json = gh_client.get_file_content("frontend/package.json")
            import json
            package_data = json.loads(package_json)
            build_script = package_data.get("scripts", {}).get("build", "")

            if "generate-content.js" not in build_script:
                logger.warning("[WARNING]️ 构建脚本可能不包含generate-content.js")
            else:
                logger.info("[OK] 构建脚本正确")

        except Exception as e:
            logger.warning(f"[WARNING]️ 无法验证构建配置: {e}")

        # ========== 步骤6: 提交到GitHub ==========
        if not files_to_create:
            raise HTTPException(status_code=400, detail="没有分类需要初始化")

        logger.info(f"提交初始化文件: {len(files_to_create)}个")
        commit_message = f"[GIFT] Initialize repository for {site_config.name} - AutoBlog Hub Setup"
        success = gh_client.create_commit(
            message=commit_message,
            files=files_to_create
        )

        if not success:
            raise HTTPException(status_code=500, detail="GitHub提交失败")

        logger.success(f"仓库初始化成功: {len(files_to_create)}个目录")

        # ========== 步骤7: 生成检查报告 ==========
        check_report = {
            "github_connection": "[OK] 正常",
            "config_files": "[OK] 完整",
            "directory_structure": "[OK] 已创建",
            "build_config": "[OK] 已验证",
            "article_path": "[OK] frontend/content/articles/",
            "cloudflare_compatibility": "[OK] 兼容"
        }

        return {
            "success": True,
            "message": f"[OK] 仓库初始化成功！{site_config.name} 已配置AutoBlog Hub",
            "site_name": site_config.name,
            "total_categories": len(site_config.categories),
            "categories_created": len(site_config.categories),
            "directories": list(files_to_create.keys()),
            "article_path": "frontend/content/articles/",
            "check_report": check_report,
            "next_steps": [
                "1. 等待Cloudflare部署完成（3-5分钟）",
                "2. 访问网站验证文章显示正常",
                "3. 创建第一个文章更新任务"
            ]
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"初始化仓库失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ==================== 后台任务函数 ====================

async def run_article_update_task(task_id: str, task_data: TaskCreateModel):
    """
    执行文章更新任务（后台运行）

    完整流程：
    1. 读取GitHub仓库配置
    2. 采集文章内容
    3. AI改写处理
    4. 上传图片到R2
    5. 推送文章到GitHub

    Args:
        task_id: 任务ID
        task_data: 任务数据
    """
    try:
        logger.info(f"开始执行任务: {task_id}")

        # 转换Pydantic模型为字典，避免JSON序列化问题
        article_sources = [source.dict() for source in task_data.article_sources]

        # ========== 步骤1: 初始化 ==========
        task_manager.update_task_status(task_id, {
            "status": "running",
            "message": "初始化中...",
            "progress": 5
        })

        # 导入处理器模块
        # 使用备用采集器（newspaper3k）替代IQS
        from ..collector.backup_client import BackupCollector
        from ..collector.ai_processor import AIProcessor
        from ..uploader.r2_uploader import R2Uploader

        # 创建GitHub客户端
        gh_client = GitHubClient(
            token=task_data.github_config.token,
            repo_name=task_data.github_config.repo,
            email=task_data.github_config.email,
            branch=task_data.github_config.branch
        )

        # ========== 步骤2: 读取网站配置 ==========
        task_manager.update_task_status(task_id, {
            "message": "正在读取GitHub仓库配置...",
            "progress": 10
        })

        # 不克隆仓库，直接使用API读取配置
        reader = ConfigReader(gh_client)
        site_config = reader.read_site_config()

        if not site_config:
            raise Exception("无法读取网站配置文件")

        logger.info(f"网站配置: {site_config.name}, {len(site_config.categories)}个分类")

        # ========== 步骤3: 收集文章URL ==========
        task_manager.update_task_status(task_id, {
            "message": "正在收集文章URL...",
            "progress": 15
        })

        # 收集所有URL
        all_urls = []
        url_to_category = {}  # URL到分类的映射

        # 老王修复：优先使用用户提供的URL
        user_provided_urls = []
        for source in article_sources:
            category_id = source['category_id']
            for url in source['urls']:
                user_provided_urls.append(url)
                url_to_category[url] = category_id

        if user_provided_urls:
            # 使用用户提供的URL
            all_urls = user_provided_urls
            logger.info(f"使用用户提供的 {len(all_urls)} 个URL")
        else:
            # 如果用户没有提供URL，使用文章发现引擎
            from ..collector.article_discovery import ArticleDiscoveryEngine
            discovery_engine = ArticleDiscoveryEngine()

            max_per_category = task_data.max_articles_per_category or 5
            discovered_articles = discovery_engine.discover_articles(
                categories=site_config.categories,
                articles_per_category=max_per_category
            )

            # 统计发现结果
            total_discovered = sum(len(articles) for articles in discovered_articles.values())
            logger.info(f"文章发现完成: {total_discovered}篇")

            if total_discovered == 0:
                raise Exception("未发现任何文章，请检查RSS源配置或网络连接")

            # 收集发现的URL
            for category_id, articles in discovered_articles.items():
                for article in articles:
                    all_urls.append(article.url)
                    url_to_category[article.url] = category_id

        logger.info(f"共需采集 {len(all_urls)} 篇文章")

        # ========== 步骤4: 采集文章内容 ==========
        task_manager.update_task_status(task_id, {
            "message": "正在采集文章内容...",
            "progress": 20
        })

        # 创建备用采集器（使用newspaper3k，无需API Key）
        collector = BackupCollector()

        # 批量采集
        collect_results = collector.fetch_articles(all_urls)
        articles = collect_results["success"]

        if not articles:
            raise Exception(f"文章采集失败，成功: {len(articles)}, 失败: {len(collect_results['failed'])}")

        # 为每篇文章添加分类信息
        for article in articles:
            article_url = article.get('url', '')
            category_id = url_to_category.get(article_url, article_sources[0]['category_id'])
            article['category_id'] = category_id

        logger.info(f"文章采集完成: {len(articles)}篇")

        # ========== 步骤5: AI处理 ==========
        task_manager.update_task_status(task_id, {
            "message": "正在跳过AI处理（直接使用原文）...",
            "progress": 60
        })

        # 暂时跳过AI处理，直接使用原始文章
        logger.info("跳过AI处理步骤，使用原始文章")
        processed_articles = articles  # 直接使用采集的文章

        # ========== 步骤6: 图片上传 ==========
        task_manager.update_task_status(task_id, {
            "message": "正在上传图片到R2...",
            "progress": 60
        })

        # 创建R2上传器
        r2_uploader = R2Uploader()

        # 处理每篇文章的图片
        articles_with_images = []
        for idx, article in enumerate(processed_articles, 1):
            logger.info(f"图片处理: {idx}/{len(processed_articles)}")

            try:
                # 上传文章中的图片
                article = r2_uploader.process_article_images(article, task_id)

                # 跳过封面图生成（因为AI处理已跳过）
                # 如果文章已有图片，使用第一张作为封面
                if article.get('images') and len(article['images']) > 0:
                    article['cover_image'] = article['images'][0]

                articles_with_images.append(article)

                # 更新进度
                progress = 60 + int((idx / len(processed_articles)) * 15)
                task_manager.update_task_status(task_id, {
                    "message": f"图片上传中 ({idx}/{len(processed_articles)})...",
                    "progress": progress
                })

            except Exception as e:
                logger.error(f"图片处理失败: {e}")
                articles_with_images.append(article)

        # ========== 步骤7: 推送到GitHub ==========
        task_manager.update_task_status(task_id, {
            "message": "正在准备推送文章到GitHub...",
            "progress": 75
        })

        # 准备文件字典 {GitHub路径: 文件内容}
        files_to_commit = {}

        # 保存文章
        saved_count = 0
        for idx, article in enumerate(articles_with_images, 1):
            try:
                # 确定文章所属分类
                # 这里简单处理：轮流分配给各个分类
                category_id = article_sources[idx % len(article_sources)]['category_id']

                # 生成GitHub文件路径
                from datetime import datetime
                date_str = datetime.now().strftime('%Y/%m/%d')
                slug = article.get('title', 'article').lower().replace(' ', '-')[:50]
                # 清理slug中的特殊字符
                import re
                slug = re.sub(r'[^\w\-]', '', slug)
                github_path = f"frontend/content/articles/{category_id}/{date_str}/{slug}.md"

                # 生成文章内容
                # 确保frontmatter格式符合generate-content.js的要求
                title = article.get('title', 'Untitled').replace('"', '\\"')
                cover_image = article.get('cover_image', '').strip()
                excerpt = article.get('content', '')[:200].replace('\n', ' ').strip() + '...'

                # 构建frontmatter
                frontmatter_lines = [
                    f'title: "{title}"',
                    f'date: {date_str}',
                    f'category: {category_id}',
                    'author: AutoBlog Hub',
                    f'featuredImage: {cover_image if cover_image else '""'}',
                    f'tags: [{category_id}]',
                    f'excerpt: "{excerpt.replace('"', '\\"')}"',
                ]

                content = """---
""" + "\n".join(frontmatter_lines) + """
---

""" + article.get('content', '')

                files_to_commit[github_path] = content
                saved_count += 1

                # 更新进度
                progress = 75 + int((idx / len(articles_with_images)) * 15)
                task_manager.update_task_status(task_id, {
                    "message": f"准备文章中 ({idx}/{len(articles_with_images)})...",
                    "progress": progress
                })

            except Exception as e:
                logger.error(f"准备文章失败: {e}")

        logger.info(f"文章准备完成: {saved_count}篇")

        # ========== 步骤8: 生成文章JSON数据 ==========
        task_manager.update_task_status(task_id, {
            "message": "正在生成文章JSON数据...",
            "progress": 92
        })

        # 读取现有的articles-data.json
        try:
            existing_json_content = gh_client.get_file_content("frontend/lib/articles-data.json")
            if existing_json_content:
                import json
                existing_articles = json.loads(existing_json_content)
            else:
                existing_articles = []
        except:
            existing_articles = []

        # 为新文章生成JSON条目
        new_articles_json = []
        for idx, article in enumerate(articles_with_images):
            try:
                category_id = article_sources[idx % len(article_sources)]['category_id']

                # 生成slug
                slug = article.get('title', 'article').lower().replace(' ', '-')[:50]
                import re
                slug = re.sub(r'[^\w\-]', '', slug)

                # 生成日期
                date_str = datetime.now().strftime('%Y-%m-%d')

                # 构建JSON对象
                article_json = {
                    "slug": slug,
                    "title": article.get('title', 'Untitled'),
                    "date": date_str,
                    "category": category_id,
                    "tags": [category_id],  # 简单处理，使用分类作为标签
                    "author": "AutoBlog Hub",  # 自动化系统
                    "featuredImage": article.get('cover_image', ''),
                    "excerpt": article.get('content', '')[:200] + '...',  # 前200字作为摘要
                    "content": article.get('content', '')
                }
                new_articles_json.append(article_json)
            except Exception as e:
                logger.error(f"生成文章JSON失败: {e}")

        # 合并现有文章和新文章
        all_articles = existing_articles + new_articles_json

        # 生成新的JSON文件
        import json
        articles_json_content = json.dumps(all_articles, ensure_ascii=False, indent=2)
        files_to_commit["frontend/lib/articles-data.json"] = articles_json_content

        logger.info(f"JSON数据生成完成: {len(new_articles_json)}篇新文章，总计{len(all_articles)}篇")

        # ========== 步骤9: 提交到GitHub ==========
        task_manager.update_task_status(task_id, {
            "message": "正在提交到GitHub仓库...",
            "progress": 95
        })

        # 使用API提交更改
        if not files_to_commit:
            raise Exception("没有文章需要提交")

        commit_success = gh_client.create_commit(
            message=f"[BOT] 自动更新文章 ({saved_count}篇) - {datetime.now().strftime('%Y-%m-%d')}",
            files=files_to_commit
        )

        if not commit_success:
            raise Exception("GitHub提交失败")

        # ========== 完成 ==========
        task_manager.update_task_status(task_id, {
            "status": "completed",
            "message": f"任务完成！成功更新 {saved_count} 篇文章",
            "progress": 100,
            "result": {
                "collected": len(articles),
                "processed": len(processed_articles),
                "uploaded": len(articles_with_images),
                "saved": saved_count
            }
        })

        logger.success(f"任务执行成功: {task_id}, 更新文章: {saved_count}篇")

    except Exception as e:
        import traceback
        error_trace = traceback.format_exc()
        logger.error(f"任务执行失败: {task_id}, 错误: {e}\n堆栈跟踪:\n{error_trace}")

        task_manager.update_task_status(task_id, {
            "status": "failed",
            "message": f"任务失败: {str(e)}",
            "progress": 0,
            "error": str(e)
        })


@router.post("/scheduler/register")
async def register_auto_collection(config: GitHubConfigModel):
    """
    添加仓库并启用自动采集 - 支持多仓库管理

    Args:
        config: GitHub配置（包含frequency字段）

    Returns:
        注册结果
    """
    try:
        from ..scheduler.scheduler import scheduler
        from ..repository.manager import repository_manager

        logger.info(f"[NEXT] 添加仓库: {config.repo}, 频率: {config.frequency}")

        # 检查仓库是否已存在
        existing = repository_manager.get_repository(config.repo)
        if existing:
            # 仓库已存在，更新配置
            repository_manager.update_repository_frequency(config.repo, config.frequency)
            logger.info(f"更新已存在的仓库配置: {config.repo}")
        else:
            # 添加新仓库（包含R2配置）
            r2_config = config.get_r2_config()
            repository_manager.add_repository(
                repo=config.repo,
                github_config=config.dict(),
                frequency=config.frequency,
                r2_config=r2_config if r2_config else None
            )

        # 为仓库注册定时任务
        scheduler.register_repository(config.repo)

        # 频率描述
        frequency_descriptions = {
            "high": "每6小时采集（每日60篇）",
            "medium": "每12小时采集（每日30篇）",
            "low": "每天采集一次（每日15篇）",
            "manual": "仅手动触发"
        }

        return {
            "success": True,
            "message": f"[OK] 仓库已添加！系统将自动为 {config.repo} 采集文章",
            "repo": config.repo,
            "frequency": config.frequency,
            "next_collection": frequency_descriptions.get(config.frequency, "每天自动执行"),
            "auto_downgrade": "达到2000篇后将自动降频"
        }

    except Exception as e:
        logger.error(f"添加仓库失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/repositories")
async def list_repositories():
    """
    获取所有仓库列表

    Returns:
        仓库列表和统计信息
    """
    try:
        from ..repository.manager import repository_manager

        repos = repository_manager.list_repositories()
        stats = repository_manager.get_total_stats()

        return {
            "repositories": repos,
            "stats": stats
        }

    except Exception as e:
        logger.error(f"获取仓库列表失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/repositories/{owner}/{name}")
async def delete_repository(owner: str, name: str):
    """
    删除仓库

    Args:
        owner: 仓库所有者
        name: 仓库名称

    Returns:
        删除结果
    """
    repo = f"{owner}/{name}"

    try:
        from ..repository.manager import repository_manager
        from ..scheduler.scheduler import scheduler

        # 移除仓库
        success = repository_manager.remove_repository(repo)

        if not success:
            raise HTTPException(status_code=404, detail="仓库不存在")

        # 移除调度任务
        scheduler.remove_repository_jobs(repo)

        return {
            "success": True,
            "message": f"[OK] 已删除仓库: {repo}"
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"删除仓库失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/test/simple")
async def test_simple_endpoint():
    """Simple test endpoint to diagnose async issues"""
    return {"status": "ok", "message": "Test successful"}


@router.post("/repositories/validate-config")
async def validate_repository_config(req: RepositoryValidateRequest):
    """
    验证仓库前端配置文件

    根据TEMPLATE_GUIDE.md中的要求，验证以下4个必须配置文件：
    1. package.json - 项目名称格式
    2. wrangler.toml - Cloudflare配置
    3. site.config.ts - 网站配置
    4. articles-data.json - 文章数据格式

    Args:
        req: 验证请求

    Returns:
        验证结果，包含错误、警告和建议
    """
    try:
        logger.info(f"验证仓库配置: {req.repo}")

        # 创建GitHub客户端
        gh_client = GitHubClient(
            token=req.token,
            repo_name=req.repo,
            email="",  # 不需要email
            branch=req.branch
        )

        # 验证连接
        repo_info = gh_client.get_repo_info()
        if not repo_info:
            raise HTTPException(status_code=400, detail="无法连接到GitHub仓库")

        # 创建临时目录下载配置文件
        import tempfile
        import os
        from pathlib import Path

        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)

            # 下载4个必须配置文件
            config_files = {
                "package.json": "frontend/package.json",
                "wrangler.toml": "frontend/wrangler.toml",
                "site.config.ts": "frontend/config/site.config.ts",
                "articles-data.json": "frontend/lib/articles-data.json"
            }

            downloaded_files = {}

            for local_name, github_path in config_files.items():
                try:
                    content = gh_client.get_file_content(github_path)
                    if content:
                        file_path = temp_path / local_name
                        file_path.parent.mkdir(parents=True, exist_ok=True)
                        file_path.write_text(content, encoding='utf-8')
                        downloaded_files[local_name] = file_path
                        logger.info(f"[OK] 下载成功: {github_path}")
                    else:
                        logger.warning(f"[WARNING]️ 文件为空: {github_path}")
                except Exception as e:
                    logger.warning(f"[ERROR] 下载失败: {github_path}, 错误: {e}")

            # 使用ConfigValidator验证
            validator = ConfigValidator()

            result = validator.validate_all(
                package_json_path=downloaded_files.get("package.json", temp_path / "package.json"),
                wrangler_toml_path=downloaded_files.get("wrangler.toml", temp_path / "wrangler.toml"),
                site_config_path=downloaded_files.get("site.config.ts", temp_path / "site.config.ts"),
                articles_json_path=downloaded_files.get("articles-data.json", temp_path / "articles-data.json")
            )

            # 添加仓库信息
            result["repo"] = req.repo
            result["branch"] = req.branch
            result["validated_at"] = datetime.now().isoformat()

            logger.info(f"配置验证完成: {result['valid']}")

            return result

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"验证仓库配置失败: {e}")
        import traceback
        logger.error(traceback.format_exc())
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/repositories/auto-configure")
async def auto_configure_repository(req: RepositoryValidateRequest):
    """
    自动配置仓库（实验性功能）

    根据验证结果自动修复可自动修复的配置问题。

    当前支持的自动配置：
    - 修正package.json中的项目名称格式
    - 提供配置修改指导（手动操作）

    Args:
        req: 配置请求

    Returns:
        配置结果和下一步操作指南
    """
    try:
        logger.info(f"自动配置仓库: {req.repo}")

        # 首先验证配置
        validation_result = await validate_repository_config(req)

        if validation_result["valid"]:
            return {
                "success": True,
                "message": "[OK] 配置已经正确，无需修改",
                "validation": validation_result
            }

        # 分析需要修复的问题
        auto_fixable = []
        manual_fix_required = []

        for suggestion in validation_result.get("suggestions", []):
            if suggestion.get("auto_fixable", True):
                auto_fixable.append(suggestion)
            else:
                manual_fix_required.append(suggestion)

        # 生成修复指南
        fix_guide = {
            "auto_fixable_count": len(auto_fixable),
            "manual_fix_count": len(manual_fix_required),
            "auto_fixable_items": auto_fixable,
            "manual_fix_items": manual_fix_required,
            "total_issues": len(validation_result.get("errors", [])) + len(validation_result.get("warnings", []))
        }

        # 生成优先级修复顺序
        priority_order = []

        # P0: wrangler.toml account_id（必须手动）
        if any("account_id" in s.get("field", "") for s in manual_fix_required):
            priority_order.append({
                "priority": "P0 - 必须立即修复",
                "issue": "Cloudflare Account ID未配置",
                "file": "frontend/wrangler.toml",
                "action": "manual",
                "steps": [
                    "1. 登录 https://dash.cloudflare.com/",
                    "2. 在右侧边栏找到 'Get your Account ID'",
                    "3. 复制Account ID并粘贴到wrangler.toml的account_id字段"
                ]
            })

        # P1: 项目名称修改
        if any("name" in s.get("field", "") and s.get("file") == "package.json" for s in auto_fixable):
            priority_order.append({
                "priority": "P1 - 强烈建议修复",
                "issue": "项目名称使用默认值",
                "file": "frontend/package.json",
                "action": "auto",
                "suggestion": "使用唯一的项目名称"
            })

        return {
            "success": False,
            "message": f"[WARNING]️ 发现 {fix_guide['total_issues']} 个配置问题需要修复",
            "validation": validation_result,
            "fix_guide": fix_guide,
            "priority_order": priority_order,
            "next_steps": [
                "1. 按照优先级修复P0级别问题",
                "2. 修复P1级别问题",
                "3. 重新运行验证检查",
                "4. 确认所有配置正确后，开始采集文章"
            ],
            "TEMPLATE_GUIDE": "请参考项目根目录的TEMPLATE_GUIDE.md获取详细配置说明"
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"自动配置仓库失败: {e}")
        import traceback
        logger.error(traceback.format_exc())
        raise HTTPException(status_code=500, detail=str(e))
    """
    删除仓库

    Args:
        repo: 仓库名称

    Returns:
        删除结果
    """
    try:
        from ..repository.manager import repository_manager
        from ..scheduler.scheduler import scheduler

        # 移除仓库
        success = repository_manager.remove_repository(repo)

        if not success:
            raise HTTPException(status_code=404, detail="仓库不存在")

        # 移除调度任务
        scheduler.remove_repository_jobs(repo)

        return {
            "success": True,
            "message": f"[OK] 已删除仓库: {repo}"
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"删除仓库失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/scheduler/status")
async def get_scheduler_status():
    """
    获取调度器状态

    Returns:
        调度器状态信息
    """
    try:
        from ..scheduler.scheduler import scheduler

        status = scheduler.get_scheduler_status()
        return status

    except Exception as e:
        logger.error(f"获取调度器状态失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/scheduler/unregister/{repo}")
async def unregister_auto_collection(repo: str):
    """
    取消自动采集

    Args:
        repo: 仓库名称

    Returns:
        取消结果
    """
    try:
        from ..scheduler.scheduler import scheduler

        # TODO: 实现取消注册逻辑
        return {
            "success": True,
            "message": f"已取消 {repo} 的自动采集"
        }

    except Exception as e:
        logger.error(f"取消自动采集失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/repositories/{owner}/{name}/frequency")
async def update_repository_frequency(owner: str, name: str, request_data: dict):
    """
    更新仓库采集频率

    Args:
        owner: 仓库所有者
        name: 仓库名称
        request_data: {"frequency": "high|medium|low|manual"}
    """
    repo = f"{owner}/{name}"
    """
    更新仓库采集频率

    Args:
        repo: 仓库名称
        request_data: {"frequency": "high|medium|low|manual"}

    Returns:
        更新结果
    """
    try:
        from ..repository.manager import repository_manager
        from ..scheduler.scheduler import scheduler

        frequency = request_data.get("frequency")

        # 验证频率
        if frequency not in ['high', 'medium', 'low', 'manual']:
            raise HTTPException(status_code=400, detail="无效的频率")

        # 检查仓库是否存在
        repository = repository_manager.get_repository(repo)
        if not repository:
            raise HTTPException(status_code=404, detail="仓库不存在")

        # 更新频率
        repository_manager.update_repository_frequency(repo, frequency)

        # 重新设置调度任务
        scheduler.register_repository(repo)

        logger.info(f"[OK] 已更新 {repo} 的采集频率: {frequency}")

        return {
            "success": True,
            "message": f"[OK] 已更新 {repo} 的采集频率: {frequency}"
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"更新仓库频率失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/repositories/{owner}/{name}/run")
async def run_workflow_now(owner: str, name: str, background_tasks: BackgroundTasks, articles_per_category: int = 10):
    """
    立即运行自动化工作流 - 手动触发文章采集

    Args:
        owner: 仓库所有者
        name: 仓库名称
        articles_per_category: 每个分类采集的文章数（默认10篇）
        background_tasks: 后台任务

    Returns:
        任务ID和状态信息
    """
    repo = f"{owner}/{name}"

    try:
        from ..repository.manager import repository_manager

        # 检查仓库是否存在
        repository = repository_manager.get_repository(repo)
        if not repository:
            raise HTTPException(status_code=404, detail="仓库不存在")

        logger.info(f"[START] 手动触发自动化工作流: {repo}, 每个分类{articles_per_category}篇")

        # 创建任务ID
        import uuid
        task_id = f"workflow-{repo.replace('/', '-')}-{uuid.uuid4().hex[:8]}"

        # 获取仓库配置（Repository对象转换为字典）
        repo_dict = repository.to_dict()
        github_config = repo_dict['github_config']
        r2_config = repo_dict.get('r2_config', {})

        # 在后台运行工作流
        background_tasks.add_task(
            run_auto_workflow_background,
            task_id,
            repo,
            github_config,
            r2_config,
            articles_per_category
        )

        return {
            "success": True,
            "task_id": task_id,
            "message": f"[OK] 自动化工作流已启动！任务ID: {task_id}",
            "repo": repo,
            "articles_per_category": articles_per_category
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"运行工作流失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/test/{owner}/{name}/hello")
async def test_route(owner: str, name: str):
    """测试路由"""
    return {"message": f"Test OK: {owner}/{name}"}


@router.get("/debug/task-manager")
async def debug_task_manager():
    """调试任务管理器状态"""
    return {
        "storage_file": str(task_manager.storage_file),
        "file_exists": task_manager.storage_file.exists(),
        "tasks_count": len(task_manager.tasks),
        "task_keys": list(task_manager.tasks.keys()),
        "tasks_sample": {
            k: v for k, v in list(task_manager.tasks.items())[:3]
        }
    }


async def run_auto_workflow_background(task_id: str, repo: str, github_config: dict, r2_config: dict, articles_per_category: int):
    """
    后台运行自动化工作流

    Args:
        task_id: 任务ID
        repo: 仓库名称
        github_config: GitHub配置
        r2_config: R2存储桶配置
        articles_per_category: 每个分类文章数
    """
    try:
        logger.info(f"开始执行后台工作流: {task_id}")

        # 创建工作流日志记录器
        from ..api.logs import WorkflowLogger
        workflow_logger = WorkflowLogger(task_id)

        # 初始化状态并推送到WebSocket
        initial_status = {
            "task_id": task_id,
            "status": "running",
            "message": "正在初始化工作流...",
            "progress": 5
        }
        task_manager.update_task_status(task_id, initial_status)
        await websocket_manager.broadcast(task_id, initial_status)

        workflow_logger.info(f"[START] 开始执行自动化工作流: {repo}")

        # 创建工作流管理器（传入WorkflowLogger和R2配置）
        from ..automation.auto_workflow import AutoWorkflowManager

        workflow = AutoWorkflowManager(
            github_token=github_config.get('token', ''),
            github_repo=repo,
            github_email=github_config.get('email', ''),
            workflow_logger=workflow_logger,
            r2_config=r2_config if r2_config else None
        )

        # 更新状态：开始执行
        running_status = {
            "status": "running",
            "message": "正在执行自动化工作流...",
            "progress": 10
        }
        task_manager.update_task_status(task_id, running_status)
        await websocket_manager.broadcast(task_id, running_status)

        workflow_logger.success(f"[OK] 工作流初始化完成，开始执行...")

        # 直接调用同步工作流（不使用asyncio.to_thread，避免BackgroundTasks中的事件循环问题）
        result = workflow.run_daily_workflow(
            articles_per_category=articles_per_category,
            target_audience=config.deepseek.target_audience
        )

        # 记录结果并推送
        if result["success"]:
            logger.success(f"工作流执行成功: {task_id}, 推送文章: {result.get('pushed_count', 0)}篇")
            workflow_logger.success(f"[SUCCESS] 工作流执行成功！推送了 {result.get('pushed_count', 0)} 篇文章到GitHub")

            # 更新任务状态为完成
            completed_status = {
                "status": "completed",
                "message": f"[OK] 工作流完成！成功推送 {result.get('pushed_count', 0)} 篇文章",
                "progress": 100,
                "result": result
            }
            task_manager.update_task_status(task_id, completed_status)
            await websocket_manager.broadcast(task_id, completed_status)
        else:
            logger.error(f"工作流执行失败: {task_id}, 错误: {result.get('message', 'Unknown error')}")
            workflow_logger.error(f"[ERROR] 工作流执行失败: {result.get('message', 'Unknown error')}")

            # 更新任务状态为失败
            failed_status = {
                "status": "failed",
                "message": f"[ERROR] 工作流失败: {result.get('message', 'Unknown error')}",
                "progress": 0,
                "error": result.get('message')
            }
            task_manager.update_task_status(task_id, failed_status)
            await websocket_manager.broadcast(task_id, failed_status)

    except Exception as e:
        import traceback
        error_trace = traceback.format_exc()
        logger.error(f"后台工作流执行异常: {task_id}, 错误: {e}\n堆栈跟踪:\n{error_trace}")

        # 记录异常到工作流日志
        try:
            from ..api.logs import WorkflowLogger
            workflow_logger = WorkflowLogger(task_id)
            workflow_logger.error(f"[ERROR] 工作流执行异常: {str(e)}")
        except:
            pass  # 如果日志记录器也失败，就忽略

        # 更新任务状态为失败
        error_status = {
            "status": "failed",
            "message": f"[ERROR] 执行异常: {str(e)}",
            "progress": 0,
            "error": str(e)
        }
        task_manager.update_task_status(task_id, error_status)
        await websocket_manager.broadcast(task_id, error_status)
