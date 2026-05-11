"""
GitHub客户端 - 处理GitHub API操作
"""
import tempfile
import shutil
from pathlib import Path
from typing import Optional, Dict, Any, List
from github import Github, GithubException
from git import Repo, Actor

from ..utils.logger import get_logger
from ..utils.config import config

logger = get_logger()


class GitHubClient:
    """GitHub API客户端"""

    def __init__(self, token: str, repo_name: str, email: str, branch: str = None):
        """
        初始化GitHub客户端

        Args:
            token: GitHub Personal Access Token
            repo_name: 仓库名称 (格式: owner/repo)
            email: 用户邮箱
            branch: 分支名称 (None表示自动获取默认分支)
        """
        self.token = token
        self.repo_name = repo_name
        self.email = email

        # 初始化GitHub API客户端
        try:
            self.github = Github(token)
            self.repo = self.github.get_repo(repo_name)

            # 如果没有指定分支，自动获取默认分支
            if branch is None or branch.strip() == "":
                self.branch = self.repo.default_branch
                logger.info(f"自动获取默认分支: {self.branch}")
            else:
                self.branch = branch
                logger.info(f"使用指定分支: {self.branch}")

            logger.info(f"成功连接到仓库: {repo_name}, 分支: {self.branch}")
        except GithubException as e:
            logger.error(f"连接GitHub失败: {e}")
            raise

        # 临时克隆目录
        self.temp_clone_dir: Optional[Path] = None

    def clone_repo(self) -> Path:
        """
        克隆仓库到临时目录

        Returns:
            临时目录路径
        """
        logger.info(f"开始克隆仓库: {self.repo_name}")

        # 创建临时目录
        self.temp_clone_dir = Path(tempfile.mkdtemp(prefix="gh_clone_"))

        try:
            # 构建克隆URL（包含token）
            clone_url = f"https://{self.token}@github.com/{self.repo_name}.git"

            # 克隆仓库
            logger.info(f"克隆到临时目录: {self.temp_clone_dir}")
            Repo.clone_from(clone_url, self.temp_clone_dir, branch=self.branch)

            logger.success(f"仓库克隆成功: {self.temp_clone_dir}")
            return self.temp_clone_dir

        except Exception as e:
            logger.error(f"克隆仓库失败: {e}")
            # 清理临时目录
            if self.temp_clone_dir and self.temp_clone_dir.exists():
                shutil.rmtree(self.temp_clone_dir)
            raise

    def cleanup_clone(self):
        """清理克隆的临时目录"""
        if self.temp_clone_dir and self.temp_clone_dir.exists():
            logger.info(f"清理临时目录: {self.temp_clone_dir}")
            shutil.rmtree(self.temp_clone_dir)
            self.temp_clone_dir = None

    def get_file_content(self, file_path: str, ref: str = None) -> Optional[str]:
        """
        获取文件内容

        Args:
            file_path: 文件路径
            ref: 分支或commit引用（默认使用当前分支）

        Returns:
            文件内容字符串，失败返回None
        """
        try:
            if ref is None:
                ref = self.branch

            content_file = self.repo.get_contents(file_path, ref=ref)
            content = content_file.decoded_content.decode('utf-8')

            logger.info(f"成功读取文件: {file_path}")
            return content

        except GithubException as e:
            logger.error(f"读取文件失败 ({file_path}): {e}")
            return None

    def create_commit(
        self,
        message: str,
        files: Dict[str, str],
        branch: str = None
    ) -> bool:
        """
        创建提交并推送（使用Contents API，更安全）

        Args:
            message: 提交消息
            files: 文件字典 {路径: 内容}
            branch: 目标分支（默认使用初始化时的分支）

        Returns:
            是否成功
        """
        try:
            if branch is None:
                branch = self.branch

            import requests
            headers = {
                "Authorization": f"token {self.token}",
                "Accept": "application/vnd.github.v3+json"
            }

            # 获取最新commit SHA
            head_sha = self.repo.get_branch(branch).commit.sha

            # 逐个更新文件（使用Contents API，不会影响其他文件）
            for file_path, content in files.items():
                try:
                    # 老王修复：GitHub API要求内容必须是base64编码
                    import base64
                    content_bytes = content.encode('utf-8')
                    content_base64 = base64.b64encode(content_bytes).decode('utf-8')

                    # 检查文件是否已存在
                    check_response = requests.get(
                        f"https://api.github.com/repos/{self.repo.full_name}/contents/{file_path}",
                        headers=headers
                    )

                    file_data = {
                        "message": message,
                        "content": content_base64,  # 使用base64编码的内容
                        "branch": branch
                    }

                    if check_response.status_code == 200:
                        # 文件已存在，更新它
                        existing_data = check_response.json()
                        file_data["sha"] = existing_data["sha"]
                        logger.debug(f"更新文件: {file_path}")

                        response = requests.put(
                            f"https://api.github.com/repos/{self.repo.full_name}/contents/{file_path}",
                            headers=headers,
                            json=file_data
                        )
                    else:
                        # 文件不存在，创建新文件
                        logger.debug(f"创建文件: {file_path}")

                        response = requests.put(
                            f"https://api.github.com/repos/{self.repo.full_name}/contents/{file_path}",
                            headers=headers,
                            json=file_data
                        )

                    if response.status_code not in [200, 201]:
                        logger.warning(f"文件更新失败 ({file_path}): {response.status_code}")

                except Exception as e:
                    logger.warning(f"处理文件失败 ({file_path}): {e}")

            logger.success(f"提交成功: {message} ({len(files)}个文件)")
            return True

        except Exception as e:
            import traceback
            error_trace = traceback.format_exc()
            logger.error(f"提交失败: {e}\n堆栈跟踪:\n{error_trace}")
            return False

    def commit_and_push_local(
        self,
        repo_path: Path,
        message: str,
        files: List[Path] = None
    ) -> bool:
        """
        在本地克隆仓库中提交并推送

        Args:
            repo_path: 本地仓库路径
            message: 提交消息
            files: 要提交的文件列表（None表示全部）

        Returns:
            是否成功
        """
        try:
            repo = Repo(repo_path)

            # 添加文件
            if files:
                for file_path in files:
                    repo.git.add(str(file_path))
            else:
                repo.git.add("-A")

            # 检查是否有变更
            if repo.is_dirty(untracked_files=True):
                # 提交
                author = Actor(self.github.get_user().name, self.email)
                repo.index.commit(message, author=author)

                # 推送
                origin = repo.remote(name='origin')
                origin.push()

                logger.success(f"提交并推送成功: {message}")
                return True
            else:
                logger.info("没有变更，跳过提交")
                return True

        except Exception as e:
            logger.error(f"本地提交推送失败: {e}")
            return False

    def get_repo_info(self) -> Dict[str, Any]:
        """
        获取仓库信息

        Returns:
            仓库信息字典
        """
        try:
            return {
                "name": self.repo.name,
                "full_name": self.repo.full_name,
                "description": self.repo.description,
                "default_branch": self.repo.default_branch,
                "owner": self.repo.owner.login,
                "url": self.repo.html_url,
            }
        except Exception as e:
            logger.error(f"获取仓库信息失败: {e}")
            return {}

    def __enter__(self):
        """上下文管理器入口"""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """上下文管理器退出"""
        self.cleanup_clone()
