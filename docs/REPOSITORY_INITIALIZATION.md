# 🚀 AutoBlog Hub - 仓库初始化完整流程

## 📋 初始化前检查清单

### 1. GitHub仓库配置
- ✅ GitHub Token权限：`repo`、`contents:write`
- ✅ 仓库分支：确认主分支名称（main/master）
- ✅ 仓库可见性：私有/公开

### 2. 网站结构要求
- ✅ **必须配置**：`frontend/config/site.config.ts`
- ✅ **必须配置**：`frontend/scripts/generate-content.js`
- ✅ **必须配置**：`frontend/lib/content.ts`
- ✅ **构建命令**：`node scripts/generate-content.js && next build`

## 🎯 仓库初始化步骤

### 步骤1：验证GitHub连接
```bash
# 使用AutoBlog Hub API验证
POST /api/validate/github
{
  "token": "ghp_xxx",
  "repo": "owner/repo",
  "email": "user@example.com",
  "branch": "main"
}
```

**预期返回：**
```json
{
  "valid": true,
  "repo_info": { "name": "repo-name" },
  "site_config": {
    "name": "网站名称",
    "categories": [ ... ]
  }
}
```

### 步骤2：检查网站配置文件

**关键配置检查：**

1. **site.config.ts** 必须包含：
```typescript
export const siteConfig = {
  name: '网站名称',
  categories: [
    { id: 'news-analysis', name: 'News & Analysis', slug: 'news-analysis', ... },
    { id: 'smartphones', name: 'Smartphones', slug: 'smartphones', ... }
  ]
}
```

2. **generate-content.js** 路径配置：
```javascript
const CONTENT_ROOT = path.join(__dirname, '..', 'content', 'articles');
// ⚠️ 必须指向相对于frontend目录的文章路径
```

3. **package.json** 构建脚本：
```json
{
  "scripts": {
    "build": "node scripts/generate-content.js && next build"
  }
}
```

### 步骤3：执行仓库初始化

**调用初始化API：**
```bash
POST /api/initialize/repository
{
  "token": "ghp_xxx",
  "repo": "owner/repo",
  "email": "user@example.com",
  "branch": "main",
  "frequency": "medium"
}
```

**自动执行：**
1. ✅ 读取 `site.config.ts` 获取分类
2. ✅ 为每个分类创建目录：`frontend/content/articles/{category_id}/`
3. ✅ 生成README文件说明分类用途
4. ✅ 提交初始结构到GitHub
5. ✅ 触发Cloudflare部署

### 步骤4：验证目录结构

**必需的目录结构：**
```
repo/
├── frontend/
│   ├── config/
│   │   └── site.config.ts          # 网站配置
│   ├── lib/
│   │   └── content.ts              # 内容加载逻辑
│   ├── scripts/
│   │   └── generate-content.js      # 文章生成脚本
│   ├── app/
│   │   └── page.tsx                # 首页
│   └── content/
│       └── articles/               # ⚠️ 关键：文章目录
│           ├── news-analysis/
│           │   └── README.md
│           ├── smartphones/
│           │   └── README.md
│           └── ...
└── package.json
```

### 步骤5：确认路径配置

**⚠️ 关键路径配置：**

1. **文章保存路径**：`frontend/content/articles/{category_id}/{date}/{slug}.md`
2. **配置文件路径**：`frontend/config/site.config.ts`
3. **JSON数据路径**：`frontend/lib/articles-data.json`

**常见路径问题：**
- ❌ `content/articles/` (错误)
- ✅ `frontend/content/articles/` (正确)

## 🔧 自动化配置检查

### 检查项目

1. **GitHub连接性**
2. **配置文件存在性**
3. **目录结构正确性**
4. **Cloudflare构建兼容性**
5. **文章格式规范**

### 修复操作

1. **自动创建缺失目录**
2. **自动修正路径配置**
3. **自动生成配置模板**
4. **自动触发重新部署**

## 📝 初始化完成检查

- [ ] GitHub Token有效且有权限
- [ ] 网站配置文件可读取
- [ ] 分类信息正确解析
- [ ] 文章目录结构正确
- [ ] Cloudflare构建成功
- [ ] 网站可访问且显示正常

## 🚨 常见问题解决

### 问题1：文章不显示
**原因：** 路径配置错误
**解决：** 确保文章在 `frontend/content/articles/` 而非 `content/articles/`

### 问题2：Cloudflare构建失败
**原因：** `generate-content.js` 找不到文章目录
**解决：** 检查脚本中的 `CONTENT_ROOT` 路径配置

### 问题3：分类页面空白
**原因：** `articles-data.json` 为空或格式错误
**解决：** 重新生成JSON并触发构建

## 📚 相关文档

- [部署指南](./DEPLOYMENT.md)
- [项目结构](./PROJECT_STRUCTURE.md)
- [API文档](./API.md)
- [故障排除](./TROUBLESHOOTING.md)

---

**创建时间：** 2026-05-08
**最后更新：** 2026-05-08
