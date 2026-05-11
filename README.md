# GitHub 文章自动更新系统 🚀

从GitHub仓库自动读取配置，采集并改写文章，然后自动推送回仓库。

## 🎯 最新功能 (v2.0.0)

### 🌟 仓库初始化
- **自动配置检查**：验证仓库结构和配置文件
- **目录创建**：自动创建正确的文章目录结构
- **格式验证**：确保文章格式符合Cloudflare构建要求
- **一键部署**：触发Cloudflare自动重新部署

**快速开始：**
```bash
# 1. 检查仓库配置
python repository_config_checker.py owner/repo

# 2. API初始化
POST /api/initialize/repository

# 3. 等待部署完成，创建第一个任务
```

详细说明：[仓库初始化流程](./docs/REPOSITORY_INITIALIZATION.md)

## ✨ 功能特点

- ✅ **仓库初始化** - 自动配置检查和目录创建
- ✅ **智能文章采集** - 基于分类自动采集相关文章
- ✅ **AI内容改写** - DeepSeek AI润色和改写
- ✅ **R2图片存储** - 自动上传图片到Cloudflare R2
- ✅ **GitHub自动推送** - 更新文章到仓库，触发部署
- ✅ **配置验证** - 确保仓库配置正确
- ✅ **路径标准化** - 自动修正路径配置问题

## 📁 项目结构

```
gh-auto-updater/
├── src/                          # 源代码目录
│   ├── api/                      # API路由
│   │   └── routes.py             # 所有API端点（含初始化）
│   ├── github/                   # GitHub集成
│   │   ├── client.py             # GitHub API客户端
│   │   └── config_reader.py      # 读取site.config.ts
│   ├── tasks/                    # 任务管理
│   │   └── task_manager.py       # 任务状态管理
│   └── utils/                    # 工具函数
│       ├── config.py             # 配置管理
│       └── logger.py             # 日志工具
│
├── docs/                         # 📚 文档目录
│   ├── REPOSITORY_INITIALIZATION.md   # 仓库初始化流程
│   ├── CONFIG_CHECKER_GUIDE.md        # 配置检查指南
│   └── API.md                          # API文档
│
├── repository_config_checker.py  # 🔧 配置检查工具
├── static/                       # 静态文件（Web前端）
│   ├── index.html                # 主页面
│   ├── css/
│   │   └── style.css             # 样式文件
│   └── js/
│       └── app.js                # 前端JavaScript
│
├── config/                       # 配置文件目录
├── logs/                         # 日志目录（自动创建）
├── temp/                         # 临时文件目录（自动创建）
│
├── .env.template                 # 环境变量模板 ⭐
├── requirements.txt              # Python依赖 ⭐
├── CHANGELOG.md                  # 📝 更新日志
└── README.md                     # 本文件
```

## 🎯 快速开始

### 1. 安装依赖

```bash
cd gh-auto-updater
pip install -r requirements.txt
```

### 2. 配置环境变量

创建 `.env` 文件：

```bash
# GitHub配置
GITHUB_TOKEN=your_github_token
GITHUB_REPO=owner/repo-name
GITHUB_EMAIL=your-email@example.com
GITHUB_BRANCH=main

# DeepSeek AI配置
DEEPSEEK_API_KEY=your_deepseek_api_key
DEEPSEEK_BASE_URL=https://api.deepseek.com

# Cloudflare R2配置
R2_ACCOUNT_ID=your_r2_account_id
R2_ACCESS_KEY_ID=your_r2_access_key_id
R2_SECRET_ACCESS_KEY=your_r2_secret_access_key
R2_BUCKET_NAME=your_bucket_name
R2_ENDPOINT=https://your-account-id.r2.cloudflarestorage.com

# Unsplash配置（可选，用于封面图）
UNSPLASH_ACCESS_KEY=your_unsplash_access_key

# 阿里云IQS配置（用于文章采集）
IQS_ACCESS_KEY_ID=your_iqs_access_key_id
IQS_ACCESS_KEY_SECRET=your_iqs_access_key_secret
IQS_ENDPOINT=https://cloudparse.aliyuncs.com

# 文章采集配置
MAX_ARTICLES_PER_CATEGORY=5
TARGET_YEAR=2026
```

### 3. 新仓库初始化（重要！）

#### 方法1：使用配置检查工具

```bash
python repository_config_checker.py owner/repo
```

#### 方法2：使用API初始化

```bash
# 启动服务
python -m uvicorn src.app:app --host 0.0.0.0 --port 8000 --reload

# 访问 http://localhost:8000
# 使用"仓库初始化"功能
```

### 4. 运行服务

```bash
# 交互式运行
python -m uvicorn src.app:app --host 0.0.0.0 --port 8000 --reload

# 或使用启动脚本
./start.sh
```

### 5. 访问Web界面

打开浏览器访问：`http://localhost:8000`

## 🔄 工作流程

### 标准文章发布流程

```
1. 录入新仓库
   ├─ 运行配置检查工具
   ├─ 执行仓库初始化
   └─ 等待Cloudflare部署完成

2. 创建文章任务
   ├─ 输入GitHub配置
   ├─ 选择文章分类
   ├─ 设置文章数量
   └─ 提交任务

3. 自动处理
   ├─ 自动发现文章源
   ├─ 采集文章内容
   ├─ AI处理改写
   ├─ 上传图片到R2
   └─ 推送到GitHub

4. 完成发布
   ├─ 文章保存到: frontend/content/articles/{category}/{date}/{slug}.md
   ├─ JSON数据更新: frontend/lib/articles-data.json
   └─ Cloudflare自动部署
```

## 🌟 核心功能

### 1. 仓库初始化

**API端点：** `POST /api/initialize/repository`

**功能：**
- ✅ 验证GitHub连接和权限
- ✅ 读取并解析网站配置
- ✅ 检查必需配置文件
- ✅ 创建文章目录结构
- ✅ 生成分类README文件
- ✅ 验证构建配置
- ✅ 触发Cloudflare部署

**返回：**
```json
{
  "success": true,
  "message": "✅ 仓库初始化成功！",
  "site_name": "LogicLoop",
  "total_categories": 7,
  "categories_created": 7,
  "article_path": "frontend/content/articles/",
  "check_report": {...}
}
```

### 2. 配置检查工具

**独立运行：**
```bash
python repository_config_checker.py owner/repo branch
```

**检查项目：**
1. GitHub连接性
2. 配置文件完整性
3. 目录结构正确性
4. 路径配置一致性
5. Cloudflare构建兼容性
6. 文章格式规范性

**输出报告：**
- ✅ 通过的检查项
- ⚠️ 发现的警告
- ❌ 存在的问题
- 🔧 修复建议

### 3. 文章自动更新

**API端点：** `POST /api/tasks/create`

**自动化流程：**
1. 读取GitHub仓库配置
2. 自动发现文章源
3. 采集文章内容
4. AI改写处理
5. 上传图片到R2
6. 推送文章到GitHub

**重要配置：**
- 文章路径：`frontend/content/articles/` ⚠️
- 格式要求：符合 `generate-content.js` 脚本
- JSON同步：自动更新 `articles-data.json`

## 🛠️ 技术栈

- **语言**: Python 3.10+
- **GitHub API**: PyGithub
- **AI处理**: DeepSeek API
- **图片存储**: Cloudflare R2 (boto3)
- **网页采集**: newspaper3k (备用方案)
- **Web框架**: FastAPI + Uvicorn
- **日志**: loguru

## 📚 完整文档

- **[仓库初始化流程](./docs/REPOSITORY_INITIALIZATION.md)** - 新仓库接入完整指南
- **[配置检查工具使用指南](./docs/CONFIG_CHECKER_GUIDE.md)** - 配置检查工具详解
- **[更新日志](./CHANGELOG.md)** - 版本更新记录
- **[项目结构说明](./PROJECT_STRUCTURE.md)** - 代码结构详解
- **[部署指南](./DEPLOYMENT.md)** - 生产环境部署

## 🚨 重要注意事项

### ⚠️ 路径配置（关键！）

**正确路径：**
- ✅ 文章保存：`frontend/content/articles/{category}/{date}/{slug}.md`
- ✅ 网站配置：`frontend/config/site.config.ts`
- ✅ JSON数据：`frontend/lib/articles-data.json`

**错误示例：**
- ❌ `content/articles/` (缺少 frontend/ 前缀)

### 🔑 GitHub Token权限

需要以下权限：
- `repo` - 完整仓库访问权限
- `contents:write` - 写入仓库内容

### 📋 site.config.ts 格式要求

```typescript
export const siteConfig = {
  name: '网站名称',
  description: '网站描述',
  categories: [
    { 
      id: 'news-analysis',      // ⚠️ 用作目录名
      name: 'News & Analysis', 
      slug: 'news-analysis', 
      icon: '📰',
      description: '...' 
    }
  ]
}
```

## 🎉 成功案例

**已验证仓库：**
- ✅ oxygen922/testsitetem → https://affiniz.com/
- ✅ 32篇文章成功发布
- ✅ 7个分类正常显示
- ✅ Cloudflare自动部署正常

## 🔧 故障排除

### 文章不显示？
1. 检查文章路径是否为 `frontend/content/articles/`
2. 检查 `articles-data.json` 是否有数据
3. 验证Cloudflare构建是否成功

### 配置检查失败？
1. 确认GitHub Token权限
2. 检查仓库是否存在
3. 验证配置文件格式

### 构建失败？
1. 检查 `generate-content.js` 路径配置
2. 确认文章目录存在
3. 验证Next.js版本兼容性

## 🚀 快速命令参考

```bash
# 启动服务
python -m uvicorn src.app:app --host 0.0.0.0 --port 8000 --reload

# 检查仓库配置
python repository_config_checker.py owner/repo

# 检查Python依赖
pip install -r requirements.txt

# 查看日志
tail -f logs/auto-updater-*.log
```

---

## 📞 技术支持

如遇问题，请检查：
1. [仓库初始化文档](./docs/REPOSITORY_INITIALIZATION.md)
2. [配置检查指南](./docs/CONFIG_CHECKER_GUIDE.md)
3. [更新日志](./CHANGELOG.md)

**简单、智能、高效！** 🚀
