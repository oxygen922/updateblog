# AutoBlog Hub 自动化工作流使用指南

## 🎯 系统概述

AutoBlog Hub 是一个完全自动化的博客更新系统，可以：
1. **自动连接GitHub仓库**，读取网站导航分类
2. **智能生成2026年时效性关键词**（使用AI）
3. **批量采集最新文章**（XAI Web Search + Bright Data + AI改写）
4. **自动推送到GitHub仓库**

## 🚀 快速开始

### 1. 访问完整工作流页面

在浏览器中打开：
```
http://localhost:8000/full_workflow
```

### 2. 配置参数

#### 必填参数：
- **每个分类采集文章数**: 1-50（推荐3-5篇）
- **目标受众**: 例如"欧美科技爱好者"

#### 可选开关（默认都启用）：
- ✅ **智能采集V3** - 使用XAI + Bright Data + AI改写（推荐）
- ✅ **AI生成关键词** - 使用DeepSeek AI生成2026年时效性关键词
- ✅ **AI改写内容** - 自动改写为原创内容
- ✅ **图片处理** - 自动上传图片到R2
- ✅ **GitHub推送** - 自动推送到仓库

### 3. 点击"启动完整工作流"

系统会自动执行以下步骤：

#### 📋 步骤1: 读取GitHub仓库
- 从 `frontend/config/site.config.ts` 读取导航分类
- 如果配置文件不存在，从目录结构提取分类
- 自动检测每个分类的名称和描述

#### 🔍 步骤2: 生成搜索关键词
- 使用DeepSeek AI为每个分类生成具体的2026年新闻关键词
- 例如："Artificial Intelligence" → "GPT-5 release May 2026, AI breakthrough"

#### 📰 步骤3: 智能采集文章
- **方案1（优先）**: XAI Web Search搜索新闻 → Bright Data采集完整文章
- **方案2（备选）**: XAI X Search搜索推特讨论 → 直接改写
- 自动降级：方案1失败自动切换方案2

#### 🤖 步骤4: AI改写内容
- 使用DeepSeek AI改写为原创文章
- 保持核心信息，完全重新表述
- 添加专业分析和见解
- 800-1000字，面向目标受众

#### 🖼️ 步骤5: 图片处理
- 提取文章中的图片
- 上传到R2存储
- 自动生成Unsplash封面图（如果没有图片）

#### 🚀 步骤6: 推送到GitHub
- 生成Markdown文件
- 按分类组织文件结构
- 批量提交到仓库

## ⚡ 性能对比

| 方案 | 耗时 | 质量 | 成本 |
|------|------|------|------|
| Deep Lookup（旧） | 5-10分钟 | 高 | 高 |
| **智能采集V3（新）** | **1-2分钟** | **高** | **低** |
| RSS采集（降级） | 10-30秒 | 中 | 低 |

**速度提升**: 5-10倍 ⚡

## 📊 实时监控

工作流执行过程中，你会看到：
- ✅ 实时进度条（0-100%）
- ✅ 每个步骤的执行状态
- ✅ WebSocket实时推送进度消息
- ✅ 最终统计结果

示例输出：
```
处理的分类: 7
采集的文章: 10
AI改写的文章: 10
图片处理: 10
GitHub推送: 10
```

## 🎯 示例场景

### 场景1: 科技博客
**分类**: Artificial Intelligence, Smartphones, Gaming
**生成关键词**:
- "Artificial Intelligence" → "GPT-5 release May 2026, AI breakthrough"
- "Smartphones" → "iPhone 18 Pro review May 2026"
- "Gaming" → "PlayStation 6 announcement 2026"

**采集时间**: 约2-3分钟（3个分类 × 3篇文章）

### 场景2: 新闻网站
**分类**: Business, Technology, Science
**生成关键词**:
- "Business" → "stock market May 2026, tech investments"
- "Technology" → "latest tech innovations 2026"
- "Science" → "scientific discoveries May 2026"

**采集时间**: 约2-3分钟（3个分类 × 3篇文章）

## 🔧 高级配置

### 环境变量 (.env)
```bash
# GitHub配置
GITHUB_TOKEN=ghp_xxx
GITHUB_REPO=owner/repo
GITHUB_EMAIL=your@email.com

# DeepSeek AI（关键词生成 + 文章改写）
DEEPSEEK_API_KEY=sk-xxx

# XAI（Grok-4.3，搜索API）
XAI_API_KEY=xai-xxx

# Bright Data（web_unlocker1代理）
BRIGHT_DATA_API_KEY=xxx
BRIGHT_DATA_ZONE_PASSWORD=r5j008haap4i
```

### 文件位置
- **配置读取**: `frontend/config/site.config.ts`（GitHub仓库）
- **文章输出**: `frontend/content/articles/YYYY-MM/category-name/`
- **任务记录**: `temp/tasks.json`
- **执行历史**: `data/execution_records.json`

## 🐛 故障排查

### 问题1: 无法读取GitHub分类
**解决方案**:
1. 检查GITHUB_TOKEN是否有权限
2. 确认仓库中有 `frontend/config/site.config.ts` 文件
3. 系统会自动降级到目录结构提取

### 问题2: 采集失败
**解决方案**:
1. 检查XAI_API_KEY是否有效
2. 检查Bright Data代理是否正常
3. 系统会自动降级到推特采集（方案2）

### 问题3: AI改写失败
**解决方案**:
1. 检查DEEPSEEK_API_KEY是否有效
2. 查看错误日志了解具体原因
3. 系统会使用原文继续执行

## 📈 性能优化建议

1. **分类数量**: 建议不超过10个分类
2. **文章数量**: 建议每个分类3-5篇
3. **执行频率**: 建议每天1-2次（避免频繁采集）
4. **目标受众**: 明确定位（如"欧美科技爱好者"）

## 🎉 总结

使用AutoBlog Hub，你只需要：
1. ✅ 在GitHub仓库配置网站分类
2. ✅ 访问工作流页面
3. ✅ 点击"启动完整工作流"
4. ✅ 等待2-3分钟
5. ✅ 查看自动推送的文章

**完全自动化，无需手动输入分类！** 🚀
