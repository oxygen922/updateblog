# 文章JSON管理方式使用指南

## 📄 概述

本项目现在使用**JSON文件方式**管理所有文章数据，不再创建单独的Markdown文件。

所有文章数据存储在：
```
frontend/lib/articles-data.json
```

---

## 📋 文章结构

每篇文章包含以下字段：

```json
{
  "slug": "iphone-16-pro-review-2026",          // URL标识符（英文，唯一）
  "title": "iPhone 16 Pro Review: A Comprehensive Analysis",  // 文章标题
  "date": "2026-05-11",                         // 发布日期
  "category": "SMARTPHONES",                    // 分类（必须大写）
  "tags": ["review", "apple", "iphone", "smartphone"],  // 标签数组
  "author": "Sarah Mitchell",                   // 作者名称
  "featuredImage": "https://images.unsplash.com/photo-xxx",  // 特色图片URL
  "excerpt": "Apple's latest flagship smartphone delivers...",  // 文章摘要
  "content": "# iPhone 16 Pro Review\n\n## Introduction\n\nThe iPhone..."  // Markdown内容
}
```

---

## 🎯 支持的分类（必须大写）

| 分类ID | 大写格式 | 中文名称 |
|--------|----------|----------|
| smartphones | **SMARTPHONES** | 智能手机 |
| laptops | **LAPTOPS** | 笔记本电脑 |
| tablets | **TABLETS** | 平板电脑 |
| audio | **AUDIO** | 音频设备 |
| wearables | **WEARABLES** | 可穿戴设备 |
| smarthome | **SMARTHOME** | 智能家居 |
| gaming | **GAMING** | 游戏设备 |
| general | **SMARTPHONES** | 默认映射到智能手机 |

---

## 🚀 自动化工作流

### 工作流程

自动化工作流会自动完成以下步骤：

1. **读取网站配置** - 从GitHub仓库获取分类信息
2. **生成搜索关键词** - 使用AI生成时效性关键词
3. **智能采集V3** - 使用XAI + Bright Data采集最新文章
4. **AI改写** - 使用DeepSeek AI改写文章内容
5. **图片处理** - 自动上传图片到R2并替换URL
6. **推送到JSON文件** - 更新 `frontend/lib/articles-data.json`

### 代码示例

```python
from src.github.client import GitHubClient
from src.automation.auto_workflow import AutoWorkflowManager

# 创建工作流管理器
workflow = AutoWorkflowManager(
    github_token="YOUR_GITHUB_TOKEN",
    github_repo="oxygen922/testsite",
    github_email="your-email@example.com"
)

# 执行自动化工作流
result = workflow.run_daily_workflow(
    articles_per_category=10,  # 每个分类采集10篇
    target_audience="tech enthusiasts",
    use_smart_collection=True,  # 使用智能采集V3
    use_ai_keywords=True  # 使用AI生成关键词
)

if result["success"]:
    print(f"✅ 成功推送 {result['stats']['github_pushed']} 篇文章")
else:
    print(f"❌ 失败: {result['message']}")
```

---

## 🧪 测试工具

### 使用测试脚本

```bash
# 测试文章JSON管理器
python test_articles_json.py \
  --repo oxygen922/testsite \
  --token YOUR_GITHUB_TOKEN
```

测试脚本会：
1. 连接GitHub仓库
2. 读取现有文章数据
3. 显示最近3篇文章
4. 测试文章格式转换
5. 检查重复
6. 询问是否推送测试文章

---

## 📝 手动添加文章

如果你想手动添加文章到 `articles-data.json`，请按以下步骤操作：

### 1️⃣ 创建文章JSON对象

```json
{
  "slug": "article-unique-url",
  "title": "Article Title",
  "date": "2026-05-11",
  "category": "SMARTPHONES",
  "tags": ["review", "apple", "iphone", "2026"],
  "author": "Your Name",
  "featuredImage": "https://example.com/image.jpg",
  "excerpt": "Brief summary of the article (200 characters)...",
  "content": "# Article Title\n\n## Introduction\n\nYour content here..."
}
```

### 2️⃣ 添加到JSON数组

打开 `frontend/lib/articles-data.json`，在数组中添加新文章：

```json
[
  {
    "slug": "existing-article-1",
    ...
  },
  {
    "slug": "article-unique-url",
    "title": "Article Title",
    ...
  }
]
```

### 3️⃣ 提交到GitHub

```bash
git add frontend/lib/articles-data.json
git commit -m "Add new article: Article Title"
git push
```

---

## 🔍 文章字段说明

### slug（URL标识符）

- **要求**：英文、小写、唯一
- **格式**：使用连字符分隔单词
- **示例**：`iphone-16-pro-review-2026`

### date（发布日期）

- **格式**：`YYYY-MM-DD`
- **示例**：`2026-05-11`

### category（分类）

- **要求**：必须大写
- **可选值**：`SMARTPHONES`, `LAPTOPS`, `TABLETS`, `AUDIO`, `WEARABLES`, `SMARTHOME`, `GAMING`

### tags（标签）

- **类型**：字符串数组
- **建议**：3-5个标签，包含分类、关键词、年份等
- **示例**：`["review", "apple", "iphone", "smartphone", "2026"]`

### featuredImage（特色图片）

- **类型**：完整的图片URL
- **建议**：使用高质量图片（1200x800或更大）
- **支持**：JPG、PNG、WebP格式

### excerpt（摘要）

- **长度**：建议150-200字符
- **内容**：文章内容摘要，显示在列表页
- **格式**：纯文本（不含Markdown标记）

### content（内容）

- **格式**：标准Markdown语法
- **支持**：标题、列表、链接、图片、引用等

---

## 🌐 文章访问

发布后文章会自动生成页面：

- **文章列表**: 首页自动显示最新文章
- **分类页面**: `https://yoursite.com/category/smartphones`
- **文章详情**: `https://yoursite.com/article/iphone-16-pro-review-2026`

---

## 🛠️ 故障排查

### 问题1：推送失败

**错误**：`GitHub推送失败`

**解决**：
- 检查GitHub Token是否有效
- 确认仓库权限（需要repo权限）
- 检查网络连接

### 问题2：重复文章

**现象**：文章没有被添加

**解决**：
- 系统会自动跳过重复的文章（通过slug判断）
- 修改文章标题可以生成不同的slug

### 问题3：分类错误

**现象**：分类显示为默认的SMARTPHONES

**解决**：
- 检查分类ID是否在支持列表中
- 确认分类名称大小写正确

---

## 📚 相关文档

- [项目README](../README.md)
- [仓库初始化指南](REPOSITORY_INITIALIZATION.md)
- [API文档](API.md)

---

**最后更新**: 2026-05-11
**维护者**: 老王
