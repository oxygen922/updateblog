"""
文章JSON管理器 - 管理 frontend/lib/articles-data.json

新的文章管理方式：
- 所有文章数据存储在 frontend/lib/articles-data.json
- 不再创建单独的Markdown文件
- 分类必须大写：SMARTPHONES, LAPTOPS, TABLETS等

文章结构：
{
    "slug": "article-unique-url",
    "title": "Article Title",
    "date": "2026-05-11",
    "category": "SMARTPHONES",
    "tags": ["review", "iphone", "2026"],
    "author": "Author Name",
    "featuredImage": "image_url",
    "excerpt": "Brief summary...",
    "content": "# Markdown Content"
}
"""

import json
import re
from typing import Dict, Any, List, Optional
from datetime import datetime
from pathlib import Path

from ..github.client import GitHubClient
from ..utils.logger import get_logger

logger = get_logger()


# 支持的分类（必须大写）
SUPPORTED_CATEGORIES = {
    # 标准分类ID
    "smartphones": "SMARTPHONES",      # 智能手机
    "laptops": "LAPTOPS",              # 笔记本电脑
    "tablets": "TABLETS",              # 平板电脑
    "audio": "AUDIO",                  # 音频设备
    "wearables": "WEARABLES",          # 可穿戴设备
    "smarthome": "SMARTHOME",          # 智能家居
    "gaming": "GAMING",                # 游戏设备
    "hometech": "HOMETECH",            # 智能科技
    "software": "SOFTWARE",            # 软件
    "reviews": "REVIEWS",              # 评测
    "news": "NEWS",                    # 新闻

    # 默认分类ID映射 (category-1 到 category-7)
    "category1": "SMARTPHONES",        # category-1 → Smartphones
    "category2": "LAPTOPS",            # category-2 → Laptops
    "category3": "WEARABLES",          # category-3 → Wearables
    "category4": "HOMETECH",           # category-4 → Home Tech
    "category5": "SOFTWARE",           # category-5 → Software
    "category6": "REVIEWS",            # category-6 → Reviews
    "category7": "NEWS",               # category-7 → News

    # 带连字符的格式
    "category-1": "SMARTPHONES",
    "category-2": "LAPTOPS",
    "category-3": "WEARABLES",
    "category-4": "HOMETECH",
    "category-5": "SOFTWARE",
    "category-6": "REVIEWS",
    "category-7": "NEWS",

    # 默认回退
    "general": "SMARTPHONES",
    "default": "SMARTPHONES",
}


class ArticlesJSONManager:
    """文章JSON管理器"""

    def __init__(self, github_client: GitHubClient):
        """
        初始化管理器

        Args:
            github_client: GitHub客户端
        """
        self.github_client = github_client
        self.json_file_path = "frontend/lib/articles-data.json"

    def read_existing_articles(self) -> List[Dict[str, Any]]:
        """
        读取现有的文章数据

        Returns:
            现有文章列表
        """
        try:
            content = self.github_client.get_file_content(self.json_file_path)

            if content:
                data = json.loads(content)
                articles = data if isinstance(data, list) else data.get("articles", [])
                logger.info(f"读取现有文章: {len(articles)} 篇")
                return articles
            else:
                logger.warning("文章数据文件不存在或为空，返回空列表")
                return []

        except Exception as e:
            logger.warning(f"读取文章数据失败: {e}，返回空列表")
            return []

    def convert_category_to_uppercase(self, category: str) -> str:
        """
        将分类ID转换为大写格式

        Args:
            category: 原始分类ID（如：smartphones, laptops）

        Returns:
            大写分类（如：SMARTPHONES, LAPTOPS）
        """
        category_lower = category.lower().replace("-", "").replace("_", "")
        return SUPPORTED_CATEGORIES.get(category_lower, "SMARTPHONES")

    def generate_slug(self, title: str, date_str: str = None) -> str:
        """
        生成文章URL slug

        Args:
            title: 文章标题
            date_str: 日期字符串（可选）

        Returns:
            URL slug
        """
        # 移除特殊字符，保留字母、数字、连字符
        slug = title.lower()
        slug = re.sub(r'[^\w\s-]', '', slug)
        slug = re.sub(r'[-\s]+', '-', slug)
        slug = slug.strip('-')

        # 限制长度
        if len(slug) > 60:
            slug = slug[:60].rstrip('-')

        return slug

    def generate_excerpt(self, content: str, max_length: int = 200) -> str:
        """
        生成文章摘要

        Args:
            content: 文章内容
            max_length: 最大长度

        Returns:
            摘要文本
        """
        # 移除Markdown标记
        excerpt = re.sub(r'#+\s*', '', content)  # 移除标题标记
        excerpt = re.sub(r'\*+', '', excerpt)     # 移除加粗/斜体
        excerpt = re.sub(r'\[.+\]\(.+\)', '', excerpt)  # 移除链接
        excerpt = excerpt.replace('\n', ' ').strip()  # 移除换行

        # 截断
        if len(excerpt) > max_length:
            excerpt = excerpt[:max_length].strip()
            # 找到最后一个完整单词
            last_space = excerpt.rfind(' ')
            if last_space > max_length * 0.8:  # 如果在80%位置，就在那里截断
                excerpt = excerpt[:last_space]
            excerpt += '...'

        return excerpt

    def format_article_to_json(
        self,
        article: Dict[str, Any],
        author: str = "AI Assistant"
    ) -> Dict[str, Any]:
        """
        将采集的文章格式化为JSON格式

        Args:
            article: 采集的文章数据
            author: 作者名称

        Returns:
            格式化后的文章JSON
        """
        # 获取基本信息
        title = article.get('title', 'Untitled Article')
        content = article.get('content', '')
        images = article.get('images', [])
        category_id = article.get('_category_id', 'smartphones')

        # 生成slug
        slug = self.generate_slug(title)

        # 生成日期（优先使用原始文章的日期）
        if article.get('date'):
            # 如果原文章有日期字段，使用它
            date_str = article.get('date')
        elif article.get('publishedDate'):
            # 尝试使用publishedDate
            from dateutil import parser
            try:
                dt = parser.parse(article.get('publishedDate'))
                date_str = dt.strftime('%Y-%m-%d')
            except:
                date_str = datetime.now().strftime('%Y-%m-%d')
        else:
            # 默认使用今天日期
            date_str = datetime.now().strftime('%Y-%m-%d')

        # 转换分类为大写
        category_upper = self.convert_category_to_uppercase(category_id)

        # 生成标签
        tags = []
        if category_id:
            tags.append(category_id.lower())
        # 从标题提取关键词作为标签
        title_words = re.findall(r'\b\w{4,}\b', title.lower())
        tags.extend(title_words[:3])
        # 去重并限制数量
        tags = list(set(tags))[:5]

        # 获取特色图片
        featured_image = article.get('featuredImage', '')
        if not featured_image and images:
            featured_image = images[0]

        # 生成摘要
        excerpt = self.generate_excerpt(content)

        # 构建JSON对象
        article_json = {
            "slug": slug,
            "title": title,
            "date": date_str,
            "category": category_upper,
            "tags": tags,
            "author": author,
            "featuredImage": featured_image,
            "excerpt": excerpt,
            "content": content
        }

        return article_json

    def check_duplicate_by_slug(self, existing_articles: List[Dict], slug: str) -> bool:
        """
        检查文章slug是否已存在

        Args:
            existing_articles: 现有文章列表
            slug: 文章slug

        Returns:
            是否重复
        """
        return any(article.get('slug') == slug for article in existing_articles)

    def push_articles_to_json(
        self,
        new_articles: List[Dict[str, Any]],
        author: str = "AI Assistant",
        skip_duplicates: bool = True
    ) -> Dict[str, Any]:
        """
        推送新文章到JSON文件

        Args:
            new_articles: 新文章列表（采集格式）
            author: 作者名称
            skip_duplicates: 是否跳过重复文章

        Returns:
            推送结果统计
        """
        logger.info(f"准备推送 {len(new_articles)} 篇文章到JSON文件")

        # 读取现有文章
        existing_articles = self.read_existing_articles()

        # 格式化新文章
        formatted_articles = []
        skipped_count = 0

        for article in new_articles:
            try:
                # 格式化为JSON
                article_json = self.format_article_to_json(article, author)

                # 检查重复
                if skip_duplicates and self.check_duplicate_by_slug(existing_articles, article_json['slug']):
                    logger.debug(f"跳过重复文章: {article_json['title']}")
                    skipped_count += 1
                    continue

                formatted_articles.append(article_json)

            except Exception as e:
                logger.warning(f"格式化文章失败: {e}")
                continue

        # 合并文章列表
        all_articles = existing_articles + formatted_articles

        # 按日期倒序排序（最新的在前）
        all_articles.sort(key=lambda x: x.get('date', ''), reverse=True)

        # 转换为JSON字符串
        json_content = json.dumps(all_articles, ensure_ascii=False, indent=2)

        # 推送到GitHub
        files_to_push = {
            self.json_file_path: json_content
        }

        commit_message = f"📰 Update articles-data.json: +{len(formatted_articles)} articles ({datetime.now().strftime('%Y-%m-%d')})"

        try:
            success = self.github_client.create_commit(
                message=commit_message,
                files=files_to_push
            )

            if success:
                logger.success(f"✅ 文章推送成功: {len(formatted_articles)} 篇新文章已添加")

                return {
                    "success": True,
                    "added": len(formatted_articles),
                    "skipped": skipped_count,
                    "total": len(all_articles)
                }
            else:
                logger.error("❌ 文章推送失败")
                return {
                    "success": False,
                    "error": "GitHub推送失败"
                }

        except Exception as e:
            logger.error(f"❌ 文章推送异常: {e}")
            return {
                "success": False,
                "error": str(e)
            }


# 便捷函数
def push_articles_to_json(
    github_client: GitHubClient,
    articles: List[Dict[str, Any]],
    author: str = "AI Assistant"
) -> Dict[str, Any]:
    """
    便捷函数：推送文章到JSON文件

    Args:
        github_client: GitHub客户端
        articles: 文章列表
        author: 作者名称

    Returns:
        推送结果
    """
    manager = ArticlesJSONManager(github_client)
    return manager.push_articles_to_json(articles, author)
