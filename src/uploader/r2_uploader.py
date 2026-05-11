"""
Cloudflare R2图片上传器
"""
import json
import re
import hashlib
import io  # 老王修复：提前导入io模块，避免使用时未定义
from pathlib import Path
from typing import Dict, List, Optional, Any
from datetime import datetime

try:
    import boto3
    from botocore.client import Config as BotoConfig
    from PIL import Image
    import requests
except ImportError:
    boto3 = None
    print("[WARNING] boto3 or pillow not installed. Run: pip install boto3 pillow requests")

from ..utils.logger import get_logger
from ..utils.config import config

logger = get_logger()


class R2Uploader:
    """Cloudflare R2图片上传器"""

    def __init__(
        self,
        account_id: str = None,
        access_key_id: str = None,
        secret_access_key: str = None,
        bucket_name: str = None,
        endpoint: str = None,
        public_url: str = None
    ):
        """
        初始化R2上传器

        Args:
            account_id: R2 Account ID
            access_key_id: Access Key ID
            secret_access_key: Secret Access Key
            bucket_name: 存储桶名称
            endpoint: R2端点
            public_url: 公共访问URL
        """
        if not boto3:
            raise ImportError("boto3 package is required. Run: pip install boto3")

        self.account_id = account_id or config.r2.account_id
        self.access_key_id = access_key_id or config.r2.access_key_id
        self.secret_access_key = secret_access_key or config.r2.secret_access_key
        self.bucket_name = bucket_name or config.r2.bucket_name

        # 检查配置是否完整
        self.configured = bool(
            self.account_id and
            self.access_key_id and
            self.secret_access_key and
            self.bucket_name
        )

        if not self.configured:
            logger.warning("R2配置不完整，图片上传功能将被跳过")
            self.endpoint = None
            self.public_url = None
            self.s3_client = None
            return

        # R2端点
        if endpoint:
            self.endpoint = endpoint
        else:
            self.endpoint = f"https://{self.account_id}.r2.cloudflarestorage.com"

        # 公共URL
        if public_url:
            self.public_url = public_url
        else:
            # 优先使用配置中的public_url，否则使用默认格式
            self.public_url = config.r2.public_url or f"https://pub-{self.account_id}.r2.dev"

        # 初始化S3客户端（R2兼容S3 API）
        self.s3_client = boto3.client(
            's3',
            endpoint_url=self.endpoint,
            aws_access_key_id=self.access_key_id,
            aws_secret_access_key=self.secret_access_key,
            config=BotoConfig(signature_version='s3v4')
        )

        # 初始化已使用图片集合（去重用）
        self.used_images = self._load_used_images()

        logger.info(f"R2上传器初始化完成 (bucket: {self.bucket_name})")
        logger.info(f"已加载 {len(self.used_images)} 个已使用图片记录")

    def _load_used_images(self) -> set:
        """加载已使用的图片URL集合"""
        try:
            # 从data/used_images.json加载
            used_file = Path('data/used_images.json')
            if used_file.exists():
                with open(used_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    return set(data.get('images', []))
            return set()
        except Exception as e:
            logger.warning(f"加载已使用图片记录失败: {e}")
            return set()

    def _save_used_images(self):
        """保存已使用的图片URL集合"""
        try:
            # 保存到data/used_images.json
            used_file = Path('data/used_images.json')
            used_file.parent.mkdir(exist_ok=True)

            data = {
                'images': list(self.used_images),
                'last_updated': datetime.now().isoformat()
            }

            with open(used_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)

            logger.debug(f"已保存 {len(self.used_images)} 个已使用图片记录")
        except Exception as e:
            logger.warning(f"保存已使用图片记录失败: {e}")

    def add_used_image(self, image_url: str):
        """添加已使用的图片URL"""
        self.used_images.add(image_url)
        self._save_used_images()

    def is_image_used(self, image_url: str) -> bool:
        """检查图片是否已使用"""
        return image_url in self.used_images

    def check_image_quality(self, image_data: bytes) -> Dict[str, Any]:
        """
        检查图片质量

        Args:
            image_data: 图片数据

        Returns:
            质量检查结果字典
        """
        try:
            img = Image.open(io.BytesIO(image_data))

            result = {
                "width": img.width,
                "height": img.height,
                "size_bytes": len(image_data),
                "format": img.format,
                "is_quality_good": True,
                "reason": ""
            }

            # 检查尺寸（宽度小于600px认为质量过低）
            if img.width < 600:
                result["is_quality_good"] = False
                result["reason"] = f"图片宽度过小: {img.width}px (要求>=600px)"

            # 检查文件大小（小于10KB认为质量过低）
            elif len(image_data) < 10 * 1024:
                result["is_quality_good"] = False
                result["reason"] = f"文件太小: {len(image_data)/1024:.1f}KB (要求>=10KB)"

            # 检查宽高比（异常的宽高比可能是占位图）
            aspect_ratio = img.width / img.height if img.height > 0 else 0
            if aspect_ratio < 0.3 or aspect_ratio > 3.0:
                result["is_quality_good"] = False
                result["reason"] = f"宽高比异常: {aspect_ratio:.2f} (要求0.3-3.0)"

            return result

        except Exception as e:
            logger.error(f"图片质量检查失败: {e}")
            return {
                "width": 0,
                "height": 0,
                "size_bytes": len(image_data),
                "format": "unknown",
                "is_quality_good": False,
                "reason": f"无法解析图片: {str(e)}"
            }

    def upload_image(self, image_url: str, article_id: str = "", check_quality: bool = True) -> Optional[str]:
        """
        下载并上传单张图片到R2

        Args:
            image_url: 图片URL
            article_id: 文章ID（用于组织目录）

        Returns:
            R2公共URL，失败返回None
        """
        if not self.configured:
            logger.debug("R2配置不完整，跳过图片上传")
            return None

        try:
            logger.debug(f"上传图片: {image_url}")

            # 老王修复：跳过相对路径URL
            if image_url.startswith('//'):
                image_url = 'https:' + image_url
            elif image_url.startswith('/'):
                logger.debug(f"跳过相对路径URL: {image_url}")
                return None
            elif not image_url.startswith(('http://', 'https://')):
                logger.debug(f"跳过无效URL: {image_url}")
                return None

            # 下载图片
            response = requests.get(image_url, timeout=15, stream=True)
            if response.status_code != 200:
                logger.error(f"下载图片失败: {response.status_code}")
                return None

            # 读取图片数据
            image_data = response.content

            # 质量检查（如果启用）
            if check_quality:
                quality_result = self.check_image_quality(image_data)
                if not quality_result["is_quality_good"]:
                    logger.warning(f"图片质量不合格: {quality_result['reason']}")
                    return None  # 返回None，提示使用Unsplash替代

            # 检查是否为SVG（无法优化）
            content_type = response.headers.get('Content-Type', '')
            is_svg = 'svg' in content_type.lower() or image_url.endswith('.svg')

            if is_svg:
                # SVG直接上传，不优化
                logger.debug(f"SVG图片，跳过优化")
                optimized_data = image_data
                content_type_ext = 'image/svg+xml'
            else:
                # 优化图片
                optimized_data = self._optimize_image(image_data)
                content_type_ext = 'image/webp'

            # 生成R2对象键
            object_key = self._generate_object_key(image_url, article_id)

            # 上传到R2
            self.s3_client.put_object(
                Bucket=self.bucket_name,
                Key=object_key,
                Body=optimized_data,
                ContentType=content_type_ext
            )

            # 返回公共URL
            public_url = f"{self.public_url}/{object_key}"
            logger.debug(f"图片上传成功: {public_url}")
            return public_url

        except Exception as e:
            logger.error(f"上传图片失败: {image_url}, 错误: {e}")
            return None

    def upload_images(self, image_urls: List[str], article_id: str = "") -> Dict[str, str]:
        """
        批量上传图片

        Args:
            image_urls: 图片URL列表
            article_id: 文章ID

        Returns:
            {原始URL: R2 URL} 映射字典
        """
        if not self.configured:
            logger.warning("R2配置不完整，跳过图片上传")
            return {}

        results = {}

        for url in image_urls:
            try:
                r2_url = self.upload_image(url, article_id)
                if r2_url:
                    results[url] = r2_url
            except Exception as e:
                logger.error(f"上传图片失败: {url}, 错误: {e}")

        logger.info(f"批量上传完成: {len(results)}/{len(image_urls)}")
        return results

    def process_article_images(self, article: Dict[str, Any], article_id: str = "") -> Dict[str, Any]:
        """
        处理文章中的所有图片

        Args:
            article: 文章数据
            article_id: 文章ID

        Returns:
            更新后的文章数据
        """
        # 提取文章中的图片URL
        images = article.get('images', [])

        # 批量上传
        url_mapping = self.upload_images(images, article_id)

        # 老王修复：更新images数组为R2 URL（保持顺序）
        r2_images = []
        for original_url in images:
            if original_url in url_mapping:
                r2_images.append(url_mapping[original_url])
            else:
                # 上传失败的保留原始URL
                r2_images.append(original_url)
        article['images'] = r2_images

        # 更新文章内容中的图片链接
        content = article.get('content', '')
        for original_url, r2_url in url_mapping.items():
            content = content.replace(original_url, r2_url)

        article['content'] = content
        article['images_mapped'] = url_mapping

        return article

    def _optimize_image(self, image_data: bytes, max_size: int = 1024*1024) -> bytes:
        """
        优化图片：调整尺寸、转换格式、压缩

        Args:
            image_data: 原始图片数据
            max_size: 最大文件大小（字节）

        Returns:
            优化后的图片数据
        """
        try:
            # 打开图片
            img = Image.open(io.BytesIO(image_data))

            # 转换为RGB（如果需要）
            if img.mode in ('RGBA', 'LA', 'P'):
                # 创建白色背景
                background = Image.new('RGB', img.size, (255, 255, 255))
                if img.mode == 'P':
                    img = img.convert('RGBA')
                background.paste(img, mask=img.split()[-1] if img.mode in ('RGBA', 'LA') else None)
                img = background
            elif img.mode != 'RGB':
                img = img.convert('RGB')

            # 调整尺寸（最大宽度1920px）
            max_width = 1920
            if img.width > max_width:
                ratio = max_width / img.width
                new_height = int(img.height * ratio)
                img = img.resize((max_width, new_height), Image.Resampling.LANCZOS)

            # 转换为WebP格式并压缩
            output = io.BytesIO()
            img.save(output, format='WebP', quality=85, method=6)
            optimized_data = output.getvalue()

            # 如果还是太大，继续降低质量
            quality = 85
            while len(optimized_data) > max_size and quality > 50:
                quality -= 10
                output = io.BytesIO()
                img.save(output, format='WebP', quality=quality, method=6)
                optimized_data = output.getvalue()

            logger.debug(f"图片优化完成: {len(image_data)} -> {len(optimized_data)} bytes")
            return optimized_data

        except Exception as e:
            logger.error(f"图片优化失败: {e}")
            return image_data  # 返回原图

    def _generate_object_key(self, image_url: str, article_id: str = "") -> str:
        """
        生成R2对象键

        Args:
            image_url: 原始图片URL
            article_id: 文章ID

        Returns:
            对象键
        """
        # 生成日期目录
        date_path = datetime.now().strftime("%Y/%m/%d")

        # 生成文件名（使用URL的hash）
        url_hash = hashlib.md5(image_url.encode()).hexdigest()[:12]

        # 提取文件扩展名
        ext = Path(image_url).suffix or '.jpg'

        # 构建对象键
        if article_id:
            object_key = f"articles/{article_id}/{date_path}/{url_hash}.webp"
        else:
            object_key = f"images/{date_path}/{url_hash}.webp"

        return object_key

    def generate_cover_image(
        self,
        keywords: str,
        article_id: str = "",
        unsplash_access_key: str = None,
        max_retries: int = 10
    ) -> Optional[str]:
        """
        使用Unsplash生成封面图并上传到R2（带去重检查）

        Args:
            keywords: Unsplash搜索关键词
            article_id: 文章ID
            unsplash_access_key: Unsplash API密钥
            max_retries: 最大重试次数（避免重复图片）

        Returns:
            R2公共URL
        """
        if not self.configured:
            logger.warning("R2配置不完整，跳过封面图生成")
            return None

        try:
            if not unsplash_access_key:
                # 使用配置中的Unsplash API Key
                unsplash_access_key = config.unsplash.access_key

            if not unsplash_access_key:
                logger.warning("未配置Unsplash API密钥")
                return None

            # 尝试多次，直到找到未使用的图片
            for attempt in range(max_retries):
                # 从Unsplash搜索图片（添加随机参数确保不重复）
                unsplash_url = self._search_unsplash(keywords, unsplash_access_key, attempt)
                if not unsplash_url:
                    continue

                # 检查图片是否已使用
                if self.is_image_used(unsplash_url):
                    logger.debug(f"图片已使用，重试 ({attempt+1}/{max_retries}): {unsplash_url[:60]}")
                    continue

                # 上传到R2
                cover_id = f"{article_id}/cover" if article_id else "cover"
                r2_url = self.upload_image(unsplash_url, cover_id)

                if r2_url:
                    # 记录已使用的图片
                    self.add_used_image(unsplash_url)
                    logger.info(f"生成封面图成功（尝试{attempt+1}次）")
                    return r2_url
                else:
                    logger.warning(f"上传R2失败，重试 ({attempt+1}/{max_retries})")
                    continue

            logger.warning(f"生成封面图失败：已尝试{max_retries}次，仍无法找到未使用的图片")
            return None

        except Exception as e:
            logger.error(f"生成封面图失败: {e}")
            return None

    def _search_unsplash(self, keywords: str, access_key: str, attempt: int = 0) -> Optional[str]:
        """
        从Unsplash搜索图片（添加随机参数确保不重复）

        Args:
            keywords: 搜索关键词
            access_key: Unsplash API密钥
            attempt: 当前尝试次数（用于生成不同的随机参数）

        Returns:
            图片URL
        """
        try:
            import random

            url = f"https://api.unsplash.com/search/photos"

            # 生成随机参数确保每次搜索结果不同
            # 使用attempt作为种子，确保不同的尝试得到不同的结果
            random.seed(attempt + hash(keywords) % 1000)
            random_page = random.randint(1, 20)  # 扩大到1-20页
            random_order_by = random.choice(['relevant', 'latest', 'popular'])  # 增加popular选项

            params = {
                "query": keywords,
                "per_page": 1,
                "page": random_page,  # 随机页码
                "order_by": random_order_by,  # 随机排序
                "orientation": "landscape"
            }
            headers = {
                "Authorization": f"Client-ID {access_key}"
            }

            logger.debug(f"Unsplash搜索参数: page={random_page}, order_by={random_order_by}, attempt={attempt}")

            response = requests.get(url, params=params, headers=headers, timeout=10)
            if response.status_code != 200:
                logger.error(f"Unsplash API错误: {response.status_code}")
                return None

            data = response.json()
            results = data.get("results", [])
            if not results:
                logger.warning(f"Unsplash未找到图片: {keywords}")
                return None

            # 从结果中随机选择一张（确保不重复）
            selected_image = random.choice(results) if len(results) > 1 else results[0]

            # 返回图片URL
            image_url = selected_image["urls"]["regular"]
            image_id = selected_image.get("id", "unknown")

            logger.debug(f"Unsplash图片: {image_url[:80]}... (ID: {image_id})")
            return image_url

        except Exception as e:
            logger.error(f"Unsplash搜索失败: {e}")
            return None

