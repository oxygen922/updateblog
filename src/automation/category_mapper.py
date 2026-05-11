"""
分类映射器 - 将网站分类映射到搜索关键词（资讯网站优化版）

功能：
1. 针对资讯网站生成具体的新闻搜索关键词
2. 用DeepSeek AI生成时效性的、有新闻价值的关键词
3. 支持Deep Lookup批量采集
4. 保留RSS源映射作为降级方案
"""
from typing import Dict, List, Any, Optional
import re

from ..collector.multi_source_collector import ArticleSourceDiscovery
from ..ai.deepseek_client import DeepSeekClient
from ..automation.news_keyword_generator import NewsKeywordGenerator
from ..utils.logger import get_logger

logger = get_logger()


class CategoryMapper:
    """分类映射器 - 网站 → 搜索关键词（DeepSeek AI） + RSS源（降级）"""

    def __init__(self):
        """初始化映射器"""
        self.discovery = ArticleSourceDiscovery()
        self.deepseek = DeepSeekClient()  # 添加DeepSeek AI客户端
        self.news_keyword_generator = NewsKeywordGenerator()  # 添加资讯关键词生成器

        # 中英文分类关键词映射 - 电子产品资讯博客
        self.category_keywords = {
            "technology": ["科技", "技术", "数码", "电子", "编程", "开发", "软件", "硬件", "互联网", "AI",
                           "tech", "technology", "digital", "electronics", "programming", "software", "hardware"],
            "smartphones": ["手机", "平板", "智能机", "安卓", "苹果", "华为", "小米", "OPPO", "vivo", "三星", "iPhone", "Android", "iOS",
                           "phone", "smartphone", "mobile", "android", "ios", "iphone", "samsung", "huawei", "xiaomi"],
            "computing": ["电脑", "笔记本", "台式机", "PC", "硬件", "显卡", "CPU", "内存", "MacBook", "ThinkPad", "外设", "显示器",
                         "computer", "laptop", "pc", "desktop", "hardware", "gpu", "cpu", "ram", "monitor"],
            "laptops": ["笔记本", "笔记本电脑", "轻薄本", "游戏本", "商务本", "MacBook", "ThinkPad", "戴尔", "华硕",
                       "laptop", "notebook", "ultrabook", "macbook", "thinkpad", "dell", "asus", "hp", "lenovo"],
            "ai": ["人工智能", "AI", "机器学习", "深度学习", "神经网络", "智能", "自动化",
                  "ai", "artificial intelligence", "machine learning", "deep learning", "neural network", "automation"],
            "innovation": ["创新", "创业", "初创", "投资", "融资", "商业", "企业",
                          "innovation", "startup", "investment", "funding", "business"],
            "gaming": ["游戏", "电竞", "主机", "Steam", "游戏机", "PS5", "Xbox", "Switch", "外设", "键盘", "鼠标",
                      "gaming", "games", "esports", "console", "ps5", "xbox", "switch", "steam", "peripheral"],
            "science": ["科学", "研究", "发现", "实验", "物理", "化学", "生物",
                       "science", "research", "discovery", "experiment", "physics", "chemistry", "biology"],
            "business": ["商业", "财经", "经济", "金融", "市场", "股票",
                        "business", "finance", "economy", "market", "stock", "trading"],
            "automotive": ["汽车", "电动车", "新能源车", "自动驾驶", "特斯拉", "车机", "智能汽车",
                          "car", "automotive", "ev", "electric vehicle", "tesla", "autonomous driving", "smart car"],
            "photography": ["摄影", "相机", "镜头", "单反", "微单", "索尼", "佳能", "尼康", "富士", "拍摄", "器材",
                           "photography", "camera", "lens", "dslr", "mirrorless", "sony", "canon", "nikon", "fujifilm"],
            "wearables": ["智能手表", "手环", "穿戴", "手表", "Apple Watch", "华为手表", "小米手环", "智能穿戴", "健康",
                         "wearable", "smartwatch", "fitness tracker", "apple watch", "smart band", "health tracker"],
            "audio": ["音频", "耳机", "音箱", "音响", "蓝牙耳机", "降噪", "索尼", "Bose", "铁三角", "音乐",
                     "audio", "sound", "headphone", "earphone", "speaker", "bluetooth", "noise cancelling", "sony", "bose"],
            "smart-home": ["家电", "智能家居", "电器", "扫地机器人", "空气净化器", "智能家电", "生活电器", "厨电",
                          "smart home", "home automation", "appliance", "robot vacuum", "air purifier", "smart device"]
        }

        logger.info("分类映射器初始化完成（DeepSeek AI + RSS降级）")

    def map_categories_to_rss_sources(
        self,
        site_categories: List[Dict[str, str]]
    ) -> Dict[str, List[str]]:
        """
        将网站分类映射到RSS源

        Args:
            site_categories: 网站分类列表 [{id, name, slug, description}]

        Returns:
            映射字典 {category_id: [rss_source_names]}
        """
        logger.info(f"开始映射{len(site_categories)}个网站分类到RSS源")

        mapping = {}

        for category in site_categories:
            category_id = category.get('id', '')
            category_name = category.get('name', '')
            category_desc = category.get('description', '')

            # 组合所有相关信息
            category_text = f"{category_id} {category_name} {category_desc}"

            # 查找匹配的RSS源
            matched_sources = self._find_matching_rss_sources(category_text)

            if matched_sources:
                mapping[category_id] = matched_sources
                logger.info(f"分类 '{category_name}' → {len(matched_sources)}个RSS源: {matched_sources}")
            else:
                # 对于通用分类名称（Category One, Category Two等），尝试智能分析
                if self._is_generic_category_name(category_name):
                    logger.info(f"分类 '{category_name}' 是通用名称，使用AI智能分析")
                    # 尝试使用不同类型的RSS源，实现多样性
                    diverse_sources = self._assign_diverse_sources(site_categories.index(category))
                    mapping[category_id] = diverse_sources
                    logger.info(f"分类 '{category_name}' → 智能分配: {diverse_sources}")
                else:
                    # 默认映射到technology
                    mapping[category_id] = ["technology"]
                    logger.warning(f"分类 '{category_name}' 未匹配，使用默认源")

        return mapping

    def _is_generic_category_name(self, category_name: str) -> bool:
        """判断是否是通用分类名称"""
        generic_patterns = [
            'category', 'one', 'two', 'three', 'four', 'five', 'six', 'seven',
            '类别', '分类', '一', '二', '三', '四', '五', '六', '七'
        ]

        category_lower = category_name.lower()
        return any(pattern in category_lower for pattern in generic_patterns)

    def _assign_diverse_sources(self, category_index: int) -> List[str]:
        """
        为通用分类分配多样化的RSS源

        Args:
            category_index: 分类索引

        Returns:
            RSS源分类列表
        """
        # 定义多样化的RSS源组合
        diverse_assignments = [
            ["technology", "ai"],           # 科技 + AI
            ["smartphones", "computing"],   # 手机 + 电脑
            ["gaming", "innovation"],       # 游戏 + 创新
            ["science", "technology"],      # 科学 + 科技
            ["business", "innovation"],     # 商业 + 创新
            ["automotive", "technology"],   # 汽车 + 科技
            ["ai", "science"]               # AI + 科学
        ]

        # 根据索引循环分配
        return diverse_assignments[category_index % len(diverse_assignments)]

    def _find_matching_rss_sources(self, category_text: str) -> List[str]:
        """
        查找匹配的RSS源

        Args:
            category_text: 分类文本（id + name + description）

        Returns:
            匹配的RSS源分类列表
        """
        matched_sources = []
        category_text_lower = category_text.lower()

        # 关键词匹配
        for source_category, keywords in self.category_keywords.items():
            for keyword in keywords:
                if keyword.lower() in category_text_lower:
                    if source_category not in matched_sources:
                        matched_sources.append(source_category)
                    break

        # 英文单词匹配
        english_words = re.findall(r'[a-z]+', category_text_lower)

        for word in english_words:
            if word in self.category_keywords:
                if word not in matched_sources:
                    matched_sources.append(word)

        # 如果没有匹配，尝试模糊匹配
        if not matched_sources:
            matched_sources = self._fuzzy_match(category_text)

        return matched_sources

    def _fuzzy_match(self, category_text: str) -> List[str]:
        """
        模糊匹配（基于常见词汇）

        Args:
            category_text: 分类文本

        Returns:
            匹配的RSS源分类列表
        """
        matched = []
        category_text_lower = category_text.lower()

        # 常见科技词汇
        tech_keywords = ['tech', 'digital', 'cyber', 'smart', 'electronic']
        if any(kw in category_text_lower for kw in tech_keywords):
            matched.append('technology')

        # AI相关
        ai_keywords = ['ai', 'intelligence', 'learning', 'neural', 'automation']
        if any(kw in category_text_lower for kw in ai_keywords):
            matched.append('ai')

        # 手机相关
        phone_keywords = ['mobile', 'phone', 'app', 'android', 'ios']
        if any(kw in category_text_lower for kw in phone_keywords):
            matched.append('smartphones')

        # 电脑相关
        computer_keywords = ['pc', 'computer', 'laptop', 'desktop', 'hardware']
        if any(kw in category_text_lower for kw in computer_keywords):
            matched.append('computing')

        # 如果还是没匹配，默认technology
        if not matched:
            matched.append('technology')

        return matched

    def generate_search_keywords_for_categories(
        self,
        site_categories: List[Dict[str, str]],
        use_ai: bool = True
    ) -> Dict[str, Dict[str, Any]]:
        """
        为每个分类生成资讯网站搜索关键词（具体新闻事件）

        Args:
            site_categories: 网站分类列表 [{id, name, slug, description}]
            use_ai: 是否使用DeepSeek AI生成关键词（False则使用预设热点）

        Returns:
            搜索关键词配置字典 {category_id: {niche, language, days_back, max_articles}}
        """
        logger.info(f"开始为{len(site_categories)}个分类生成资讯网站搜索关键词")

        keywords_config = {}

        for category in site_categories:
            category_id = category.get('id', '')
            category_name = category.get('name', '')
            category_desc = category.get('description', '')

            logger.info(f"  处理分类: {category_name} ({category_id})")

            # 判断语言
            language = self._detect_language(category_name + " " + category_desc)

            # 使用资讯关键词生成器
            if use_ai:
                try:
                    news_keywords = self.news_keyword_generator.generate_news_keywords(
                        category=category_name,
                        category_desc=category_desc,
                        days_back=7
                    )

                    if news_keywords:
                        # 使用第一个关键词作为主要关键词
                        niche = news_keywords[0]
                        logger.success(f"    AI生成资讯关键词: {niche}")

                        # 存储其他关键词作为备选
                        keywords_config[category_id] = {
                            "niche": niche,
                            "language": language,
                            "days_back": 7,
                            "max_articles": 20,
                            "alternative_keywords": news_keywords[1:]  # 存储备选关键词
                        }
                        continue

                except Exception as e:
                    logger.warning(f"    AI生成失败: {e}, 使用默认关键词")

            # 降级：使用简单关键词映射
            niche = self._generate_default_niche(category_name, category_desc, language)
            logger.info(f"    默认关键词: {niche}")

            keywords_config[category_id] = {
                "niche": niche,
                "language": language,
                "days_back": 7,
                "max_articles": 20
            }

        logger.success(f"资讯搜索关键词生成完成: {len(keywords_config)}个分类")
        return keywords_config

    def _detect_language(self, text: str) -> str:
        """
        检测文本语言（中文或英文）

        Args:
            text: 文本

        Returns:
            "中文" 或 "英文"
        """
        # 简单检测：如果包含中文字符，则是中文
        chinese_chars = len([c for c in text if '一' <= c <= '鿿'])
        total_chars = len(text)

        if chinese_chars > total_chars * 0.3:
            return "中文"
        else:
            return "英文"

    def _generate_optimized_niche_with_ai(
        self,
        category_name: str,
        category_desc: str,
        language: str
    ) -> str:
        """
        用DeepSeek AI生成优化的领域关键词

        Args:
            category_name: 分类名称
            category_desc: 分类描述
            language: 语言

        Returns:
            优化的领域关键词
        """
        # 构建提示词
        if language == "中文":
            prompt = f"""请为以下网站分类生成优化的搜索关键词，用于批量采集相关文章。

分类名称: {category_name}
分类描述: {category_desc}

要求:
1. 生成2-5个核心关键词，用空格连接
2. 关键词要具体、专业，避免太宽泛
3. 适合用于搜索科技、创新、AI相关的文章
4. 只返回关键词，不要其他说明

示例:
- 分类: "人工智能" → "人工智能 机器学习 深度学习 AI技术"
- 分类: "智能手机" → "智能手机 手机评测 移动设备"
- 分类: "科技创新" → "科技创新 技术趋势 前沿科技"

请生成搜索关键词:"""
        else:
            prompt = f"""Generate optimized search keywords for the following website category to batch collect related articles.

Category Name: {category_name}
Category Description: {category_desc}

Requirements:
1. Generate 2-5 core keywords, connected by spaces
2. Keywords should be specific and professional, not too broad
3. Suitable for searching technology, innovation, AI-related articles
4. Return ONLY the keywords, no other explanations

Examples:
- Category: "Artificial Intelligence" → "AI machine learning deep learning intelligence"
- Category: "Smartphones" → "smartphones mobile reviews phone technology"
- Category: "Tech Innovation" → "tech innovation emerging technology trends"

Please generate search keywords:"""

        try:
            # 调用DeepSeek AI（使用正确的chat方法）
            response = self.deepseek.chat(
                prompt=prompt,
                temperature=0.7,
                max_tokens=100
            )

            if response:
                niche = response.strip()

                # 清理多余的文字
                niche = niche.replace("关键词:", "").replace("Keywords:", "").strip()
                niche = niche.replace('"', '').replace("'", "")

                if niche:
                    return niche

            # 如果AI调用失败，返回默认关键词
            logger.warning("DeepSeek AI响应无效，使用默认关键词")
            return self._generate_default_niche(category_name, category_desc, language)

        except Exception as e:
            logger.error(f"DeepSeek AI调用失败: {e}")
            return self._generate_default_niche(category_name, category_desc, language)

    def _generate_default_niche(
        self,
        category_name: str,
        category_desc: str,
        language: str
    ) -> str:
        """
        生成默认的领域关键词（不使用AI）

        Args:
            category_name: 分类名称
            category_desc: 分类描述
            language: 语言

        Returns:
            默认领域关键词
        """
        # 组合分类名称和描述
        full_text = f"{category_name} {category_desc}"

        # 匹配预定义的关键词
        matched_keywords = []

        for source_category, keywords in self.category_keywords.items():
            for keyword in keywords:
                if keyword.lower() in full_text.lower():
                    matched_keywords.append(source_category)
                    break

        if matched_keywords:
            # 返回匹配的关键词（最多3个）
            return " ".join(matched_keywords[:3])
        else:
            # 默认使用分类名称
            return category_name

    def generate_collection_plan(
        self,
        category_mapping: Dict[str, List[str]],
        articles_per_category: int = 10
    ) -> Dict[str, Any]:
        """
        生成采集计划

        Args:
            category_mapping: 分类映射字典
            articles_per_category: 每个分类采集文章数

        Returns:
            采集计划字典
        """
        plan = {
            "categories": [],
            "total_articles": 0,
            "rss_sources_needed": set()
        }

        for category_id, source_categories in category_mapping.items():
            # 计算每个源需要采集的文章数
            sources_count = len(source_categories)
            articles_per_source = max(1, articles_per_category // sources_count)

            category_plan = {
                "category_id": category_id,
                "source_categories": source_categories,
                "articles_per_source": articles_per_source,
                "total_articles": articles_per_category
            }

            plan["categories"].append(category_plan)
            plan["total_articles"] += articles_per_category
            plan["rss_sources_needed"].update(source_categories)

        # 转换set为list
        plan["rss_sources_needed"] = list(plan["rss_sources_needed"])

        return plan


def test_category_mapper():
    """测试分类映射器"""
    print("=" * 70)
    print("测试分类映射器")
    print("=" * 70)

    mapper = CategoryMapper()

    # 模拟网站分类
    mock_categories = [
        {
            "id": "tech",
            "name": "科技",
            "slug": "technology",
            "description": "最新科技新闻和技术趋势"
        },
        {
            "id": "ai-news",
            "name": "人工智能",
            "slug": "ai",
            "description": "AI和机器学习相关新闻"
        },
        {
            "id": "mobile",
            "name": "手机",
            "slug": "smartphones",
            "description": "智能手机和移动设备"
        }
    ]

    # 执行映射
    mapping = mapper.map_categories_to_rss_sources(mock_categories)

    print("\n映射结果:")
    for category_id, sources in mapping.items():
        print(f"  {category_id} → {sources}")

    # 生成采集计划
    plan = mapper.generate_collection_plan(mapping, articles_per_category=10)

    print("\n采集计划:")
    print(f"  总文章数: {plan['total_articles']}")
    print(f"  需要的RSS源: {plan['rss_sources_needed']}")

    for cat_plan in plan["categories"]:
        print(f"\n  分类: {cat_plan['category_id']}")
        print(f"    源分类: {cat_plan['source_categories']}")
        print(f"    每源文章数: {cat_plan['articles_per_source']}")
        print(f"    总文章数: {cat_plan['total_articles']}")

    return True


if __name__ == "__main__":
    try:
        test_category_mapper()
        print("\n测试完成")
    except Exception as e:
        print(f"\n测试异常: {e}")
        import traceback
        traceback.print_exc()
