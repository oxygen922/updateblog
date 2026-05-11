"""
自动化工作流管理器 - GitHub仓库 → 采集 → 推送

完整流程：
1. 连接GitHub仓库
2. 读取网站配置（site.config.ts）
3. 解析网站分类
4. 映射分类到RSS源
5. 执行智能采集（RSS + Bright Data）
6. AI改写内容
7. 图片处理 + R2上传
8. 推送到GitHub（增量更新）

特点：
- 完全自动化
- 智能分类映射
- 多源采集 + 降级
- 全局去重
- 批量推送
"""
import sys
import re
import hashlib
import json
from pathlib import Path
from typing import Dict, Any, List, Optional
from datetime import datetime

from ..github.client import GitHubClient
from ..github.config_reader import ConfigReader
from ..github.category_fetcher import GitHubCategoryFetcher
from ..automation.category_mapper import CategoryMapper
from ..collector.scaled_hybrid_collector import ScaledHybridCollector
from ..collector.smart_collector_v3 import SmartCollectorV3
from ..collector.ai_processor import AIProcessor
from ..uploader.r2_uploader import R2Uploader
from ..collector.deduplication_manager import get_dedup_manager
from ..automation.articles_json_manager import ArticlesJSONManager
from ..utils.logger import get_logger
from ..utils.config import config

logger = get_logger()


class AutoWorkflowManager:
    """自动化工作流管理器"""

    def __init__(
        self,
        github_token: str,
        github_repo: str,
        github_email: str,
        workflow_logger=None,
        r2_config: Dict[str, str] = None
    ):
        """
        初始化工作流管理器

        Args:
            github_token: GitHub Token
            github_repo: 仓库（owner/repo）
            github_email: 用户邮箱
            workflow_logger: 工作流日志记录器（用于实时输出到网页）
            r2_config: R2存储桶配置（可选）
        """
        # GitHub客户端
        self.github_client = GitHubClient(
            token=github_token,
            repo_name=github_repo,
            email=github_email
        )

        # 配置读取器
        self.config_reader = ConfigReader(self.github_client)

        # GitHub分类获取器（从仓库获取真实分类）
        owner, repo_name = github_repo.split('/')
        self.category_fetcher = GitHubCategoryFetcher(github_token)

        # 分类映射器
        self.category_mapper = CategoryMapper()

        # 采集器（添加智能采集器V3）
        self.collector = ScaledHybridCollector(repo_id=github_repo)
        self.smart_collector = SmartCollectorV3()  # 智能采集器V3（XAI + Bright Data）

        # AI处理器
        self.ai_processor = AIProcessor()

        # R2上传器（使用仓库特定的R2配置）
        if r2_config:
            self.r2_uploader = R2Uploader(
                account_id=r2_config.get('account_id'),
                access_key_id=r2_config.get('access_key_id'),
                secret_access_key=r2_config.get('secret_access_key'),
                bucket_name=r2_config.get('bucket_name'),
                public_url=r2_config.get('public_url')
            )
        else:
            self.r2_uploader = R2Uploader()

        # 去重管理器
        self.dedup_manager = get_dedup_manager()

        # 工作流日志记录器
        self.workflow_logger = workflow_logger

        # 统计信息
        self.stats = {
            "categories_processed": 0,
            "articles_collected": 0,
            "articles_rewritten": 0,
            "images_uploaded": 0,
            "github_pushed": 0,
            "errors": []
        }

        logger.info(f"自动化工作流初始化完成: {github_repo}")

        # 记录初始化日志
        if self.workflow_logger:
            self.workflow_logger.info(f"🚀 工作流初始化完成: {github_repo}")

    def run_daily_workflow(
        self,
        articles_per_category: int = 10,
        target_audience: str = None,
        use_smart_collection: bool = True,
        use_ai_keywords: bool = True
    ) -> Dict[str, Any]:
        """
        执行每日自动化工作流

        Args:
            articles_per_category: 每个分类采集文章数
            target_audience: 目标受众
            use_smart_collection: 是否使用智能采集V3（XAI + Bright Data，推荐，默认True）
            use_ai_keywords: 是否使用DeepSeek AI生成搜索关键词（默认True）

        Returns:
            执行结果字典
        """
        logger.info("=" * 70)
        logger.info("开始每日自动化工作流")
        logger.info(f"采集模式: {'智能采集V3 (XAI + Bright Data + AI改写)' if use_smart_collection else 'RSS源'}")
        logger.info("=" * 70)

        try:
            # 步骤1：读取网站配置
            site_config = self.step1_read_site_config()
            if not site_config:
                return self._fail_result("无法读取网站配置")

            if use_smart_collection:
                # 步骤2a：生成搜索关键词（用DeepSeek AI）
                keywords_config = self.step2a_generate_keywords(site_config.categories, use_ai_keywords)

                # 步骤3a：智能采集V3
                all_articles = self.step3a_collect_with_smart_v3(keywords_config, articles_per_category)
            else:
                # 步骤2b：映射分类到RSS源
                category_mapping = self.step2_map_categories(site_config.categories)

                # 步骤3b：生成采集计划
                collection_plan = self.category_mapper.generate_collection_plan(
                    category_mapping,
                    articles_per_category
                )

                logger.info(f"采集计划: {len(collection_plan['categories'])}个分类, {collection_plan['total_articles']}篇文章")

                # 步骤4b：RSS采集
                all_articles = self.step4_collect_articles(collection_plan, target_audience)

            if not all_articles:
                return self._fail_result("未采集到任何文章")

            # 步骤5：AI改写
            rewritten_articles = self.step5_ai_rewrite(all_articles, target_audience)

            # 步骤6：图片处理
            processed_articles = self.step6_process_images(rewritten_articles)

            # 步骤7：推送到GitHub
            pushed_count = self.step7_push_to_github(processed_articles)

            # 成功完成
            return self._success_result(pushed_count)

        except Exception as e:
            logger.error(f"工作流执行失败: {e}")
            return self._fail_result(str(e))

    def step1_read_site_config(self) -> Optional[Any]:
        """步骤1：读取网站配置（从GitHub获取真实分类）"""
        if self.workflow_logger:
            self.workflow_logger.info("📋 步骤1: 从GitHub仓库读取网站配置")
        else:
            print("\n" + "=" * 70)
            print("步骤1: 从GitHub仓库读取网站配置")
            print("=" * 70)

        try:
            # 从GitHub仓库获取分类
            owner, repo_name = self.github_client.repo_name.split('/')
            categories = self.category_fetcher.fetch_categories_from_repo(
                owner, repo_name, branch="main"
            )

            # 如果没有获取到分类，尝试从内容目录结构提取
            if not categories:
                logger.warning("从site.config.ts未获取到分类，尝试从内容目录结构提取...")
                categories = self.category_fetcher.fetch_categories_from_content_structure(
                    owner, repo_name, branch="main"
                )

            if categories:
                # 检查是否是占位符分类
                has_generic_names = any(
                    cat.get('name', '').startswith('Category ') or
                    cat.get('id', '').startswith('category-') and
                    cat.get('id', '').replace('-', '').isdigit()
                    for cat in categories
                )

                log_msg = f"✅ 成功从GitHub获取分类\n"
                log_msg += f"  仓库: {owner}/{repo_name}\n"
                log_msg += f"  分类数量: {len(categories)}\n"

                for idx, category in enumerate(categories[:10], 1):
                    log_msg += f"    {idx}. {category.get('name')} ({category.get('id')})\n"

                if has_generic_names:
                    log_msg += "\n⚠️ 检测到占位符分类名称\n"
                    log_msg += "💡 提示：请在GitHub仓库中修改 frontend/config/site.config.ts\n"
                    log_msg += "   将占位符分类改为真实的分类名称（如：科技、AI、游戏等）\n"

                if self.workflow_logger:
                    self.workflow_logger.success(log_msg.strip())
                else:
                    print(f"[成功] 从GitHub获取分类: {len(categories)}个")
                    for idx, category in enumerate(categories[:10], 1):
                        print(f"  {idx}. {category.get('name')} ({category.get('id')})")

                    if has_generic_names:
                        print("\n[提示] 检测到占位符分类名称")
                        print("建议：请在GitHub仓库中修改 frontend/config/site.config.ts")
                        print("      将占位符分类改为真实的分类名称")

                self.stats["categories_processed"] = len(categories)

                # 创建一个简单的site_config对象用于兼容
                class SiteConfig:
                    def __init__(self, categories):
                        self.name = f"{owner}/{repo_name}"
                        self.url = f"https://github.com/{owner}/{repo_name}"
                        self.categories = categories

                return SiteConfig(categories)
            else:
                # 无法从GitHub获取分类，使用默认分类
                logger.warning("无法从GitHub获取分类，使用默认分类配置")
                try:
                    default_config_path = Path('data/default_categories.json')
                    if default_config_path.exists():
                        with open(default_config_path, 'r', encoding='utf-8') as f:
                            default_categories = json.load(f)

                        log_msg = f"⚠️ GitHub仓库为空或无配置文件\n"
                        log_msg += f"💡 使用默认分类配置 ({len(default_categories)}个分类)\n"
                        log_msg += f"  仓库: {owner}/{repo_name}\n"

                        for idx, category in enumerate(default_categories[:10], 1):
                            log_msg += f"    {idx}. {category.get('name')} ({category.get('id')})\n"

                        if self.workflow_logger:
                            self.workflow_logger.warning(log_msg.strip())
                        else:
                            print(f"[警告] GitHub仓库为空，使用默认分类: {len(default_categories)}个")
                            for idx, category in enumerate(default_categories[:10], 1):
                                print(f"  {idx}. {category.get('name')} ({category.get('id')})")

                        self.stats["categories_processed"] = len(default_categories)

                        # 创建SiteConfig对象
                        class SiteConfig:
                            def __init__(self, categories):
                                self.name = f"{owner}/{repo_name}"
                                self.url = f"https://github.com/{owner}/{repo_name}"
                                self.categories = categories

                        return SiteConfig(default_categories)
                    else:
                        error_msg = "❌ 默认配置文件不存在，且无法从GitHub获取分类"
                        if self.workflow_logger:
                            self.workflow_logger.error(error_msg)
                        else:
                            print("[失败] 默认配置文件不存在，且无法从GitHub获取分类")
                        return None
                except Exception as e:
                    error_msg = f"❌ 加载默认分类配置失败: {e}"
                    if self.workflow_logger:
                        self.workflow_logger.error(error_msg)
                    else:
                        print(f"[失败] 加载默认分类失败: {e}")
                    return None

        except Exception as e:
            error_msg = f"❌ 从GitHub获取分类失败: {e}"
            if self.workflow_logger:
                self.workflow_logger.error(error_msg)
            else:
                print(f"[失败] 获取分类失败: {e}")
            logger.error(f"获取分类异常: {e}", exc_info=True)
            return None

    def step2_map_categories(
        self,
        categories: List[Dict[str, str]]
    ) -> Dict[str, List[str]]:
        """步骤2：映射分类到RSS源"""
        if self.workflow_logger:
            self.workflow_logger.info("🔗 步骤2: 映射分类到RSS源")
        else:
            print("\n" + "=" * 70)
            print("步骤2: 映射分类到RSS源")
            print("=" * 70)

        try:
            mapping = self.category_mapper.map_categories_to_rss_sources(categories)

            log_msg = "✅ 分类映射完成:\n"
            for category_id, sources in list(mapping.items())[:5]:
                log_msg += f"  {category_id} → {', '.join(sources)}\n"

            if self.workflow_logger:
                self.workflow_logger.success(log_msg.strip())
            else:
                print(f"[成功] 映射完成:")
                for category_id, sources in list(mapping.items())[:5]:
                    print(f"  {category_id} → {', '.join(sources)}")

            return mapping

        except Exception as e:
            error_msg = f"❌ 分类映射失败: {e}"
            if self.workflow_logger:
                self.workflow_logger.error(error_msg)
            else:
                print(f"[失败] 映射失败: {e}")
            return {}

    def step2a_generate_keywords(
        self,
        categories: List[Dict[str, str]],
        use_ai: bool = True
    ) -> Dict[str, Dict[str, Any]]:
        """步骤2a：生成搜索关键词（用DeepSeek AI）"""
        if self.workflow_logger:
            self.workflow_logger.info("🤖 步骤2: 生成搜索关键词（DeepSeek AI）")
        else:
            print("\n" + "=" * 70)
            print("步骤2: 生成搜索关键词（DeepSeek AI）")
            print("=" * 70)

        try:
            keywords_config = self.category_mapper.generate_search_keywords_for_categories(
                categories,
                use_ai=use_ai
            )

            log_msg = "✅ 搜索关键词生成完成:\n"
            for category_id, config in list(keywords_config.items())[:5]:
                log_msg += f"  {category_id}\n"
                log_msg += f"    关键词: {config['niche']}\n"
                log_msg += f"    语言: {config['language']}\n"

            if self.workflow_logger:
                self.workflow_logger.success(log_msg.strip())
            else:
                print(f"[成功] 搜索关键词生成完成:")
                for category_id, config in list(keywords_config.items())[:5]:
                    print(f"  {category_id}")
                    print(f"    关键词: {config['niche']}")
                    print(f"    语言: {config['language']}")

            return keywords_config

        except Exception as e:
            error_msg = f"❌ 搜索关键词生成失败: {e}"
            if self.workflow_logger:
                self.workflow_logger.error(error_msg)
            else:
                print(f"[失败] 生成关键词失败: {e}")
            return {}

    def step3a_collect_with_smart_v3(
        self,
        keywords_config: Dict[str, Dict[str, Any]],
        articles_per_category: int
    ) -> List[Dict[str, Any]]:
        """步骤3a：使用智能采集器V3（XAI + Bright Data + AI改写）"""
        if self.workflow_logger:
            self.workflow_logger.info("🔍 步骤3: 智能采集V3批量采集")
        else:
            print("\n" + "=" * 70)
            print("步骤3: 智能采集V3批量采集")
            print("=" * 70)

        all_articles = []

        try:
            for category_id, config in keywords_config.items():
                category_name = config.get('category_name', category_id)
                category_desc = config.get('category_desc', f"{category_name} news and updates")
                max_articles = min(config.get('max_articles', 3), articles_per_category)

                log_msg = f"📂 采集分类: {category_id}\n"
                log_msg += f"   分类名称: {category_name}\n"
                log_msg += f"   分类描述: {category_desc}\n"
                log_msg += f"   目标: {max_articles}篇"

                if self.workflow_logger:
                    self.workflow_logger.info(log_msg)
                else:
                    print(f"\n采集分类: {category_id}")
                    print(f"  分类名称: {category_name}")
                    print(f"  分类描述: {category_desc}")
                    print(f"  目标: {max_articles}篇")

                try:
                    # 使用SmartCollectorV3的collect_by_category_with_keywords方法（只采集，不改写）
                    result = self.smart_collector.collect_by_category_with_keywords(
                        category_name=category_name,
                        category_desc=category_desc,
                        target_articles=max_articles
                    )

                    if 'error' in result:
                        raise Exception(result['error'])

                    # 获取采集的文章（原始内容）
                    articles = result.get('articles', [])

                    # 添加分类信息
                    for article in articles:
                        article["_category_id"] = category_id
                        article["_source_type"] = "smart_v3"

                    all_articles.extend(articles)

                    success_msg = f"  ✅ 成功采集 {len(articles)} 篇文章 (方式: {result.get('method', 'unknown')})"
                    if self.workflow_logger:
                        self.workflow_logger.success(success_msg)
                    else:
                        print(success_msg)

                except Exception as e:
                    error_msg = f"  ❌ 采集失败: {e}"
                    if self.workflow_logger:
                        self.workflow_logger.error(error_msg)
                    else:
                        print(error_msg)
                    logger.error(f"分类{category_id}采集失败: {e}", exc_info=True)

            success_msg = f"✅ 智能采集V3完成: 总共采集到 {len(all_articles)} 篇文章"
            if self.workflow_logger:
                self.workflow_logger.success(success_msg)
            else:
                print(f"\n[成功] 总共采集到{len(all_articles)}篇文章")

            self.stats["articles_collected"] = len(all_articles)
            return all_articles

        except Exception as e:
            error_msg = f"❌ 智能采集V3失败: {e}"
            if self.workflow_logger:
                self.workflow_logger.error(error_msg)
            else:
                print(f"[失败] 采集失败: {e}")
            logger.error(f"智能采集V3异常: {e}", exc_info=True)
            return []

    def step4_collect_articles(
        self,
        collection_plan: Dict[str, Any],
        target_audience: str
    ) -> List[Dict[str, Any]]:
        """步骤4：执行采集"""
        if self.workflow_logger:
            self.workflow_logger.info("📰 步骤4: 执行智能采集")
        else:
            print("\n" + "=" * 70)
            print("步骤4: 执行智能采集")
            print("=" * 70)

        all_articles = []

        try:
            for cat_plan in collection_plan["categories"]:
                category_id = cat_plan["category_id"]
                target_count = cat_plan["total_articles"]

                log_msg = f"📂 采集分类: {category_id} (目标{target_count}篇)"
                if self.workflow_logger:
                    self.workflow_logger.info(log_msg)
                else:
                    print(f"\n采集分类: {category_id} (目标{target_count}篇)")

                # 从对应的RSS源采集
                for source_category in cat_plan["source_categories"]:
                    articles = self.collector.collect_daily_articles(
                        category=source_category,
                        target_articles=min(5, target_count),  # 每个源最多5篇
                        target_audience=target_audience
                    )

                    # 添加分类信息
                    for article in articles:
                        article["_category_id"] = category_id
                        article["_source_category"] = source_category

                    all_articles.extend(articles)

                    if self.workflow_logger:
                        self.workflow_logger.info(f"  从 {source_category} 采集到 {len(articles)} 篇")
                    else:
                        print(f"  从 {source_category} 采集到 {len(articles)} 篇")

                    if len(all_articles) >= target_count:
                        break

            success_msg = f"✅ 采集完成: 总共采集到 {len(all_articles)} 篇文章"
            if self.workflow_logger:
                self.workflow_logger.success(success_msg)
            else:
                print(f"\n[成功] 总共采集到{len(all_articles)}篇文章")

            self.stats["articles_collected"] = len(all_articles)
            return all_articles

        except Exception as e:
            error_msg = f"❌ 文章采集失败: {e}"
            if self.workflow_logger:
                self.workflow_logger.error(error_msg)
            else:
                print(f"[失败] 采集失败: {e}")
            return []

    def step5_ai_rewrite(
        self,
        articles: List[Dict[str, Any]],
        target_audience: str
    ) -> List[Dict[str, Any]]:
        """步骤5：AI改写"""
        if self.workflow_logger:
            self.workflow_logger.info("🤖 步骤5: AI改写内容")
        else:
            print("\n" + "=" * 70)
            print("步骤5: AI改写内容")
            print("=" * 70)

        rewritten = []

        for idx, article in enumerate(articles[:20], 1):  # 限制20篇避免超时
            title = article.get('title', 'Unknown')[:50]
            log_msg = f"  改写 {idx}/{len(articles)}: {title}..."

            if self.workflow_logger:
                self.workflow_logger.info(log_msg)
            else:
                print(f"改写 {idx}/{len(articles)}: {title}...")

            try:
                processed = self.ai_processor.process_article(
                    article,
                    site_name=self.github_client.repo_name
                )

                if processed and processed.get('processed'):
                    rewritten.append(processed)
                    if self.workflow_logger:
                        self.workflow_logger.success(f"    ✅ 改写成功: {title}")
                    else:
                        print(f"  [成功]")
                else:
                    # 改写失败，使用原文
                    rewritten.append(article)
                    if self.workflow_logger:
                        self.workflow_logger.warning(f"    ⚠️ 改写失败，使用原文: {title}")
                    else:
                        print(f"  [失败] 使用原文")

            except Exception as e:
                if self.workflow_logger:
                    self.workflow_logger.error(f"    ❌ 改写异常: {e}")
                else:
                    print(f"  [异常] {e}")
                rewritten.append(article)

        success_msg = f"✅ AI改写完成: {len(rewritten)} 篇文章"
        if self.workflow_logger:
            self.workflow_logger.success(success_msg)
        else:
            print(f"\n[成功] 改写完成: {len(rewritten)}篇")

        self.stats["articles_rewritten"] = len(rewritten)
        return rewritten

    def step6_process_images(
        self,
        articles: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """步骤6：图片处理"""
        if self.workflow_logger:
            self.workflow_logger.info("🖼️ 步骤6: 图片处理 + R2上传")
        else:
            print("\n" + "=" * 70)
            print("步骤6: 图片处理 + R2上传")
            print("=" * 70)

        processed = []

        for idx, article in enumerate(articles, 1):
            title = article.get('title', 'Unknown')[:50]
            log_msg = f"处理 {idx}/{len(articles)}: {title}..."

            if self.workflow_logger:
                self.workflow_logger.info(log_msg)
            else:
                print(f"处理 {idx}/{len(articles)}: {title}...")

            try:
                images = article.get('images', [])

                if not images:
                    # 自动生成Unsplash封面图
                    if self.workflow_logger:
                        self.workflow_logger.info(f"    🎨 生成Unsplash封面图...")
                    else:
                        print(f"  生成Unsplash封面图...")

                    article_id = hashlib.md5(article['url'].encode()).hexdigest()[:8]

                    cover_keywords = self.ai_processor.generate_cover_keywords(
                        article.get('title', ''),
                        article.get('content', '')
                    )

                    cover_url = self.r2_uploader.generate_cover_image(
                        keywords=cover_keywords,
                        article_id=article_id
                    )

                    if cover_url:
                        article['images'] = [cover_url]
                        article['featuredImage'] = cover_url
                        if self.workflow_logger:
                            self.workflow_logger.success(f"    ✅ 封面图生成成功: {cover_url[:60]}...")
                        else:
                            print(f"    [成功] {cover_url[:60]}...")
                else:
                    # 上传到R2
                    if self.workflow_logger:
                        self.workflow_logger.info(f"    📤 上传{len(images)}张图片到R2...")
                    else:
                        print(f"  上传{len(images)}张图片...")

                    article_id = hashlib.md5(article['url'].encode()).hexdigest()[:8]

                    url_mapping = self.r2_uploader.upload_images(images[:3], article_id)

                    if url_mapping:
                        # 更新图片链接
                        content = article.get('content', '')
                        for original_url, r2_url in url_mapping.items():
                            content = content.replace(original_url, r2_url)

                        article['content'] = content

                        # 更新images数组
                        new_images = []
                        for img in article['images']:
                            if img in url_mapping:
                                new_images.append(url_mapping[img])
                            else:
                                new_images.append(img)

                        article['images'] = new_images

                        if self.workflow_logger:
                            self.workflow_logger.success(f"    ✅ 上传了{len(url_mapping)}张图片")
                        else:
                            print(f"    [成功] 上传了{len(url_mapping)}张")
                    else:
                        # 上传失败或所有图片质量不合格，使用Unsplash生成封面图
                        if self.workflow_logger:
                            self.workflow_logger.warning(f"    ⚠️ 图片上传失败或质量不合格，使用Unsplash生成封面图...")
                        else:
                            print(f"  [警告] 图片上传失败或质量不合格，使用Unsplash生成封面图...")

                        cover_keywords = self.ai_processor.generate_cover_keywords(
                            article.get('title', ''),
                            article.get('content', '')
                        )

                        cover_url = self.r2_uploader.generate_cover_image(
                            keywords=cover_keywords,
                            article_id=article_id
                        )

                        if cover_url:
                            article['images'] = [cover_url]
                            article['featuredImage'] = cover_url
                            if self.workflow_logger:
                                self.workflow_logger.success(f"    ✅ Unsplash封面图生成成功: {cover_url[:60]}...")
                            else:
                                print(f"    [成功] {cover_url[:60]}...")

                processed.append(article)

            except Exception as e:
                if self.workflow_logger:
                    self.workflow_logger.error(f"    ❌ 图片处理失败: {e}")
                else:
                    print(f"  [失败] {e}")
                processed.append(article)

        success_msg = f"✅ 图片处理完成: {len(processed)} 篇文章"
        if self.workflow_logger:
            self.workflow_logger.success(success_msg)
        else:
            print(f"\n[成功] 图片处理完成")

        self.stats["images_uploaded"] = len(processed)
        return processed

    def step7_push_to_github(self, articles: List[Dict[str, Any]]) -> int:
        """
        步骤7：推送到GitHub（使用JSON文件管理方式）

        新方式：所有文章数据存储在 frontend/lib/articles-data.json
        旧方式：已废弃（不再创建单独的Markdown文件）
        """
        if self.workflow_logger:
            self.workflow_logger.info("🚀 步骤7: 推送文章到JSON文件")
        else:
            print("\n" + "=" * 70)
            print("步骤7: 推送文章到JSON文件")
            print("=" * 70)

        try:
            # 创建文章JSON管理器
            json_manager = ArticlesJSONManager(self.github_client)

            # 推送文章到JSON文件
            if self.workflow_logger:
                self.workflow_logger.info(f"📦 准备推送 {len(articles)} 篇文章到 articles-data.json...")

            result = json_manager.push_articles_to_json(
                new_articles=articles,
                author="AI Assistant",
                skip_duplicates=True
            )

            if result["success"]:
                added_count = result["added"]
                skipped_count = result.get("skipped", 0)
                total_count = result.get("total", 0)

                success_msg = f"✅ 文章推送成功!\n"
                success_msg += f"  新增: {added_count} 篇\n"
                success_msg += f"  跳过重复: {skipped_count} 篇\n"
                success_msg += f"  总文章数: {total_count} 篇"

                if self.workflow_logger:
                    self.workflow_logger.success(success_msg)
                else:
                    print(f"[成功] {success_msg}")

                self.stats["github_pushed"] = added_count
                return added_count
            else:
                error_msg = f"❌ 文章推送失败: {result.get('error', 'Unknown error')}"
                if self.workflow_logger:
                    self.workflow_logger.error(error_msg)
                else:
                    print(f"[失败] {error_msg}")
                return 0

        except Exception as e:
            import traceback
            error_trace = traceback.format_exc()
            error_msg = f"❌ 推送异常: {e}"
            if self.workflow_logger:
                self.workflow_logger.error(error_msg)
            else:
                print(f"[失败] {error_msg}")
            logger.error(f"推送文章异常: {e}\n{error_trace}")
            return 0

    def _build_markdown(self, article: Dict[str, Any]) -> str:
        """构建Markdown内容"""
        title = article.get('title', 'Untitled')
        content = article.get('content', '')
        url = article.get('url', '')
        author = article.get('author', 'Admin')
        images = article.get('images', [])
        category_id = article.get('_category_id', 'general')

        # 安全处理featuredImage（如果没有图片则留空）
        featured_image = article.get('featuredImage', '')
        if not featured_image and images:
            featured_image = images[0]

        # 生成安全的excerpt（移除换行符和特殊字符）
        excerpt = content[:200].replace('\n', ' ').replace('\r', '').strip()
        if len(content) > 200:
            excerpt += '...'

        # 生成安全的YAML frontmatter
        frontmatter = f"""---
title: "{title.replace('"', '\\"')}"
date: {datetime.now().strftime('%Y-%m-%d')}
author: {author}
url: "{url}"
featuredImage: "{featured_image}"
excerpt: "{excerpt.replace('"', '\\"')}"
tags: ['technology', 'innovation']
category: {category_id}
---

"""

        return frontmatter + content + f"""

---

*本文由AI自动采集改写，来源: {url}*
"""

    def _success_result(self, pushed_count: int) -> Dict[str, Any]:
        """成功结果"""
        return {
            "success": True,
            "stats": self.stats,
            "pushed_count": pushed_count,
            "message": f"工作流完成: 推送了{pushed_count}篇文章"
        }

    def _fail_result(self, error_msg: str) -> Dict[str, Any]:
        """失败结果"""
        self.stats["errors"].append(error_msg)
        return {
            "success": False,
            "stats": self.stats,
            "error": error_msg,
            "message": f"工作流失败: {error_msg}"
        }

    def print_summary(self):
        """打印执行摘要"""
        print("\n" + "=" * 70)
        print("工作流执行摘要")
        print("=" * 70)
        print(f"处理的分类: {self.stats['categories_processed']}")
        print(f"采集的文章: {self.stats['articles_collected']}")
        print(f"AI改写的文章: {self.stats['articles_rewritten']}")
        print(f"图片处理: {self.stats['images_uploaded']}")
        print(f"GitHub推送: {self.stats['github_pushed']}")

        if self.stats["errors"]:
            print(f"\n错误: {', '.join(self.stats['errors'])}")

        print("=" * 70)


def main():
    """主函数 - 测试工作流"""
    print("GitHub文章自动更新系统 - 自动化工作流")
    print("=" * 70)

    # 从环境变量或配置读取
    github_token = config.github.token
    github_repo = config.github.repo
    github_email = config.github.email

    print(f"仓库: {github_repo}")
    print(f"邮箱: {github_email}")

    # 创建工作流管理器
    workflow = AutoWorkflowManager(
        github_token=github_token,
        github_repo=github_repo,
        github_email=github_email
    )

    # 执行工作流（默认使用智能采集V3 + DeepSeek AI）
    result = workflow.run_daily_workflow(
        articles_per_category=3,  # 测试用3篇
        target_audience=config.deepseek.target_audience,
        use_smart_collection=True,  # 使用智能采集V3（推荐）
        use_ai_keywords=True   # 使用DeepSeek AI生成关键词（推荐）
    )

    # 打印摘要
    workflow.print_summary()

    # 返回结果
    return result["success"]


if __name__ == "__main__":
    try:
        success = main()
        sys.exit(0 if success else 1)
    except Exception as e:
        print(f"\n[异常] 工作流执行失败: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
