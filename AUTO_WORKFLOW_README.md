# GitHub文章自动更新系统 - 自动化工作流

## 📋 系统概述

**完全自动化的文章采集、改写、推送系统**

### 核心流程

```
GitHub仓库 → 读取配置 → 分类映射 → RSS采集 → AI改写 → 图片处理 → GitHub推送
```

### 特点

- ✅ **完全自动化**：一键启动，全流程自动执行
- ✅ **智能分类映射**：自动识别网站分类，匹配对应RSS源
- ✅ **多源采集**：45个RSS源 + Bright Data降级
- ✅ **全局去重**：确保文章不重复（URL、标题、内容三层去重）
- ✅ **AI智能改写**：DeepSeek AI改写，支持受众配置
- ✅ **图片处理**：自动上传到R2，Unsplash兜底
- ✅ **批量推送**：一次性推送到GitHub，不删除原有内容

## 🚀 快速开始

### 1. 配置环境变量

编辑 `.env` 文件：

```bash
# GitHub配置
GITHUB_TOKEN=ghp_xxxxxxxxxxxxxxxxxxxx
GITHUB_REPO=oxygen922/testsitetem
GITHUB_EMAIL=fanzhouscm@163.com

# DeepSeek AI配置
DEEPSEEK_API_KEY=sk-xxxxxxxxxxxxxxxxxxxxxxxx
DEEPSEEK_TARGET_AUDIENCE=英语，欧美人群
TARGET_YEAR=2026

# Cloudflare R2配置
R2_ACCOUNT_ID=your_account_id
R2_ACCESS_KEY_ID=your_access_key_id
R2_SECRET_ACCESS_KEY=your_secret_access_key
R2_BUCKET_NAME=your_bucket_name
R2_CUSTOM_DOMAIN=https://pub-xxx.r2.dev

# Bright Data配置
BRIGHT_DATA_API_KEY=your_bright_data_api_key
```

### 2. 启动自动化工作流

**基本用法：**
```bash
python run_auto_update.py
```

**高级用法：**
```bash
# 测试模式（每个分类3篇）
python run_auto_update.py --test

# 指定每个分类的文章数
python run_auto_update.py --articles 20

# 指定仓库
python run_auto_update.py --repo owner/repo

# 指定目标受众
python run_auto_update.py --audience "中文，国内用户"
```

## 📊 系统架构

### 1. GitHub配置读取

**读取文件：** `frontend/config/site.config.ts`

**解析内容：**
```typescript
{
  name: "网站名称",
  categories: [
    { id: "tech", name: "科技", slug: "technology" },
    { id: "ai", name: "人工智能", slug: "ai" }
  ]
}
```

### 2. 智能分类映射

**映射规则：**

| 网站分类 | 映射到RSS源 |
|---------|------------|
| 科技/技术 | technology (14个RSS源) |
| 人工智能 | ai (11个RSS源) |
| 手机/移动 | smartphones (7个RSS源) |
| 电脑/PC | computing (6个RSS源) |
| 创新/创业 | innovation (7个RSS源) |

**支持的关键词：**
- 中文：科技、技术、人工智能、手机、电脑、创新...
- 英文：technology, AI, smartphones, computing, innovation...

### 3. 多源采集系统

**RSS源（45个）：**

#### Technology (14个)
- TechCrunch（主站 + AI + Startup）
- The Verge
- Ars Technica
- Wired（主站 + Science）
- Engadget
- Gizmodo
- TechRadar
- Mashable
- GeekWire
- ...

#### AI (11个)
- MIT Technology Review（主站 + AI + Computing）
- OpenAI Blog
- Google AI Blog
- DeepMind Blog
- AI News
- VentureBeat AI
- Towards Data Science
- KDnuggets
- ...

#### Smartphones (7个)
- GSMArena（评测 + 新闻）
- Android Authority
- Android Police
- 9to5Google
- MacRumors
- PhoneArena
- ...

#### Computing (6个)
- AnandTech
- Tom's Hardware
- PC Gamer
- PCMag
- ExtremeTech
- Computerworld
- ...

#### Innovation (7个)
- TechSpot
- ZDNet
- CNET
- Fast Company
- Harvard Business Review
- MIT Sloan
- ...

### 4. 采集策略

```
智能负载均衡：
- 从45个RSS源均匀采集
- 每个源1-2篇文章
- 随机打乱顺序（确保多样性）
- 失败自动降级到Bright Data

计算：
45个源 × 1-2篇 = 45-90篇候选
去重后（约30%重复率）= 60-70篇 ✅
```

### 5. 全局去重机制

**三层去重：**
1. **URL去重**：相同URL直接跳过
2. **标题hash去重**：相似标题跳过
3. **内容hash去重**：内容重复性>80%跳过

**持久化存储：**
- 去重记录保存在 `data/deduplication.json`
- 自动清理30天前的记录
- 跨采集任务共享去重状态

### 6. AI改写流程

**DeepSeek AI改写：**
- 更新年份（2025/2026/2027）
- 根据目标受众调整语言风格
- 保持90%以上核心内容
- 自动添加品牌名称

**支持的目标受众：**
- 英语，欧美人群
- 中文，国内用户
- 自定义...

### 7. 图片处理

**自动处理：**
1. 提取文章中的图片
2. 上传到Cloudflare R2
3. 如果没有图片，自动生成Unsplash封面图
4. 更新文章内容中的图片链接

**Unsplash兜底：**
- AI生成封面关键词
- 随机参数确保不重复
- 高质量免费图片

### 8. GitHub推送

**批量推送：**
- 一次性提交多个文件
- 增量更新（不删除原有内容）
- 支持多级目录（年月/分类）

**文件结构：**
```
2026-05/
  ├── tech/
  │   ├── article-1.md
  │   └── article-2.md
  ├── ai/
  │   ├── article-3.md
  │   └── article-4.md
  └── general/
      └── article-5.md
```

## 📈 执行示例

```bash
$ python run_auto_update.py --test

======================================================================
GitHub文章自动更新系统
======================================================================
GitHub仓库: oxygen922/testsitetem
GitHub邮箱: fanzhouscm@163.com
每个分类文章数: 3
目标受众: 英语，欧美人群

======================================================================
步骤1: 读取网站配置
======================================================================
[成功] 网站名称: My Tech Site
  网站URL: https://mytechsite.com
  分类数量: 3
    1. 科技 (tech)
    2. 人工智能 (ai)
    3. 手机 (mobile)

======================================================================
步骤2: 映射分类到RSS源
======================================================================
[成功] 映射完成:
  tech → ['technology']
  ai → ['ai']
  mobile → ['smartphones']

======================================================================
步骤4: 执行智能采集
======================================================================

采集分类: tech (目标3篇)
从 14 个主分类源 + 6 个相关分类源 = 20 个总源
[成功] 采集到3篇文章

采集分类: ai (目标3篇)
从 11 个主分类源 + 4 个相关分类源 = 15 个总源
[成功] 采集到3篇文章

采集分类: mobile (目标3篇)
从 7 个主分类源 + 4 个相关分类源 = 11 个总源
[成功] 采集到3篇文章

[成功] 总共采集到9篇文章

======================================================================
步骤5: AI改写内容
======================================================================
改写 1/9: Latest AI Breakthroughs in 2026...
  [成功]
改写 2/9: New Smartphone Releases...
  [成功]
...

[成功] 改写完成: 9篇

======================================================================
步骤6: 图片处理 + R2上传
======================================================================

处理 1/9: Latest AI Breakthroughs...
  生成Unsplash封面图...
  [成功] https://pub-xxx.r2.dev/articles/...

[成功] 图片处理完成

======================================================================
步骤7: 推送到GitHub
======================================================================
准备推送9个文件...
[成功] 推送了9个文件

======================================================================
工作流执行摘要
======================================================================
处理的分类: 3
采集的文章: 9
AI改写的文章: 9
图片处理: 9
GitHub推送: 9

[成功] 工作流完成: 推送了9篇文章
```

## 🔧 高级配置

### 自定义分类映射

编辑 `src/automation/category_mapper.py`：

```python
self.category_keywords = {
    "technology": ["科技", "技术", "你的关键词"],
    # 添加更多分类...
}
```

### 自定义RSS源

编辑 `src/collector/multi_source_collector.py`：

```python
self.rss_sources = {
    "technology": [
        {"name": "Your Source", "url": "https://example.com/feed/", "weight": 0.9},
        # 添加更多RSS源...
    ]
}
```

### 调整采集策略

编辑 `src/collector/scaled_hybrid_collector.py`：

```python
# 修改每个源采集的文章数
max_articles=2  # 改为你想要的数量

# 修改去重策略
content_sample = content[:500]  # 调整内容采样长度
```

## 📁 文件结构

```
gh-auto-updater/
├── run_auto_update.py              # 主入口文件
├── .env                            # 环境变量配置
├── data/
│   └── deduplication.json         # 去重记录
├── src/
│   ├── automation/                 # 自动化模块
│   │   ├── __init__.py
│   │   ├── auto_workflow.py       # 工作流管理器
│   │   └── category_mapper.py     # 分类映射器
│   ├── github/                     # GitHub集成
│   │   ├── client.py              # GitHub客户端
│   │   └── config_reader.py       # 配置读取器
│   ├── collector/                  # 采集器
│   │   ├── scaled_hybrid_collector.py    # 扩展混合采集器
│   │   ├── multi_source_collector.py     # 多源采集器
│   │   ├── bright_data_fixed.py         # Bright Data客户端
│   │   └── deduplication_manager.py      # 去重管理器
│   ├── uploader/                   # 上传器
│   │   └── r2_uploader.py         # R2上传器
│   └── utils/                      # 工具类
│       ├── logger.py              # 日志工具
│       └── config.py              # 配置工具
└── logs/                           # 日志目录
```

## ⚙️ 定时任务

### 使用cron（Linux/Mac）

```bash
# 编辑crontab
crontab -e

# 每天早上9点执行
0 9 * * * cd /path/to/gh-auto-updater && python run_auto_update.py >> logs/cron.log 2>&1
```

### 使用Windows任务计划程序

1. 打开"任务计划程序"
2. 创建基本任务
3. 触发器：每天早上9点
4. 操作：启动程序 `python.exe`
5. 参数：`run_auto_update.py`
6. 起始于：`D:\04 site\UpdateBlog\gh-auto-updater`

## 🐛 故障排查

### 问题1：GitHub API失败

**解决方案：**
- 检查Token是否有效
- 检查仓库名称是否正确（owner/repo格式）
- 检查网络连接

### 问题2：RSS采集失败

**解决方案：**
- 系统会自动降级到Bright Data
- 检查RSS源是否可访问
- 增加timeout时间

### 问题3：AI改写失败

**解决方案：**
- 系统会使用原文继续
- 检查DeepSeek API Key是否有效
- 检查API余额

### 问题4：图片上传失败

**解决方案：**
- 系统会使用Unsplash兜底
- 检查R2配置是否正确
- 检查网络连接

## 📊 性能指标

**预期性能：**
- **采集速度**：约30-60篇/小时
- **成功率**：>85%（多源降级保障）
- **去重率**：约30%
- **完整流程**：约1-2小时（60篇）

**资源占用：**
- **内存**：<500MB
- **CPU**：中等（AI改写时）
- **网络**：约10-50MB（60篇文章）

## 🎯 最佳实践

1. **首次运行**：使用 `--test` 模式验证配置
2. **定时任务**：设置在凌晨或清晨执行
3. **监控日志**：定期查看 `logs/` 目录
4. **备份配置**：定期备份 `.env` 和 `data/`
5. **更新RSS源**：定期添加新的RSS源提高覆盖率

## 📞 支持

- **日志文件**：`logs/auto-updater-{date}.log`
- **去重记录**：`data/deduplication.json`
- **错误追踪**：查看日志中的 `[ERROR]` 标记

---

**系统版本**：v1.0.0
**最后更新**：2026-05-09
**维护者**：老王（暴躁技术流）
