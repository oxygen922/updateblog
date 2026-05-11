#!/usr/bin/env node
/**
 * 动态从所有分类目录生成文章 JSON
 *
 * 此脚本会：
 * 1. 扫描 content/articles/ 下的所有分类目录
 * 2. 从每个分类目录读取所有 .md 文件
 * 3. 解析 frontmatter 和内容
 * 4. 生成统一的 articles-data.json
 *
 * 适用于多分类博客系统
 */

const fs = require('fs');
const path = require('path');
const matter = require('gray-matter');

const CONTENT_ROOT = path.join(__dirname, '..', 'content', 'articles');
const OUTPUT_FILE = path.join(__dirname, '..', 'lib', 'articles-data.json');

/**
 * 获取所有分类目录
 */
function getAllCategories() {
  const categories = [];

  if (!fs.existsSync(CONTENT_ROOT)) {
    console.error('[prebuild] Content root directory not found:', CONTENT_ROOT);
    return categories;
  }

  const entries = fs.readdirSync(CONTENT_ROOT);
  const dirs = entries.filter(entry => {
    const fullPath = path.join(CONTENT_ROOT, entry);
    try {
      return fs.statSync(fullPath).isDirectory();
    } catch (e) {
      return false;
    }
  });

  return dirs;
}

/**
 * 生成文章数据 JSON
 */
function generate() {
  console.log('[prebuild] Generating articles JSON...');

  // 检查根目录是否存在
  if (!fs.existsSync(CONTENT_ROOT)) {
    console.error('[prebuild] Content directory not found:', CONTENT_ROOT);
    fs.writeFileSync(OUTPUT_FILE, '[]');
    console.log('[prebuild] Generated empty articles array');
    return;
  }

  // 获取所有分类
  const categories = getAllCategories();
  console.log('[prebuild] Found categories:', categories.join(', '));

  if (categories.length === 0) {
    console.warn('[prebuild] No categories found!');
    fs.writeFileSync(OUTPUT_FILE, '[]');
    return;
  }

  const allArticles = [];

  // 遍历每个分类
  categories.forEach(categoryId => {
    const categoryDir = path.join(CONTENT_ROOT, categoryId);

    if (!fs.existsSync(categoryDir)) {
      console.warn('[prebuild] Skipping missing category:', categoryId);
      return;
    }

    // 读取该分类的所有文章
    const files = fs.readdirSync(categoryDir).filter(f => f.endsWith('.md'));

    console.log(`[prebuild] Found ${files.length} articles in ${categoryId}`);

    files.forEach(file => {
      const filePath = path.join(categoryDir, file);

      try {
        const fileContent = fs.readFileSync(filePath, 'utf-8');
        const { data, content } = matter(fileContent);

        allArticles.push({
          slug: data.slug || file.replace(/\.md$/, ''),
          title: data.title || file,
          date: data.date || '',
          category: data.category || categoryId,
          categoryId: categoryId,  // 添加分类ID便于过滤
          tags: data.tags || [],
          author: data.author || 'LogicLoop Team',
          featuredImage: data.featuredImage || '',
          excerpt: data.excerpt || '',
          content: content,
        });
      } catch (e) {
        console.warn(`[prebuild] Failed to parse ${filePath}:`, e.message);
      }
    });
  });

  // 按日期排序（最新的在前）
  const validArticles = allArticles
    .filter(a => a.date && a.date !== '')
    .sort((a, b) => new Date(b.date).getTime() - new Date(a.date).getTime());

  // 写入JSON文件
  fs.writeFileSync(OUTPUT_FILE, JSON.stringify(validArticles, null, 2));

  console.log(`[prebuild] Generated ${validArticles.length} articles from ${categories.length} categories`);
  console.log(`[prebuild] Output: ${OUTPUT_FILE}`);

  // 按分类统计
  const categoryStats = {};
  validArticles.forEach(article => {
    const cat = article.categoryId || 'unknown';
    categoryStats[cat] = (categoryStats[cat] || 0) + 1;
  });

  console.log('[prebuild] Articles per category:', categoryStats);
}

// 执行生成
generate();
