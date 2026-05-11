# 仓库首次导入初始化指南

---

## 🔴 必须修改的文件（4个）

### 1. `frontend/package.json`

**作用：** 定义项目名称和依赖关系

**需要修改的字段：**
```json
{
  "name": "your-new-project-name",  // 改成你的项目名
  "version": "1.0.0"
}
```

**注意事项：**
- 项目名使用小写字母和连字符
- 不要使用中文或特殊字符
- 确保名称在你的项目中是唯一的

---

### 2. `frontend/wrangler.toml` ⭐ **最重要！**

**作用：** Cloudflare Workers 部署配置

**必须修改的字段：**
```toml
name = "your-unique-project-name"  # 项目名称（全局唯一）
account_id = "YOUR_CLOUDFLARE_ACCOUNT_ID"  # 你的 Cloudflare 账户 ID
compatibility_date = "2024-01-01"

# 环境变量
[vars]
ENVIRONMENT = "production"
```

**如何获取 Cloudflare Account ID：**

1. 登录 [Cloudflare Dashboard](https://dash.cloudflare.com/)
2. 在右侧边栏找到 "Get your Account ID"
3. 点击复制按钮
4. 粘贴到 `wrangler.toml` 的 `account_id` 字段

**⚠️ 常见错误：**

| 错误 | 原因 | 解决方法 |
|------|------|----------|
| `Worker with name already exists` | name 与现有项目冲突 | 使用更具体的名称，如 `my-site-prod` |
| `Account ID is invalid` | Account ID 格式错误 | 重新从 Dashboard 复制，确保没有多余空格 |
| `Authentication error` | 未登录 Cloudflare | 运行 `npx wrangler login` |

---

### 3. `frontend/config/site.config.ts`

**作用：** 网站的核心配置文件

**必须修改的字段：**
```typescript
export const siteConfig: SiteConfig = {
  // 基本信息
  name: 'Your Website Name',           // 网站名称
  description: 'Website description',   // SEO 描述
  url: 'https://your-domain.com',       // 网站域名

  // 导航分类
  categories: [
    {
      id: 'unique-id',           // 唯一标识符（英文）
      name: 'Display Name',      // 显示名称（可以是中文）
      slug: 'url-slug',          // URL 友好名称
      icon: '🎯',               // 分类图标（emoji）
      description: 'Description' // 分类描述
    }
    // ... 添加更多分类
  ],

  // 作者信息
  author: {
    name: 'Your Name',
    email: 'your@email.com',
    url: 'https://your-website.com'
  }
}
```

**注意事项：**
- `url` 字段必须包含 `https://` 或 `http://`
- `categories.id` 必须是唯一的英文标识符
- 可以删除不需要的分类，或添加新分类

---

### 4. `frontend/lib/articles-data.json` ⭐ **核心文件！**

**作用：** 存储所有文章数据，网站从这里读取文章内容

**文件结构：**
```json
[
  {
    "slug": "article-unique-id",
    "title": "文章标题",
    "date": "2026-05-11",
    "category": "News",
    "tags": ["标签1", "标签2"],
    "author": "作者名",
    "featuredImage": "https://example.com/cover.jpg",
    "excerpt": "文章摘要",
    "content": "文章完整内容，支持 Markdown 格式",
    "images": ["https://example.com/cover.jpg"]
  }
]
```

**字段说明：**

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `slug` | string | ✅ | URL 友好的唯一标识符，如 `my-first-post` |
| `title` | string | ✅ | 文章标题 |
| `date` | string | ✅ | 发布日期，格式 `YYYY-MM-DD` |
| `category` | string | ✅ | 分类名称，必须与 `site.config.ts` 中的分类匹配 |
| `tags` | array | ❌ | 标签数组 |
| `author` | string | ✅ | 作者名称 |
| `featuredImage` | string | ❌ | 封面图片 URL |
| `excerpt` | string | ✅ | 文章摘要 |
| `content` | string | ✅ | 文章内容（支持 Markdown） |
| `images` | array | ❌ | 文章图片 URL 数组 |

**添加新文章：**

```bash
# 方式一：直接编辑 JSON
# 打开 frontend/lib/articles-data.json
# 在数组中添加新的文章对象

# 方式二：使用脚本（如果有提供）
npm run add-article
```

---

## 🟡 建议修改的文件（3个）

### 5. `frontend/public/manifest.json`

**作用：** PWA（渐进式 Web 应用）配置

**修改内容：**
```json
{
  "name": "Your Website Name",
  "short_name": "Website",
  "description": "Your website description",
  "start_url": "/",
  "display": "standalone",
  "background_color": "#ffffff",
  "theme_color": "#000000",
  "icons": [
    {
      "src": "/icon-192.png",
      "sizes": "192x192",
      "type": "image/png"
    },
    {
      "src": "/icon-512.png",
      "sizes": "512x512",
      "type": "image/png"
    }
  ]
}
```

---

### 6. `frontend/tailwind.config.ts`

**作用：** 网站颜色主题配置

**修改品牌颜色：**
```typescript
theme: {
  extend: {
    colors: {
      brand: {
        primary: '#YOUR_COLOR',    // 主色调
        secondary: '#YOUR_COLOR',  // 辅助色
        accent: '#YOUR_COLOR',     // 强调色
        dark: '#YOUR_COLOR',       // 深色背景
        light: '#YOUR_COLOR',      // 浅色背景
        bg: '#YOUR_COLOR'          // 主背景
      }
    }
  }
}
```

**颜色选择工具：**
- [Coolors](https://coolors.co/) - 配色方案生成器
- [Adobe Color](https://color.adobe.com/) - 专业配色工具

---

### 7. `frontend/public/favicon.svg` 和图标

**作用：** 网站图标，显示在浏览器标签页

**图标尺寸：**
- `favicon.svg` - 矢量图标（推荐）
- `icon-192.png` - 192x192 PPI
- `icon-512.png` - 512x512 PPI
- `apple-touch-icon.png` - 180x180（iOS 设备）

**生成图标工具：**
- [favicon.io](https://favicon.io/) - 免费图标生成器
- [RealFaviconGenerator](https://realfavicongenerator.net/) - 高级图标生成

---

## 🚀 部署流程

### 本地测试

```bash
# 1. 进入前端目录
cd frontend

# 2. 安装依赖
npm install

# 3. 启动开发服务器
npm run dev

# 4. 访问 http://localhost:3000
```

**检查项目：**
- [ ] 网站能正常访问
- [ ] 文章列表能正常显示
- [ ] 文章详情页能正常打开
- [ ] 导航分类能正常切换
- [ ] 图片能正常加载
- [ ] 响应式布局正常（在手机上测试）



---

## 🔧 常见问题

### Q1: 部署后文章不显示

**A:** 检查以下几点：

1. `articles-data.json` 格式是否正确
   ```bash
   # 验证 JSON 格式
   cat frontend/lib/articles-data.json | jq .
   ```

2. 文章 `category` 字段是否与 `site.config.ts` 中的分类匹配

3. 检查浏览器控制台是否有错误信息

---

### Q2: Cloudflare 部署失败

**A:** 常见原因：

1. **Account ID 错误**
   - 重新从 Dashboard 复制 Account ID
   - 确保 `wrangler.toml` 中没有多余空格

2. **权限问题**
   ```bash
   # 重新登录
   npx wrangler logout
   npx wrangler login
   ```

3. **项目名称冲突**
   
   - 修改 `wrangler.toml` 中的 `name` 为唯一名称

---

### Q3: 如何批量更新文章？

**A:** 有三种方式：

1. **直接编辑 JSON**（适合少量文章）
2. **使用脚本导入**（适合批量）
3. **通过 API 更新**（需要后端支持）

建议创建一个备份脚本：
```bash
# 备份当前文章数据
cp frontend/lib/articles-data.json backup/articles-data-$(date +%Y%m%d).json
```

---

### Q4: 如何使用自定义域名？

**A:** 步骤如下：

1. 在 Cloudflare DNS 中添加你的域名
2. 在 Worker 设置中添加 Custom Domain
3. 等待 SSL 证书生成（自动）
4. 更新 `site.config.ts` 中的 `url` 字段

---

## 📚 资源链接

- **Cloudflare Workers 文档**: https://developers.cloudflare.com/workers/
- **Next.js 文档**: https://nextjs.org/docs
- **Wrangler CLI 文档**: https://developers.cloudflare.com/workers/wrangler/
- **Tailwind CSS 文档**: https://tailwindcss.com/docs

---

## 🎉 完成！

现在你已经成功复制并配置了网站模板！

**下一步：**
1. 添加你的文章内容
2. 定制网站样式
3. 配置 SEO 优化
4. 部署到生产环境

祝你的网站运行顺利！🚀
