# 🚀 新仓库配置指南

## ⚠️ 重要：首次导入新仓库必读

当你首次将新仓库连接到此项目时，**必须**完成以下配置才能正常工作。

---

## 📋 配置检查清单

### 1. ✅ GitHub Token配置
**文件**: `config/repositories.json`

确认GitHub token有**repo完整权限**：
```json
{
  "token": "your_github_token_here",
  "repo": "username/repo-name",
  "branch": "master"
}
```

**获取Token**: GitHub Settings → Developer settings → Personal access tokens → Tokens (classic)
- ✅ `repo` (full control of private repositories)
- ✅ `workflow` (if using GitHub Actions)

---

### 2. ✅ 网站分类配置
**文件**: `frontend/config/site.config.ts`

确保`categories`配置与实际的文章分类匹配。

**示例**（科技博客）：
```typescript
categories: [
  { id: 'news-analysis', name: 'News & Analysis', description: '...' },
  { id: 'smartphones', name: 'Smartphones', description: '...' },
  { id: 'computing', name: 'Computing', description: '...' },
  { id: 'audio-sound', name: 'Audio & Sound', description: '...' },
  { id: 'smart-home', name: 'Smart Home', description: '...' },
  { id: 'wearables', name: 'Wearables', description: '...' },
  { id: 'photography', name: 'Photography', description: '...' }
]
```

---

### 3. ⚠️ **关键**: 修改文章生成脚本

**文件**: `frontend/scripts/generate-content.js`

**问题**: 此脚本默认硬编码了 `travel` 分类路径。

**必须修改为**：动态读取所有分类！

#### 🔧 修改步骤：

**当前脚本（旧）**：
```javascript
const CONTENT_DIR = path.join(__dirname, '..', 'content', 'articles', 'travel');
```

**修改为（新）**：
```javascript
const CONTENT_ROOT = path.join(__dirname, '..', 'content', 'articles');

function getAllCategories() {
  const categories = [];
  if (!fs.existsSync(CONTENT_ROOT)) {
    return categories;
  }
  
  const dirs = fs.readdirSync(CONTENT_ROOT).filter(f => {
    const fullPath = path.join(CONTENT_ROOT, f);
    return fs.statSync(fullPath).isDirectory();
  });
  
  return dirs;
}
```

完整的新脚本请参考：[docs/generate-content-fixed.js](../docs/generate-content-fixed.js)

**⚠️ 为什么必须修改**：
- Next.js构建时会运行 `node scripts/generate-content.js`
- 如果路径不匹配，生成空的 `articles-data.json`
- 导致网站首页显示 "Coming Soon"

---

### 4. ✅ 文章目录结构

确保文章按照以下结构推送：
```
content/articles/
├── news-analysis/
│   ├── 2026-05-08-article-title.md
│   └── ...
├── smartphones/
│   └── ...
└── ...
```

**分类ID** 必须与 `site.config.ts` 中的 `categories.id` 一致。

---

### 5. ✅ DeepSeek AI配置
**文件**: `src/utils/config.py`

确保DeepSeek API配置正确：
```python
DEEPSEEK = {
    "api_key": "sk-xxxxxxxxxxxxx",
    "base_url": "https://api.deepseek.com/v1"  # 或其他兼容API
}
```

**获取API Key**: https://platform.deepseek.com/

---

### 6. ✅ IQS（阿里云智能网页解析）配置（可选）

**文件**: 使用IQS采集的脚本

```python
IQS_ACCESS_KEY_ID = 'your_access_key'
IQS_ACCESS_KEY_SECRET = 'your_secret'
IQS_ENDPOINT = 'iqs.cn-zhangjiakou.aliyuncs.com'
```

**获取密钥**: 阿里云控制台 → 智能网页解析(IQS)

---

## 🧪 配置验证

完成配置后，运行以下命令验证：

```bash
# 1. 测试GitHub连接
python -c "from src.github.client import GitHubClient; print('✅ GitHub OK')"

# 2. 测试配置读取
python batch_collect_rewrite_push.py --dry-run

# 3. 测试文章生成脚本
cd frontend && node scripts/generate-content.js
```

---

## 🐛 常见问题

### Q1: 网站显示 "Coming Soon" 但文章已推送

**原因**: `generate-content.js` 路径不匹配

**解决**:
1. 检查 `frontend/config/site.config.ts` 中的分类ID
2. 确认 `content/articles/` 下有对应分类目录
3. 修改 `frontend/scripts/generate-content.js` 为动态读取模式
4. 推送修改并等待Cloudflare Pages重新构建

### Q2: 构建失败 "Content directory not found"

**原因**: 脚本中的分类路径不存在

**解决**:
```bash
# 检查实际有哪些分类
ls content/articles/

# 修改 generate-content.js 使用正确的分类
```

### Q3: 文章推送成功但网站没更新

**原因**: Cloudflare Pages缓存或构建未触发

**解决**:
1. 登录 Cloudflare Dashboard
2. 进入 affiniz.com → Builds
3. 检查最新构建状态
4. 必要时手动触发 "Retry deployment"

---

## 📝 新仓库配置流程

1. **克隆/连接新仓库**
   ```bash
   # 在 config/repositories.json 中添加
   {
     "token": "your_token",
     "repo": "username/new-repo",
     "branch": "master"
   }
   ```

2. **检查并修改 `frontend/config/site.config.ts`**
   - 更新 `categories` 为实际分类
   - 更新 `name`, `description` 等

3. **修改 `frontend/scripts/generate-content.js`**
   - 改为动态读取所有分类
   - 或者修改为正确的分类ID

4. **推送测试文章**
   ```bash
   python batch_collect_rewrite_push.py
   ```

5. **验证网站构建**
   - 检查Cloudflare Pages构建日志
   - 确认文章正常显示

---

## 🔗 相关文件

- **GitHub客户端**: `src/github/client.py`
- **配置读取器**: `src/github/config_reader.py`
- **批量采集脚本**: `batch_collect_rewrite_push.py`
- **文章生成脚本**: `frontend/scripts/generate-content.js`

---

## 📞 需要帮助？

如果遇到问题，检查：
1. GitHub token权限是否正确
2. site.config.ts 分类是否匹配
3. generate-content.js 是否已修改
4. Cloudflare Pages构建日志

**记住**: 每次导入新仓库，**必须**修改 `generate-content.js`！
