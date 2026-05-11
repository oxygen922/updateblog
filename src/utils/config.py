"""
配置管理器 - 加载和管理所有配置
"""
import os
from pathlib import Path
from typing import Optional
from dotenv import load_dotenv
from pydantic import Field, BaseModel
from pydantic_settings import BaseSettings


# 加载.env文件
load_dotenv()


class GitHubConfig(BaseModel):
    """GitHub配置"""
    token: str = Field(default_factory=lambda: os.getenv("GITHUB_TOKEN", ""))
    repo: str = Field(default_factory=lambda: os.getenv("GITHUB_REPO", ""))
    email: str = Field(default_factory=lambda: os.getenv("GITHUB_EMAIL", ""))
    branch: str = Field(default_factory=lambda: os.getenv("GITHUB_BRANCH", "main"))

    # 测试环境配置
    test_token: str = Field(default_factory=lambda: os.getenv("TEST_GITHUB_TOKEN", ""))
    test_repo: str = Field(default_factory=lambda: os.getenv("TEST_GITHUB_REPO", ""))
    test_email: str = Field(default_factory=lambda: os.getenv("TEST_GITHUB_EMAIL", ""))

    def validate(self) -> bool:
        """验证配置"""
        return bool(self.token and self.repo and self.email)


class DeepSeekConfig(BaseModel):
    """DeepSeek AI配置"""
    api_key: str = Field(default_factory=lambda: os.getenv("DEEPSEEK_API_KEY", ""))
    base_url: str = Field(default_factory=lambda: os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com"))
    target_audience: str = Field(default_factory=lambda: os.getenv("TARGET_AUDIENCE", "英语，欧美人群"))

    def validate(self) -> bool:
        """验证配置"""
        return bool(self.api_key)


class R2Config(BaseModel):
    """Cloudflare R2配置"""
    account_id: str = Field(default_factory=lambda: os.getenv("R2_ACCOUNT_ID", ""))
    access_key_id: str = Field(default_factory=lambda: os.getenv("R2_ACCESS_KEY_ID", ""))
    secret_access_key: str = Field(default_factory=lambda: os.getenv("R2_SECRET_ACCESS_KEY", ""))
    bucket_name: str = Field(default_factory=lambda: os.getenv("R2_BUCKET_NAME", ""))
    public_url: str = Field(default_factory=lambda: os.getenv("R2_PUBLIC_URL", ""))
    endpoint: Optional[str] = Field(default_factory=lambda: os.getenv("R2_ENDPOINT"))

    def validate(self) -> bool:
        """验证配置"""
        return bool(
            self.account_id and
            self.access_key_id and
            self.secret_access_key and
            self.bucket_name
        )


class UnsplashConfig(BaseModel):
    """Unsplash配置"""
    access_key: str = Field(default_factory=lambda: os.getenv("UNSPLASH_ACCESS_KEY", ""))

    def validate(self) -> bool:
        """验证配置"""
        return bool(self.access_key)


class IQSConfig(BaseModel):
    """阿里云IQS配置"""
    access_key_id: str = Field(default_factory=lambda: os.getenv("IQS_ACCESS_KEY_ID", ""))
    access_key_secret: str = Field(default_factory=lambda: os.getenv("IQS_ACCESS_KEY_SECRET", ""))
    endpoint: str = Field(default_factory=lambda: os.getenv("IQS_ENDPOINT", "https://cloudparse.aliyuncs.com"))

    def validate(self) -> bool:
        """验证配置"""
        return bool(self.access_key_id and self.access_key_secret)


class BrightDataConfig(BaseModel):
    """Bright Data配置"""
    api_key: str = Field(default_factory=lambda: os.getenv("BRIGHT_DATA_API_KEY", ""))
    zone: str = Field(default_factory=lambda: os.getenv("BRIGHT_DATA_ZONE", "web_unlocker1"))
    dataset_id: str = Field(default_factory=lambda: os.getenv("BRIGHT_DATA_DATASET_ID", ""))

    def validate(self) -> bool:
        """验证配置"""
        return bool(self.api_key and self.dataset_id)


class CollectorConfig(BaseModel):
    """文章采集配置"""
    max_articles_per_category: int = Field(
        default_factory=lambda: int(os.getenv("MAX_ARTICLES_PER_CATEGORY", "5"))
    )
    target_year: int = Field(
        default_factory=lambda: int(os.getenv("TARGET_YEAR", "2026"))
    )


class SchedulerConfig(BaseModel):
    """定时调度配置"""
    daily_time: str = Field(default_factory=lambda: os.getenv("SCHEDULER_DAILY_TIME", "02:00"))
    hourly_enabled: bool = Field(default_factory=lambda: bool(os.getenv("SCHEDULER_HOURLY_ENABLED", "False")))
    articles_per_category: int = Field(default_factory=lambda: int(os.getenv("SCHEDULER_ARTICLES_PER_CATEGORY", "15")))
    enabled: bool = Field(default_factory=lambda: bool(os.getenv("SCHEDULER_ENABLED", "True")))


class AppConfig(BaseSettings):
    """应用总配置"""
    project_root: Path = Field(default_factory=lambda: Path(__file__).parent.parent.parent)
    config_dir: Path = Field(default_factory=lambda: Path(__file__).parent.parent.parent / "config")
    logs_dir: Path = Field(default_factory=lambda: Path(__file__).parent.parent.parent / "logs")
    temp_dir: Path = Field(default_factory=lambda: Path(__file__).parent.parent.parent / "temp")

    github: GitHubConfig = Field(default_factory=GitHubConfig)
    deepseek: DeepSeekConfig = Field(default_factory=DeepSeekConfig)
    r2: R2Config = Field(default_factory=R2Config)
    unsplash: UnsplashConfig = Field(default_factory=UnsplashConfig)
    iqs: IQSConfig = Field(default_factory=IQSConfig)
    bright_data: BrightDataConfig = Field(default_factory=BrightDataConfig)
    collector: CollectorConfig = Field(default_factory=CollectorConfig)
    scheduler: SchedulerConfig = Field(default_factory=SchedulerConfig)

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        extra = "ignore"  # 忽略额外的环境变量

    def ensure_directories(self):
        """确保必要的目录存在"""
        self.logs_dir.mkdir(parents=True, exist_ok=True)
        self.temp_dir.mkdir(parents=True, exist_ok=True)
        self.config_dir.mkdir(parents=True, exist_ok=True)


# 全局配置实例
config = AppConfig()
config.ensure_directories()
