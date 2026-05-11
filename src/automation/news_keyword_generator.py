"""
资讯网站关键词生成器 - 针对新闻和热点话题

与学术搜索不同，资讯网站需要：
- 具体的产品（iPhone 16, Tesla Model Y）
- 具体的事件（WWDC 2024, Google I/O）
- 具体的公司新闻（Apple earnings Q1）
- 具体的评测和对比（Samsung S24 vs iPhone 15）
"""
from typing import Dict, List
from datetime import datetime, timedelta

from ..ai.deepseek_client import DeepSeekClient
from ..utils.logger import get_logger

logger = get_logger()


class NewsKeywordGenerator:
    """资讯网站关键词生成器"""

    def __init__(self):
        self.deepseek = DeepSeekClient()

        # 当前热门话题和产品（2026年）
        self.hot_topics_2026 = {
            "AI": [
                "GPT-5 features and capabilities",
                "OpenAI GPT-5 enterprise adoption",
                "AI regulation enforcement 2026",
                "Microsoft Copilot 2026 updates",
                "Google Gemini 2 Ultra release"
            ],
            "Smartphones": [
                "iPhone 18 Pro Max leaks 2026",
                "Samsung Galaxy S26 Ultra specs",
                "Google Pixel 10 Pro announcement",
                "OnePlus Open 3 review",
                "Xiaomi 16 Ultra camera"
            ],
            "Technology": [
                "Apple Vision Pro 2 release date",
                "NVIDIA RTX 6090 benchmarks",
                "Intel Core Ultra 2 performance",
                "AMD Ryzen 10000 series",
                "Apple M5 chip announcement"
            ],
            "Computing": [
                "MacBook Pro M5 review",
                "Dell XPS 2026 lineup",
                "Lenovo ThinkPad X1 Carbon 2026",
                "Surface Pro 12 features",
                "ASUS ROG 2026 gaming laptops"
            ],
            "Automotive": [
                "Tesla Model 2 release 2026",
                "Tesla Full Self-Driving regulatory approval",
                "BYD expansion 2026",
                "Ford EV lineup 2026",
                "Apple Car project update"
            ],
            "Gaming": [
                "Nintendo Switch 2 release 2026",
                "PS6 announcement rumors",
                "Xbox Next generation leaks",
                "Steam Deck 2 specifications",
                "PlayStation 6 launch date"
            ]
        }

    def generate_news_keywords(
        self,
        category: str,
        category_desc: str,
        days_back: int = 7
    ) -> List[str]:
        """
        为资讯网站分类生成新闻搜索关键词

        Args:
            category: 分类名称（如"人工智能"、"智能手机"）
            category_desc: 分类描述
            days_back: 回溯天数

        Returns:
            搜索关键词列表（5-10个具体关键词）
        """
        logger.info(f"为分类 '{category}' 生成资讯关键词")

        # 计算日期范围（包含年份）
        end_date = datetime.now()
        start_date = end_date - timedelta(days=days_back)
        current_year = end_date.year
        date_range = f"{start_date.strftime('%B %d')} to {end_date.strftime('%B %d')} {current_year}"

        # 使用AI生成具体的关键词
        prompt = f"""你是一个专业的科技新闻记者。请为以下资讯网站分类生成具体的新闻搜索关键词。

**分类名称**: {category}
**分类描述**: {category_desc}
**当前时间**: {end_date.strftime('%B %d, %Y')}（重要：必须使用当前年份）
**时间范围**: {date_range}（最近{days_back}天的新闻）

**要求**：
1. 生成5-8个具体的新闻搜索关键词
2. 关键词必须是具体的、时效性的、有新闻价值的
3. 必须包含当前年份（{current_year}）确保时效性
4. 包含：产品名、公司名、事件名、评测、发布等
5. 必须是英文（因为国际新闻更多）
6. 避免学术词汇，使用新闻术语
7. 格式：每个关键词一行

**参考示例（2026年5月）**：

分类: "Smartphones" → 关键词:
- iPhone 18 Pro Max leaks May 2026
- Samsung Galaxy S26 Ultra features announcement
- Google Pixel 10 Pro release date May 2026
- OnePlus Open 3 review May 2026
- Apple iPhone sales Q2 2026

分类: "Artificial Intelligence" → 关键词:
- GPT-5 official release announcement May 2026
- OpenAI GPT-5 enterprise adoption milestone
- Microsoft Copilot 2026 update May {date_range}
- AI regulation implementation May 2026
- NVIDIA AI chips production 2026

请为分类 "{category}" 生成关键词:"""

        try:
            # 调用DeepSeek AI生成关键词
            response = self.deepseek.chat(
                prompt=prompt,
                temperature=0.7,
                max_tokens=500
            )

            if response:
                # 解析关键词
                keywords = []
                for line in response.split('\n'):
                    line = line.strip()
                    # 移除可能的编号前缀
                    line = line.lstrip('-*•0123456789.')
                    line = line.strip()

                    if line and len(line) > 10:
                        keywords.append(line)

                if keywords:
                    logger.success(f"AI生成 {len(keywords)} 个资讯关键词")
                    return keywords

            # 如果AI生成失败，使用预设热点话题
            logger.warning("AI生成失败，使用预设热点话题")
            return self._get_hot_topics(category, days_back)

        except Exception as e:
            logger.error(f"生成资讯关键词失败: {e}")
            return self._get_hot_topics(category, days_back)

    def _get_hot_topics(self, category: str, days_back: int) -> List[str]:
        """
        获取预设的热点话题

        Args:
            category: 分类名称
            days_back: 回溯天数

        Returns:
            热点话题关键词列表
        """
        # 映射分类到预设话题
        category_mapping = {
            "人工智能": "AI",
            "artificial intelligence": "AI",
            "ai": "AI",
            "智能手机": "Smartphones",
            "smartphones": "Smartphones",
            "手机": "Smartphones",
            "科技": "Technology",
            "technology": "Technology",
            "电脑": "Computing",
            "computing": "Computing",
            "汽车": "Automotive",
            "automotive": "Automotive",
            "游戏": "Gaming",
            "gaming": "Gaming"
        }

        # 查找匹配的分类
        matched_key = None
        for key, value in category_mapping.items():
            if key.lower() in category.lower():
                matched_key = value
                break

        if not matched_key:
            matched_key = "Technology"  # 默认

        # 获取该分类的热点话题（2026年）
        hot_topics = self.hot_topics_2026.get(matched_key, [])

        # 添加当前年份（2026）
        end_date = datetime.now()
        current_year = end_date.year

        keywords_with_date = []
        for topic in hot_topics[:5]:  # 取前5个
            keywords_with_date.append(f"{topic} {current_year}")

        logger.info(f"使用预设热点话题: {matched_key} ({current_year})")
        return keywords_with_date


def test_news_keyword_generator():
    """测试资讯关键词生成器"""
    print("=" * 70)
    print("测试资讯网站关键词生成器")
    print("=" * 70)

    generator = NewsKeywordGenerator()

    # 测试分类
    test_categories = [
        {"id": "ai", "name": "Artificial Intelligence", "slug": "ai", "description": "AI and machine learning news"},
        {"id": "smartphones", "name": "Smartphones", "slug": "smartphones", "description": "Mobile phone reviews and news"},
        {"id": "tech", "name": "Technology", "slug": "tech", "description": "Latest technology news"}
    ]

    for category in test_categories:
        print(f"\n{'='*70}")
        print(f"分类: {category['name']}")
        print(f"描述: {category['description']}")
        print(f"{'='*70}")

        keywords = generator.generate_news_keywords(
            category=category['name'],
            category_desc=category['description'],
            days_back=7
        )

        print(f"\n生成的 {len(keywords)} 个资讯关键词:")
        for idx, keyword in enumerate(keywords, 1):
            print(f"  {idx}. {keyword}")

    return True


if __name__ == "__main__":
    try:
        success = test_news_keyword_generator()
        print("\n测试" + ("成功" if success else "失败"))
    except Exception as e:
        print(f"\n测试异常: {e}")
        import traceback
        traceback.print_exc()
