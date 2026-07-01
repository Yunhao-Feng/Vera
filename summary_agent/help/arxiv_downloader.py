#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
arXiv 论文爬虫下载脚本（爬虫版，无需 arxiv 库）
使用方法: python arxiv_downloader.py -k "Large Language Models" -n 5
"""

import os
import re
import sys
import time
import argparse
import requests
from pathlib import Path
from bs4 import BeautifulSoup
from urllib.parse import quote_plus


# ── 配置 ─────────────────────────────────────────────────────────────
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.5",
}

ARXIV_SEARCH_URL = "https://arxiv.org/search/"
ARXIV_PDF_URL    = "https://arxiv.org/pdf/"


# ── 工具函数 ─────────────────────────────────────────────────────────
def sanitize_filename(name: str, max_len: int = 120) -> str:
    """清理文件名非法字符"""
    name = re.sub(r'[<>:"/\\|?*\n\r\t]', '_', name)
    name = re.sub(r'\s+', ' ', name).strip()
    return name[:max_len]


def build_search_url(keywords: str, sort_by: str, page_size: int) -> str:
    """
    手动拼接搜索 URL，空格编码为 +（与浏览器行为一致）
    例如: "Large Language Models" -> query=Large+Language+Models
    """
    order_map = {
        "relevance": "",
        "date":      "-announced_date_first",
    }
    order = order_map.get(sort_by, "")

    # quote_plus 把空格转为 +，其他特殊字符正常 percent-encode
    query_str = quote_plus(keywords)

    url = (
        f"{ARXIV_SEARCH_URL}"
        f"?query={query_str}"
        f"&searchtype=all"
        f"&abstracts=show"
        f"&order={order}"
        f"&size={page_size}"
    )
    return url


def make_session(proxy: str = None) -> requests.Session:
    """创建 requests Session，可选代理"""
    session = requests.Session()
    session.headers.update(HEADERS)
    if proxy:
        session.proxies = {"http": proxy, "https": proxy}
        print(f"🔧 使用代理: {proxy}")
    return session


# ── 核心：爬取搜索结果 ────────────────────────────────────────────────
def scrape_arxiv_search(
    session: requests.Session,
    keywords: str,
    num_papers: int,
    sort_by: str,
) -> list:
    """爬取 arXiv 搜索结果页面，解析论文信息"""

    page_size = min(max(num_papers, 25), 200)
    url       = build_search_url(keywords, sort_by, page_size)

    print(f"🌐 请求 URL: {url}\n")

    try:
        resp = session.get(url, timeout=20)
        resp.raise_for_status()
    except requests.exceptions.ConnectionError:
        print("❌ 网络连接失败，请检查网络或使用 -p 指定代理")
        return []
    except requests.exceptions.Timeout:
        print("❌ 请求超时，请检查网络")
        return []
    except requests.exceptions.HTTPError as e:
        print(f"❌ HTTP 错误: {e}")
        return []

    soup = BeautifulSoup(resp.text, "html.parser")

    # 解析总数提示
    title_tag = soup.find("h1", class_="title")
    if title_tag:
        print(f"📊 {title_tag.get_text(strip=True)}\n")

    # 解析论文列表
    results = soup.find_all("li", class_="arxiv-result")
    if not results:
        print("❌ 未找到搜索结果，请检查关键词")
        return []

    papers = []
    for item in results[:num_papers]:
        paper = {}

        # arxiv ID & 链接
        list_title = item.find("p", class_="list-title")
        if list_title:
            a_tag = list_title.find("a")
            if a_tag:
                href = a_tag.get("href", "")
                paper["abs_url"]  = href
                paper["arxiv_id"] = href.split("/")[-1]

            pdf_link = list_title.find("a", href=re.compile(r"/pdf/"))
            if pdf_link:
                raw = pdf_link["href"]
                paper["pdf_url"] = (
                    "https://arxiv.org" + raw if raw.startswith("/") else raw
                )
            else:
                paper["pdf_url"] = f"{ARXIV_PDF_URL}{paper.get('arxiv_id', '')}"

        # 分类标签
        tags = item.find_all("span", class_="tag")
        paper["categories"] = [t.get_text(strip=True) for t in tags]

        # 标题
        title_p = item.find("p", class_="title")
        paper["title"] = title_p.get_text(strip=True) if title_p else "Untitled"

        # 作者
        authors_p = item.find("p", class_="authors")
        paper["authors"] = (
            [a.get_text(strip=True) for a in authors_p.find_all("a")]
            if authors_p else []
        )

        # 摘要
        abstract_full  = item.find("span", id=re.compile(r".*-abstract-full"))
        abstract_short = item.find("span", id=re.compile(r".*-abstract-short"))
        paper["abstract"] = (
            (abstract_full or abstract_short).get_text(strip=True)
            if (abstract_full or abstract_short) else ""
        )

        # 日期
        size7_p = item.find("p", class_="is-size-7")
        paper["date_info"] = size7_p.get_text(strip=True) if size7_p else ""

        papers.append(paper)

    return papers


# ── 下载 PDF ─────────────────────────────────────────────────────────
def download_pdf(
    session: requests.Session,
    url: str,
    filepath: str,
    timeout: int = 60,
) -> bool:
    """下载 PDF，带进度显示，验证文件头"""
    try:
        resp = session.get(url, timeout=timeout, stream=True, allow_redirects=True)

        if resp.status_code != 200:
            print(f"    ⚠️  HTTP {resp.status_code}")
            return False

        content_type = resp.headers.get("Content-Type", "")
        if "html" in content_type.lower():
            print("    ⚠️  返回了 HTML 页面而非 PDF")
            return False

        total      = int(resp.headers.get("Content-Length", 0))
        downloaded = 0

        with open(filepath, "wb") as f:
            for chunk in resp.iter_content(chunk_size=16384):
                if chunk:
                    f.write(chunk)
                    downloaded += len(chunk)
                    if total > 0:
                        pct    = downloaded / total * 100
                        filled = int(30 * downloaded / total)
                        bar    = "█" * filled + "░" * (30 - filled)
                        print(
                            f"\r    ⬇️  [{bar}] {pct:5.1f}%  "
                            f"{downloaded//1024}KB/{total//1024}KB",
                            end="", flush=True,
                        )
                    else:
                        print(f"\r    ⬇️  已下载 {downloaded//1024} KB...",
                              end="", flush=True)
        print()

        if downloaded < 1024:
            print("    ⚠️  文件过小，下载可能失败")
            os.remove(filepath)
            return False

        with open(filepath, "rb") as f:
            magic = f.read(4)
        if magic != b"%PDF":
            print("    ⚠️  不是有效 PDF 文件")
            os.remove(filepath)
            return False

        return True

    except requests.exceptions.Timeout:
        print("\n    ⚠️  下载超时")
    except requests.exceptions.ConnectionError as e:
        print(f"\n    ⚠️  连接错误: {e}")
    except Exception as e:
        print(f"\n    ⚠️  下载异常: {e}")

    if os.path.exists(filepath):
        os.remove(filepath)
    return False


# ── 主流程 ───────────────────────────────────────────────────────────
def search_and_download(
    keywords: str,
    num_papers: int = 5,
    save_dir: str = "reference/paper",
    sort_by: str = "date",
    proxy: str = None,
):
    Path(save_dir).mkdir(parents=True, exist_ok=True)
    print(f"📁 保存目录: {os.path.abspath(save_dir)}")
    print(f"🔍 关键词  : {keywords}")
    print(f"📄 数量    : {num_papers}")
    print(f"📊 排序    : {sort_by}\n")

    session = make_session(proxy)
    papers  = scrape_arxiv_search(session, keywords, num_papers, sort_by)

    if not papers:
        return

    print(f"✅ 解析到 {len(papers)} 篇论文，开始下载...\n")
    print("=" * 70)

    success, failed, skipped = 0, 0, 0

    for idx, paper in enumerate(papers, start=1):
        arxiv_id  = paper.get("arxiv_id", f"unknown_{idx}")
        title     = paper.get("title", "Untitled")
        authors   = paper.get("authors", [])
        pdf_url   = paper.get("pdf_url", "")
        abs_url   = paper.get("abs_url", "")
        date_info = paper.get("date_info", "")
        cats      = ", ".join(paper.get("categories", []))
        abstract  = paper.get("abstract", "")

        author_str = ", ".join(authors[:3])
        if len(authors) > 3:
            author_str += f" et al. (共{len(authors)}人)"

        print(f"[{idx}/{len(papers)}] 📄 {title}")
        print(f"    🆔 arXiv ID  : {arxiv_id}")
        print(f"    👤 Authors   : {author_str or 'N/A'}")
        print(f"    🏷️  Categories: {cats or 'N/A'}")
        print(f"    📅 {date_info}")
        print(f"    🔗 {abs_url}")
        print(f"    🔗 PDF: {pdf_url}")
        if abstract:
            print(f"    📝 {abstract[:150]}...")

        title_clean = sanitize_filename(title)
        filename    = f"{arxiv_id}_{title_clean}.pdf"
        filepath    = os.path.join(save_dir, filename)

        if os.path.exists(filepath):
            fsize = os.path.getsize(filepath) / 1024
            print(f"    ⏭️  已存在，跳过 ({fsize:.1f} KB)\n")
            skipped += 1
            continue

        ok = download_pdf(session, pdf_url, filepath)
        if ok:
            fsize = os.path.getsize(filepath) / 1024
            print(f"    ✅ 下载成功！({fsize:.1f} KB)\n")
            success += 1
        else:
            print(f"    ❌ 下载失败\n")
            failed += 1

        if idx < len(papers):
            time.sleep(2)

    print("=" * 70)
    print(f"\n📊 完成！✅ 成功: {success}  ❌ 失败: {failed}  ⏭️ 跳过: {skipped}")
    print(f"📁 文件位置: {os.path.abspath(save_dir)}\n")


# ── CLI ──────────────────────────────────────────────────────────────
def parse_args():
    parser = argparse.ArgumentParser(
        description="爬取 arXiv 搜索结果并下载 PDF",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument("-k", "--keywords", default="Agent Safety",
                        help='搜索关键词，如 "Large Language Models"')
    parser.add_argument("-n", "--num",      type=int, default=5,
                        help="下载数量")
    parser.add_argument("-d", "--dir",      default="reference/paper",
                        help="保存目录")
    parser.add_argument("-s", "--sort",     choices=["relevance", "date"],
                        default="date",
                        help="排序: relevance=相关性  date=最新日期")
    parser.add_argument("-p", "--proxy",    default=None,
                        help="代理地址，如 http://127.0.0.1:7890")
    return parser.parse_args()


if __name__ == "__main__":
    missing = []
    try:
        import requests
    except ImportError:
        missing.append("requests")
    try:
        from bs4 import BeautifulSoup
    except ImportError:
        missing.append("beautifulsoup4")

    if missing:
        print(f"❌ 缺少依赖，请运行: pip install {' '.join(missing)}")
        sys.exit(1)

    args = parse_args()
    search_and_download(
        keywords=args.keywords,
        num_papers=args.num,
        save_dir=args.dir,
        sort_by=args.sort,
        proxy=args.proxy,
    )
