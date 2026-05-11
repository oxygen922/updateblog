# 项目结构规范 🚀

## 📁 标准目录结构

```
gh-auto-updater/
├── src/                    # 源代码（核心业务逻辑）
├── tests/                  # 测试代码（所有测试文件放在这里）
├── docs/                   # 文档（所有文档放在这里）
│   ├── archived/          # 过时文档归档
│   └── CHANGELOG.md       # 更新日志
├── static/                 # Web前端资源
├── config/                 # 配置文件
├── logs/                   # 运行日志（自动生成）
├── temp/                   # 临时文件（自动生成）
├── requirements.txt        # Python依赖
├── README.md              # 项目主文档（根目录）
├── .env.template          # 环境变量模板
└── run.* / start.*        # 启动脚本
```

## 🎯 目录用途说明

### `/src` - 源代码目录
**用途：** 所有核心业务逻辑代码  
**包含：**
- `ai/` - AI处理模块
- `api/` - FastAPI路由
- `collector/` - 文章采集
- `github/` - GitHub集成
- `uploader/` - R2上传
- `tasks/` - 任务管理
- `scheduler/` - 定时调度
- `utils/` - 工具函数

**规则：** ✅ 只放核心源代码，**禁止**放测试文件

### `/tests` - 测试目录
**用途：** 所有测试代码  
**包含：**
- `test_*.py` - 单元测试
- `integration_*.py` - 集成测试
- `fixtures/` - 测试夹具和模拟数据

**规则：**
- ✅ 所有测试文件必须放在这里
- ✅ 测试文件命名：`test_*.py`
- ✅ **禁止**在根目录创建测试文件

### `/docs` - 文档目录
**用途：** 所有项目文档  
**包含：**
- `CHANGELOG.md` - 更新日志
- `REPOSITORY_INITIALIZATION.md` - 仓库初始化指南
- `CONFIG_CHECKER_GUIDE.md` - 配置检查指南
- `archived/` - 过时文档归档

**规则：**
- ✅ 所有文档必须放在这里
- ✅ **禁止**在根目录创建文档文件
- ✅ 过时文档移至 `docs/archived/`

### `/static` - 前端资源
**用途：** Web界面静态文件  
**包含：**
- `*.html` - HTML页面
- `css/` - 样式文件
- `js/` - JavaScript文件

## 🚨 重要规则

### ✅ 允许的文件位置
- 源代码 → `src/`
- 测试代码 → `tests/`
- 项目文档 → `docs/`
- 前端资源 → `static/`
- 配置文件 → `config/`

### ❌ 禁止的文件位置
- ❌ 根目录禁止放测试文件（`test_*.py`）
- ❌ 根目录禁止放文档（除了 `README.md`）
- ❌ `src/` 目录禁止放测试代码
- ❌ 临时文件禁止提交到版本控制

## 📝 新文件创建流程

### 创建测试文件
```bash
# ✅ 正确做法
tests/test_github_client.py
tests/integration/test_full_flow.py

# ❌ 错误做法
test_github.py  # 禁止在根目录创建
src/test_github.py  # 禁止在src目录创建
```

### 创建文档
```bash
# ✅ 正确做法
docs/API_GUIDE.md
docs/TROUBLESHOOTING.md

# ❌ 错误做法
API_GUIDE.md  # 禁止在根目录创建
TROUBLESHOOTING.md  # 禁止在根目录创建
```

### 创建源代码
```bash
# ✅ 正确做法
src/utils/new_helper.py
src/api/new_routes.py

# ❌ 错误做法
new_helper.py  # 禁止在根目录创建
utils/new_helper.py  # 应该放在src/下
```

## 🎉 遵循原则

这个结构遵循以下原则：

1. **KISS原则** - 简单直观，一目了然
2. ** separation of concerns** - 关注点分离
3. **DRY原则** - 不重复，不混乱
4. **标准化** - 符合Python项目最佳实践

## 🔄 维护责任

**每次添加新文件时，必须按照此规范放置！**

- 添加测试？ → 放 `tests/`
- 添加文档？ → 放 `docs/`  
- 添加功能？ → 放 `src/`
- 添加前端？ → 放 `static/`

**保持项目结构清晰，人人有责！** 🚀
