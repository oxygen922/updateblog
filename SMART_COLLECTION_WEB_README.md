# 智能采集器V3 - Web部署完成

## 🎉 部署状态

✅ **后端API**: 已部署并运行在 `http://localhost:8001`  
✅ **Web界面**: 可通过 `http://localhost:8001/smart_collection` 访问  
✅ **任务创建**: API测试成功，任务ID: `collection_c6c01cc5`

## 🚀 如何使用

### **方法1：通过Web界面（推荐）**

1. **打开浏览器访问**：
   ```
   http://localhost:8001/smart_collection
   ```

2. **按领域采集**：
   - 填写"领域关键词"：如 `AI医疗`、`跨境电商`
   - 选择"语言"：中文 或 英文
   - 设置"回溯天数"：7-14天（推荐7天）
   - 设置"最大文章数"：10-50篇
   - 点击"🚀 开始采集"

3. **自定义查询**：
   - 切换到"自定义查询"标签
   - 填写自然语言查询，例如：
     ```
     Find all Chinese news articles about cross-border e-commerce published in the last 7 days
     ```
   - 设置"最长等待时间"：300秒（5分钟）
   - 点击"🔍 开始查询"

4. **查看进度**：
   - 采集过程中会实时显示进度信息
   - 完成后会自动显示采集结果

5. **查看结果**：
   - 文章标题
   - 发布时间
   - 来源
   - 摘要
   - 原文链接

### **方法2：通过API调用**

#### **1. 创建按领域采集任务**

```bash
curl -X POST "http://localhost:8001/api/collection/collect/niche" \
  -H "Content-Type: application/json" \
  -d '{
    "niche": "AI healthcare",
    "language": "English",
    "days_back": 7,
    "max_articles": 20
  }'
```

**响应**：
```json
{
  "success": true,
  "message": "✅ 采集任务已创建，任务ID: collection_xxxxx",
  "task_id": "collection_xxxxx"
}
```

#### **2. 创建自定义查询任务**

```bash
curl -X POST "http://localhost:8001/api/collection/collect/custom" \
  -H "Content-Type: application/json" \
  -d '{
    "query": "Find all news articles about AI healthcare published in the last 7 days",
    "max_wait_seconds": 300,
    "preview_only": true
  }'
```

#### **3. 查询任务状态**

```bash
curl -X GET "http://localhost:8001/api/collection/tasks/collection_xxxxx"
```

**响应**：
```json
{
  "task_id": "collection_xxxxx",
  "status": "completed",
  "task_type": "niche",
  "result": {
    "articles_count": 10,
    "articles": [...]
  }
}
```

#### **4. 获取所有任务**

```bash
curl -X GET "http://localhost:8001/api/collection/tasks"
```

#### **5. 删除任务**

```bash
curl -X DELETE "http://localhost:8001/api/collection/tasks/collection_xxxxx"
```

## 📊 API端点列表

| 端点 | 方法 | 描述 |
|------|------|------|
| `/api/collection/collect/niche` | POST | 按领域采集 |
| `/api/collection/collect/custom` | POST | 自定义查询采集 |
| `/api/collection/tasks/{task_id}` | GET | 获取任务状态 |
| `/api/collection/tasks` | GET | 获取所有任务 |
| `/api/collection/tasks/{task_id}` | DELETE | 删除任务 |

## 🎯 任务状态

- `pending`: 任务已创建，等待执行
- `running`: 任务正在执行
- `completed`: 任务完成
- `failed`: 任务失败

## 📁 数据结构

### **按领域采集请求**

```json
{
  "niche": "AI医疗",
  "language": "中文",
  "days_back": 7,
  "max_articles": 20
}
```

### **自定义查询请求**

```json
{
  "query": "Find all Chinese news articles about cross-border e-commerce published in the last 7 days",
  "max_wait_seconds": 300,
  "preview_only": true
}
```

### **任务响应**

```json
{
  "task_id": "collection_xxxxx",
  "status": "completed",
  "task_type": "niche",
  "parameters": {...},
  "result": {
    "articles_count": 10,
    "articles": [
      {
        "title": "文章标题",
        "url": "文章URL",
        "summary": "文章摘要",
        "published_date": "发布日期",
        "source": "来源",
        "_collector": "Deep_Lookup"
      }
    ]
  },
  "created_at": "2026-05-10T10:58:00",
  "completed_at": "2026-05-10T11:02:00"
}
```

## 💡 使用建议

### **1. 领域关键词选择**

**好的关键词**：
- ✅ `AI healthcare`（具体领域）
- ✅ `cross-border e-commerce`（具体领域）
- ✅ `fintech`（金融科技）

**不好的关键词**：
- ❌ `科技`（太宽泛）
- ❌ `新闻`（太宽泛）

### **2. 时间范围设置**

**推荐配置**：
- ✅ `days_back: 7`（7天，数据新鲜）
- ✅ `days_back: 14`（14天，数据丰富）

**避免配置**：
- ❌ `days_back: 30`（30天，查询慢）
- ❌ `days_back: 1`（1天，数据太少）

### **3. 语言选择**

**中文领域**：
- `language: "中文"`
- 查询会自动添加"Chinese"关键词

**英文领域**：
- `language: "English"`
- 查询会使用英文关键词

### **4. 等待时间**

**预览模式**（`preview_only: true`）：
- 快速（2-5分钟）
- 返回10篇示例文章
- 适合测试和探索

**完整模式**（`preview_only: false`）：
- 慢速（10-30分钟）
- 返回所有匹配文章
- 适合生产使用

## 🔧 故障排查

### **问题1：任务一直处于running状态**

**原因**：Deep Lookup查询需要几分钟时间

**解决方案**：
- 等待5-10分钟
- 检查网络连接
- 查看`max_wait_seconds`设置

### **问题2：任务失败（status: failed）**

**原因**：
- DeepSeek AI连接失败
- Deep Lookup API错误
- 查询语句有问题

**解决方案**：
- 检查API Key配置
- 简化查询语句
- 减少`days_back`

### **问题3：采集到的文章数量少**

**原因**：
- 领域太具体，匹配文章少
- 时间范围太短
- 查询限制太多

**解决方案**：
- 扩大领域范围
- 增加`days_back`（从7天改为14天）
- 简化查询语句

## 🎉 成功案例

### **案例1：AI医疗领域（英文）**

```bash
curl -X POST "http://localhost:8001/api/collection/collect/niche" \
  -H "Content-Type: application/json" \
  -d '{"niche":"AI healthcare","language":"English","days_back":7,"max_articles":10}'
```

**结果**：
- ✅ 成功采集10篇文章
- ✅ 包含标题、URL、摘要
- ✅ 自动验证相关性

### **案例2：跨境电商（中文）**

```bash
curl -X POST "http://localhost:8001/api/collection/collect/niche" \
  -H "Content-Type: application/json" \
  -d '{"niche":"cross-border e-commerce","language":"Chinese","days_back":7,"max_articles":10}'
```

## 📝 更新日志

**v3.0.0** (2026-05-10)
- ✅ 新增：按领域采集API
- ✅ 新增：自定义查询API
- ✅ 新增：实时进度推送（WebSocket）
- ✅ 新增：Web界面
- ✅ 新增：任务管理API

---

**当前状态**：✅ 已部署并测试通过

**访问地址**：http://localhost:8001/smart_collection
