"""
推送空commit触发Cloudflare Pages重新部署
"""
from src.github.client import GitHubClient
from pathlib import Path

def trigger_rebuild():
    """推送空commit触发重新部署"""
    # 读取仓库配置
    with open('data/repositories.json', 'r', encoding='utf-8') as f:
        import json
        repos = json.load(f)
        repo_config = repos['repositories'][0]['github_config']

    # 创建GitHub客户端
    github_client = GitHubClient(
        token=repo_config['token'],
        repo_name=repo_config['repo'],
        email=repo_config['email'],
        branch=repo_config['branch']
    )

    # 创建一个临时空文件
    import tempfile
    import os
    temp_dir = tempfile.mkdtemp(prefix='gh_rebuild_')

    try:
        # 克隆仓库
        print(f"克隆仓库 {repo_config['repo']}...")
        clone_dir = github_client.clone_repo()

        # 创建一个空文件来触发部署
        trigger_file = Path(clone_dir) / '.rebuild_trigger'
        trigger_file.write_text(f'Trigger rebuild at {github_client.github.get_repo(repo_config["repo"]).updated_at}')

        # 推送
        print("推送触发文件...")
        github_client.create_commit(
            message="Trigger Cloudflare Pages rebuild - show new articles",
            files={
                '.rebuild_trigger': 'rebuild triggered'
            }
        )

        print("[OK] 已推送触发文件，Cloudflare Pages应该会自动开始重新构建")
        print("\n请稍等2-3分钟，然后刷新网站查看新文章")

        # 清理
        github_client.cleanup_clone()

    except Exception as e:
        print(f"[ERROR] 触发部署失败: {e}")

if __name__ == '__main__':
    trigger_rebuild()
