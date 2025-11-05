#!/usr/bin/env python3

import os
import sys
import argparse
from pathlib import Path
import pandas as pd
from github import Auth, Github, GithubException

def get_starred_repos(token: str):
    """获取用户的所有 starred 仓库"""
    try:
        auth =Auth.Token(token)
        g=Github(auth=auth)
        user = g.get_user()

        print(f"⏳ 正在获取 @{user.login} 的 GitHub Star 列表...")

        starred_repos = []
        for repo in user.get_starred():
            starred_repos.append({
                "full_name": repo.full_name,
                "html_url": repo.html_url,
                "description": repo.description or ""
            })

        return starred_repos

    except GithubException as e:
        print(f"❌ GitHub API 错误: {e}")
        sys.exit(1)
    except Exception as e:
        print(f"❌ 发生错误: {e}")
        sys.exit(1)


def save_to_files(data: list, output_dir: Path, csv_filename: str, md_filename: str):
    """将数据保存为 CSV 和 Markdown 文件"""
    df = pd.DataFrame(data)

    # 确保输出目录存在
    output_dir.mkdir(parents=True, exist_ok=True)

    # 保存为 CSV
    csv_path = output_dir / csv_filename
    df.to_csv(csv_path, index=False, encoding="utf-8-sig")

    # 保存为 Markdown
    md_path = output_dir / md_filename
    md = df.to_markdown(index=False)
    with open(md_path, "w", encoding="utf-8") as f:
        f.write(md)

    return csv_path, md_path


def main():
    parser = argparse.ArgumentParser(
        description="导出 GitHub Star 列表到 CSV 和 Markdown 文件"
    )
    parser.add_argument(
        "-t", "--token",
        help="GitHub Personal Access Token (也可以通过 GITHUB_TOKEN 环境变量设置)",
        default=None
    )
    parser.add_argument(
        "-o", "--output-dir",
        help="输出目录 (默认: 当前目录)",
        default=".",
        type=Path
    )
    parser.add_argument(
        "--csv",
        help="CSV 文件名 (默认: github_stars.csv)",
        default="github_stars.csv"
    )
    parser.add_argument(
        "--md",
        help="Markdown 文件名 (默认: github_stars.md)",
        default="github_stars.md"
    )

    args = parser.parse_args()

    # 获取 token
    token = args.token or os.getenv("GITHUB_TOKEN")

    if not token:
        print("❌ 没有找到 GITHUB_TOKEN")
        print("请通过以下方式之一提供 token：")
        print("  1. 使用 -t/--token 参数")
        print("  2. 设置 GITHUB_TOKEN 环境变量")
        sys.exit(1)

    # 获取 starred 仓库
    starred_repos = get_starred_repos(token)

    if not starred_repos:
        print("⚠️ 没有找到任何 starred 仓库")
        sys.exit(0)

    # 保存文件
    csv_path, md_path = save_to_files(
        starred_repos,
        args.output_dir,
        args.csv,
        args.md
    )

    print(f"✅ 完成！共导出 {len(starred_repos)} 个 Star 仓库")
    print(f"📄 已生成文件：")
    print(f"   - {csv_path}")
    print(f"   - {md_path}")


if __name__ == "__main__":
    main()