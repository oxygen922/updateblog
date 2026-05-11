"""
日志工具 - 统一的日志管理
"""
import sys
from pathlib import Path
from loguru import logger
from datetime import datetime

from .config import config


def setup_logger():
    """配置日志系统"""
    # 移除默认处理器
    logger.remove()

    # 控制台输出 - 彩色格式
    logger.add(
        sys.stderr,
        format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - <level>{message}</level>",
        level="INFO",
        colorize=True
    )

    # 文件输出 - 详细日志
    log_file = config.logs_dir / f"auto-updater-{datetime.now().strftime('%Y%m%d')}.log"
    logger.add(
        log_file,
        format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{function}:{line} - {message}",
        level="DEBUG",
        rotation="00:00",  # 每天午夜轮换
        retention="30 days",  # 保留30天
        compression="zip",  # 压缩旧日志
        encoding="utf-8"
    )

    # 错误日志单独记录
    error_log_file = config.logs_dir / "errors.log"
    logger.add(
        error_log_file,
        format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{function}:{line} - {message}",
        level="ERROR",
        rotation="00:00",
        retention="90 days",
        compression="zip",
        encoding="utf-8"
    )

    logger.info("日志系统初始化完成")
    logger.info(f"日志文件: {log_file}")

    return logger


# 初始化日志
setup_logger()


def get_logger():
    """获取logger实例"""
    return logger
