"""
RSS Hub源管理器 - 为没有RSS的网站生成RSS

使用方式：
1. 公共实例：https://rsshub.app
2. 自定义域名：https://rss.huaji.app
3. 自部署：http://localhost:1200
"""

# RSS Hub源配置（替代之前失败的RSS源）
RSS_HUB_SOURCES = {
    # 智能手机
    "smartphones": [
        {
            "name": "Android Authority (RSS Hub)",
            "url": "https://rss.huaji.app/androidauthority",  # 使用自定义域名（更稳定）
            "original_rss": "https://www.androidauthority.com/feed/"
        },
        {
            "name": "GSMArena (RSS Hub)",
            "url": "https://rss.huaji.app/gsmarena",
            "original_rss": "https://www.gsmarena.com/rss-reviews.php"
        },
        {
            "name": "PhoneArena (RSS Hub)",
            "url": "https://rss.huaji.app/phonearena",
            "original_rss": "https://www.phonearena.com/feed"
        }
    ],

    # 笔记本
    "laptops": [
        {
            "name": "Laptop Mag (RSS Hub)",
            "url": "https://rss.huaji.app/laptopmag",
            "original_rss": None
        },
        {
            "name": "Notebookcheck (RSS Hub)",
            "url": "https://rss.huaji.app/notebookcheck",
            "original_rss": None
        }
    ],

    # 摄影
    "photography": [
        {
            "name": "DPReview (RSS Hub)",
            "url": "https://rss.huaji.app/dpreview",
            "original_rss": None
        },
        {
            "name": "PetaPixel (RSS Hub)",
            "url": "https://rss.huaji.app/petapixel",
            "original_rss": None
        }
    ],

    # 音频
    "audio": [
        {
            "name": "What Hi-Fi (RSS Hub)",
            "url": "https://rss.huaji.app/whathifi",
            "original_rss": None
        },
        {
            "name": "SoundGuys (RSS Hub)",
            "url": "https://rss.huaji.app/soundguys",
            "original_rss": None
        }
    ],

    # 游戏
    "gaming": [
        {
            "name": "IGN (RSS Hub)",
            "url": "https://rss.huaji.app/ign",
            "original_rss": None
        },
        {
            "name": "Kotaku (RSS Hub)",
            "url": "https://rss.huaji.app/kotaku",
            "original_rss": None
        }
    ],

    # 汽车
    "automotive": [
        {
            "name": "Motor1 (RSS Hub)",
            "url": "https://rss.huaji.app/motor1",
            "original_rss": None
        },
        {
            "name": "Car and Driver (RSS Hub)",
            "url": "https://rss.huaji.app/caranddriver",
            "original_rss": None
        }
    ],

    # 可穿戴设备
    "wearables": [
        {
            "name": "Wareable (RSS Hub)",
            "url": "https://rss.huaji.app/wareable",
            "original_rss": None
        },
        {
            "name": "DC Rainmaker (RSS Hub)",
            "url": "https://rss.huaji.app/dcrainmaker",
            "original_rss": None
        }
    ],

    # 智能家居
    "smart-home": [
        {
            "name": "Smart Home Solver (RSS Hub)",
            "url": "https://rss.huaji.app/smarthomesolver",
            "original_rss": None
        },
        {
            "name": "The Ambient (RSS Hub)",
            "url": "https://rss.huaji.app/theambient",
            "original_rss": None
        }
    ]
}

# RSS Hub实例列表（按优先级排序）
RSS_HUB_INSTANCES = [
    "https://rss.huaji.app",  # 自定义域名（推荐，国内访问快）
    "https://rsshub.app",     # 官方公共实例
    "http://localhost:1200",  # 本地部署
]


def get_rss_hub_url(website_name: str, instance: str = None) -> str:
    """
    获取网站的RSS Hub URL

    Args:
        website_name: 网站名称（如 androidauthority, theverge）
        instance: RSS Hub实例（默认使用第一个）

    Returns:
        RSS Hub URL
    """
    if instance is None:
        instance = RSS_HUB_INSTANCES[0]

    return f"{instance}/{website_name}"


def find_rss_hub_for_category(category: str) -> list:
    """
    为分类查找RSS Hub源

    Args:
        category: 分类名称

    Returns:
        RSS源列表
    """
    return RSS_HUB_SOURCES.get(category, [])


def test_rss_hub_url(url: str) -> bool:
    """
    测试RSS Hub URL是否可用

    Args:
        url: RSS Hub URL

    Returns:
        是否可用
    """
    try:
        import requests
        import feedparser

        response = requests.get(url, timeout=15)
        if response.status_code == 200:
            feed = feedparser.parse(response.content)
            return len(feed.entries) > 0
        return False
    except:
        return False


# 使用示例
if __name__ == "__main__":
    print("RSS Hub源配置")
    print("=" * 80)

    # 测试几个源
    test_cases = [
        ("Android Authority", "androidauthority"),
        ("The Verge", "theverge"),
        ("GSMArena", "gsmarena"),
    ]

    for name, website in test_cases:
        print(f"\n测试: {name}")
        print(f"网站: {website}")

        for instance in RSS_HUB_INSTANCES:
            url = get_rss_hub_url(website, instance)
            print(f"  实例: {instance}")

            if test_rss_hub_url(url):
                print(f"  ✓ 成功！URL: {url}")
                break
            else:
                print(f"  ✗ 失败")
