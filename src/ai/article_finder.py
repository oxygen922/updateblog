"""
AI智能文章源发现器 - 使用DeepSeek AI分析网站并推荐文章源
"""
import requests
import json
import re
from typing import Dict, List, Any, Optional
from pathlib import Path

from ..utils.logger import get_logger
from ..utils.config import config

logger = get_logger()


class ArticleFinderAI:
    """AI文章源发现器"""

    def __init__(self, api_key: str = None):
        """
        初始化AI文章发现器

        Args:
            api_key: DeepSeek API密钥
        """
        self.api_key = api_key or config.deepseek.api_key

        # 延迟导入openai，避免启动时导入失败
        try:
            from openai import OpenAI
            self.OpenAI = OpenAI
            self.client_imported = True
        except ImportError:
            self.OpenAI = None
            self.client_imported = False
            logger.warning("openai包未安装，将使用预设推荐")

        if self.client_imported:
            self.client = self.OpenAI(
                api_key=self.api_key,
                base_url=config.deepseek.base_url
            )
            logger.info("AI文章发现器初始化完成（使用DeepSeek）")
        else:
            self.client = None
            logger.warning("AI文章发现器初始化完成（使用预设推荐）")

    def analyze_site_categories(
        self,
        site_name: str,
        site_description: str,
        categories: List[Dict[str, str]]
    ) -> Dict[str, Any]:
        """
        分析网站分类，为每个分类推荐文章源

        Args:
            site_name: 网站名称
            site_description: 网站描述
            categories: 分类列表

        Returns:
            分析结果，包含每个分类的推荐文章源
        """
        logger.info(f"开始分析网站: {site_name}")

        # 检查是否可以使用AI
        if not self.client_imported or not self.api_key:
            logger.warning("DeepSeek未配置，使用智能预设推荐")
            return self._get_fallback_recommendations(categories)

        # 构建分析Prompt
        prompt = self._build_analysis_prompt(
            site_name, site_description, categories
        )

        try:
            # 调用DeepSeek API
            response = self.client.chat.completions.create(
                model="deepseek-chat",
                messages=[
                    {
                        "role": "system",
                        "content": "你是一个专业的SEO和内容策略专家，擅长为网站找到高质量的文章来源。"
                    },
                    {
                        "role": "user",
                        "content": prompt
                    }
                ],
                temperature=0.7,
                max_tokens=4000
            )

            # 解析AI响应
            result = self._parse_ai_response(
                response.choices[0].message.content,
                categories
            )

            logger.success(f"AI分析完成: {site_name}")
            return result

        except Exception as e:
            logger.error(f"AI分析失败: {e}，使用预设推荐")
            return self._get_fallback_recommendations(categories)

    def _build_analysis_prompt(
        self,
        site_name: str,
        site_description: str,
        categories: List[Dict[str, str]]
    ) -> str:
        """
        构建分析Prompt

        Args:
            site_name: 网站名称
            site_description: 网站描述
            categories: 分类列表

        Returns:
            Prompt字符串
        """
        categories_info = "\n".join([
            f"- {cat.get('name')} ({cat.get('id')}): {cat.get('description', '')}"
            for cat in categories
        ])

        prompt = f"""我需要为一个网站找相关的文章来源。

**网站信息**：
- 名称：{site_name}
- 描述：{site_description}

**网站分类**：
{categories_info}

**任务**：
为每个分类推荐5-10个高质量的文章来源网站或博客。

**要求**：
1. 文章来源必须与该分类主题高度相关
2. 优先推荐知名的、权威的网站
3. 考虑英文和中文网站
4. 文章来源应该是真实存在的网站
5. 提供网站的完整URL格式

**输出格式**：
请严格按照以下JSON格式输出：

```json
{{
  "category_1": {{
    "category_name": "分类名称",
    "recommended_sources": [
      {{
        "name": "网站名称",
        "url_pattern": "https://example.com/articles/",
        "description": "为什么推荐这个来源",
        "article_type": "博客/新闻/教程等"
      }}
    ]
  }}
}}
```

请开始分析：
"""

        return prompt

    def _parse_ai_response(
        self,
        ai_response: str,
        categories: List[Dict[str, str]]
    ) -> Dict[str, Any]:
        """
        解析AI响应

        Args:
            ai_response: AI返回的内容
            categories: 原始分类列表

        Returns:
            解析后的结果
        """
        import json
        import re

        try:
            # 尝试提取JSON
            json_match = re.search(r'```json\s*(.*?)\s*```', ai_response, re.DOTALL)
            if json_match:
                json_str = json_match.group(1)
            else:
                # 尝试直接解析整个响应
                json_str = ai_response

            result = json.loads(json_str)

            # 格式化结果
            formatted = {}
            for category_id, recommendations in result.items():
                formatted[category_id] = {
                    "category_id": category_id,
                    "recommendations": recommendations.get("recommended_sources", [])
                }

            return formatted

        except Exception as e:
            logger.error(f"解析AI响应失败: {e}")
            return self._get_fallback_recommendations(categories)

    def _get_fallback_recommendations(
        self,
        categories: List[Dict[str, str]]
    ) -> Dict[str, Any]:
        """
        获取备用推荐方案

        Args:
            categories: 分类列表

        Returns:
            默认推荐
        """
        # 基于分类ID的默认推荐
        fallback_map = {
            "travel": [
                {"name": "Nomadic Matt", "url_pattern": "https://www.nomadicmatt.com/travel-guides/", "description": "知名旅游博客"},
                {"name": "Migrationology", "url_pattern": "https://migrationology.com/", "description": "专业旅游指南"},
            ],
            "fitness": [
                {"name": "Bodybuilding.com", "url_pattern": "https://www.bodybuilding.com/", "description": "健身权威网站"},
                {"name": "Nerd Fitness", "url_pattern": "https://www.nerdfitness.com/", "description": "通俗健身博客"},
            ],
            "tech": [
                {"name": "TechCrunch", "url_pattern": "https://techcrunch.com/", "description": "科技新闻"},
                {"name": "Hacker News", "url_pattern": "https://news.ycombinator.com/", "description": "技术社区"},
            ]
        }

        result = {}
        for category in categories:
            category_id = category.get("id", "")

            # 根据分类ID匹配推荐
            recommendations = []
            for key, sources in fallback_map.items():
                if key in category_id.lower():
                    recommendations = sources
                    break

            # 如果没有匹配，使用通用推荐
            if not recommendations:
                recommendations = [
                    {"name": "Medium", "url_pattern": "https://medium.com/", "description": "通用文章平台"},
                    {"name": "Reddit", "url_pattern": "https://www.reddit.com/", "description": "社区讨论"}
                ]

            result[category_id] = {
                "category_id": category_id,
                "recommendations": recommendations
            }

        return result

    def generate_article_urls(
        self,
        source_name: str,
        url_pattern: str,
        category: str,
        count: int = 5
    ) -> List[str]:
        """
        根据网站模式生成可能的文章URL

        Args:
            source_name: 网站名称
            url_pattern: URL模式
            category: 分类
            count: 生成数量

        Returns:
            URL列表
        """
        # 这里可以使用多种策略：
        # 1. 基于sitemap解析
        # 2. 使用搜索API
        # 3. AI生成URL模式

        # 简化版本：返回推荐的URL格式
        logger.info(f"为 {source_name} 生成文章URL推荐")

        return [
            f"{url_pattern}example-article-{i+1}"
            for i in range(count)
        ]
