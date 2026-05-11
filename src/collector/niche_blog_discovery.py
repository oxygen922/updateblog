"""
领域博客发现器 - 用DeepSeek AI搜索特定领域的博客

流程：
1. 用DeepSeek AI搜索特定领域的博客
2. 返回博客URL列表
"""
import re
from typing import List, Dict, Any
from ..ai.deepseek_client import DeepSeekClient
from ..utils.logger import get_logger

logger = get_logger()


class NicheBlogDiscovery:
    """领域博客发现器 - 用AI搜索特定领域的博客"""

    def __init__(self):
        self.deepseek = DeepSeekClient()
        logger.info("领域博客发现器初始化完成")

    def discover_blogs_by_niche(
        self,
        niche: str,
        language: str = "中文",
        max_blogs: int = 20
    ) -> List[Dict[str, Any]]:
        """
        用DeepSeek AI搜索特定领域的博客

        Args:
            niche: 领域关键词（如"AI医疗"、"跨境电商"）
            language: 语言（中文、英文等）
            max_blogs: 最多返回多少个博客

        Returns:
            博客列表：[{name, url, description, focus_area}]
        """
        try:
            logger.info(f"用DeepSeek AI搜索博客：{niche}（{language}）")

            # 构建AI提示词
            prompt = f"""你是一个专业的博客搜索引擎。请搜索关于"{niche}"领域的{language}博客。

**要求**：
1. 找到最权威、最活跃的{niche}博客
2. 优先选择经常更新内容的博客（每周至少1-2篇新文章）
3. 包含独立博客、媒体网站、专业论坛
4. 排除大型门户（除非有专门的{niche}栏目）

**返回格式**：
直接返回博客列表，每行一个，格式如下：
博客名称 | 首页URL | 一句话描述 | 专注领域

**示例**：
AI科技评论 | https://example.com/ai-tech | 深度AI分析文章 | AI技术
智能医疗观察 | https://www.medical-ai.com/blog | 医疗AI行业新闻 | AI医疗

**搜索范围**：
- 科技媒体（如36氪、虎嗅、极客公园等{niche}栏目）
- 专业博客（独立作者、行业专家）
- 社区论坛（如Reddit、Hacker News的{niche}板块）
- 学术机构（大学、研究机构的博客）

请开始搜索{niche}领域的{language}博客（最多{max_blogs}个）："""

            # 调用DeepSeek AI
            response = self.deepseek.chat(
                prompt,
                max_tokens=3000,
                temperature=0.7
            )

            if not response:
                logger.error("DeepSeek AI返回空响应")
                return []

            # 解析AI响应
            blogs = self._parse_ai_response(response)

            logger.success(f"AI发现{len(blogs)}个博客")
            return blogs[:max_blogs]

        except Exception as e:
            logger.error(f"AI搜索博客失败: {e}")
            return []

    def _parse_ai_response(self, response: str) -> List[Dict[str, Any]]:
        """解析AI返回的博客列表"""
        try:
            blogs = []

            for line in response.split('\n'):
                line = line.strip()

                # 跳过空行和说明文字
                if not line or line.startswith('#') or line.startswith('//'):
                    continue

                # 解析格式：博客名称 | URL | 描述 | 领域
                if '|' in line:
                    parts = [p.strip() for p in line.split('|')]

                    if len(parts) >= 2:
                        name = parts[0]
                        url = parts[1]
                        description = parts[2] if len(parts) > 2 else ""
                        focus_area = parts[3] if len(parts) > 3 else ""

                        # 验证URL格式
                        if url.startswith('http'):
                            blogs.append({
                                'name': name,
                                'url': url,
                                'description': description,
                                'focus_area': focus_area
                            })

            return blogs

        except Exception as e:
            logger.error(f"解析AI响应失败: {e}")
            return []

    def extract_blog_article_urls(
        self,
        blog_url: str,
        max_articles: int = 20
    ) -> List[Dict[str, Any]]:
        """
        从博客首页提取文章（简化版：直接返回博客首页URL作为文章）

        Args:
            blog_url: 博客首页URL
            max_articles: 最多提取多少个URL

        Returns:
            文章列表（简化为博客本身）
        """
        try:
            logger.info(f"将博客作为文章源: {blog_url}")

            # 简化处理：将博客首页URL作为文章URL
            # 后续会用Bright Data的fetch_article()采集
            return [{
                'url': blog_url,
                'title': f"博客首页: {blog_url}",
                'description': "从博客首页提取文章"
            }]

        except Exception as e:
            logger.error(f"处理博客URL失败: {e}")
            return []


# 全局实例
_niche_discovery = None

def get_niche_discovery() -> NicheBlogDiscovery:
    """获取领域博客发现器实例"""
    global _niche_discovery
    if _niche_discovery is None:
        _niche_discovery = NicheBlogDiscovery()
    return _niche_discovery
