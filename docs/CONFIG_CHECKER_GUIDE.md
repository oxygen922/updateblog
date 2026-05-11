# 🚀 AutoBlog Hub - 仓库配置检查工具使用指南

## 📋 快速开始

### 1. 独立运行配置检查工具

```bash
# 基本用法
python repository_config_checker.py <owner/repo> [branch]

# 示例
python repository_config_checker.py oxygen922/testsitetem master
```

### 2. 通过API进行仓库初始化

```bash
POST /api/initialize/repository
{
  "token": "ghp_xxx",
  "repo": "oxygen922/testsitetem",
  "email": "user@example.com",
  "branch": "master",
  "frequency": "medium"
}
```

## 🔍 配置检查项目

### 必需检查项

1. **GitHub连接性**
   - Token权限验证
   - 仓库访问权限
   - 分支存在性检查

2. **配置文件完整性**
   - `frontend/config/site.config.ts`
   - `frontend/lib/content.ts`
   - `frontend/scripts/generate-content.js`
   - `frontend/package.json`

3. **目录结构正确性**
   - `frontend/config/`
   - `frontend/lib/`
   - `frontend/scripts/`
   - `frontend/content/articles/` (⚠️ 关键路径)

4. **路径配置一致性**
   - 文章保存路径: `frontend/content/articles/`
   - 配置读取路径: `frontend/config/`
   - JSON生成路径: `frontend/lib/`

5. **Cloudflare构建兼容性**
   - 构建脚本包含 `generate-content.js`
   - 文章目录路径正确
   - Next.js版本兼容

## 📝 初始化流程详解

### 阶段1: 预检查

```python
# 1. 验证GitHub Token
GET /api/validate/github

# 2. 读取网站配置
自动解析 site.config.ts 获取分类信息
```

### 阶段2: 目录创建

```python
# 自动为每个分类创建目录结构
frontend/content/articles/
├── news-analysis/
│   └── README.md
├── smartphones/
│   └── README.md
└── ...
```

### 阶段3: 配置验证

```python
# 验证路径配置
- generate-content.js 中的 CONTENT_ROOT 路径
- package.json 中的 build 脚本
- 文章格式 frontmatter 规范
```

### 阶段4: 部署触发

```python
# 提交初始结构并触发Cloudflare构建
- 创建分类目录和README
- 提交到GitHub
- Cloudflare自动检测并重新部署
```

## ⚠️ 常见配置问题

### 问题1: 文章路径错误

**症状：** Cloudflare构建失败，找不到文章目录
**原因：** 文章在 `content/articles/` 而不是 `frontend/content/articles/`
**解决：** 确保文章保存在 `frontend/content/articles/`

### 问题2: 配置文件缺失

**症状：** 无法读取网站配置
**原因：** `site.config.ts` 缺失或格式错误
**解决：** 检查配置文件是否存在且格式正确

### 问题3: 构建脚本错误

**症状：** `generate-content.js` 无法生成JSON
**原因：** 构建命令缺少内容生成步骤
**解决：** 确保 `build` 脚本包含 `generate-content.js`

## 🔧 自动修复功能

配置检查工具会自动尝试修复以下问题：

1. **创建缺失目录**
2. **生成README文件**
3. **重置JSON数据**
4. **触发重新部署**

## 📊 检查报告格式

```json
{
  "success": true,
  "message": "✅ 仓库配置检查通过",
  "checks": {
    "github_connection": "✅ 正常",
    "config_files": "✅ 完整",
    "directory_structure": "✅ 正确",
    "path_configuration": "✅ 一致",
    "build_compatibility": "✅ 兼容"
  },
  "warnings": [],
  "issues": [],
  "recommendations": []
}
```

## 🚀 集成到工作流

### 每次录入新仓库时的标准流程

1. **验证配置**
   ```bash
   python repository_config_checker.py owner/repo
   ```

2. **执行初始化**
   ```bash
   POST /api/initialize/repository
   ```

3. **验证部署**
   ```bash
   # 等待3-5分钟后检查网站
   curl https://your-domain.com/
   ```

4. **创建测试任务**
   ```bash
   POST /api/tasks/create
   ```

## 📚 相关文档

- [完整初始化流程](./REPOSITORY_INITIALIZATION.md)
- [API文档](./API.md)
- [故障排除](./TROUBLESHOOTING.md)

---

**更新时间：** 2026-05-08
**版本：** 1.0.0
