#!/usr/bin/env python3
"""检查含进度和剧本的项目目录。只报告问题，不修改、不移动、不重写任何文件。"""

import re
import struct
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# 30 MB。仓库没写十进制还是 1024 进制。
MB_DECIMAL = 30 * 1000 * 1000
MB_BINARY = 30 * 1024 * 1024
MIN_SIDE = 240
MAX_SIDE = 8000
MAX_ASPECT = 8

REQUIRED_DIRS = (
    "01-输入",
    "02-计划",
    "03-素材-可复用/场景",
    "03-素材-可复用/人物",
    "04-素材-本片镜头/屏幕",
    "04-素材-本片镜头/首帧",
    "05-生视频",
    "06-成片",
    "处理记录",
)

REQUIRED_FILES = (
    "进度.md",
    "成本.md",
    "02-计划/制作计划.md",
    "05-生视频/提示词.md",
    "05-生视频/参数.md",
    "06-成片/说明.md",
    "处理记录/场景.md",
    "处理记录/人物.md",
    "处理记录/屏幕.md",
    "处理记录/首帧.md",
)

SHOT_IMAGE_DIRS = (
    "04-素材-本片镜头/首帧",
    "04-素材-本片镜头/返修",
)

ASSET_DIRS = (
    "03-素材-可复用/场景",
    "03-素材-可复用/人物",
    "04-素材-本片镜头/屏幕",
    "04-素材-本片镜头/首帧",
    "04-素材-本片镜头/返修",
)

SHOT_CODE = re.compile(r"[A-Za-z]\d")
CJK = re.compile(r"[\u4e00-\u9fff]")
ASCII_NAME = re.compile(r"[A-Za-z]{2,}")
TRIAL_LINE = re.compile(r"^试片：", re.M)
IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".tif", ".tiff", ".bmp"}
PNG_SIG = b"\x89PNG\r\n\x1a\n"


def rel(path: Path) -> str:
    try:
        return path.relative_to(ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def shows_shot_or_character(path: Path) -> bool:
    stem = path.stem
    if SHOT_CODE.search(stem):
        return True
    if CJK.search(stem):
        return True
    if ASCII_NAME.search(stem):
        return True
    return False


def projects() -> list[Path]:
    found = []
    for path in sorted(ROOT.iterdir()):
        if not path.is_dir() or path.name.startswith("."):
            continue
        if path.name == "pipeline":
            continue
        if (path / "进度.md").is_file() and (path / "01-输入").is_dir():
            found.append(path)
    return found


def read_png(path: Path):
    """返回 (width, height, transparent) 或抛出 ValueError。只读。"""
    data = path.read_bytes()
    if not data.startswith(PNG_SIG):
        raise ValueError("文件头不是 PNG")
    if len(data) < 26 or data[12:16] != b"IHDR":
        raise ValueError("PNG 没有 IHDR")
    width, height = struct.unpack(">II", data[16:24])
    color_type = data[25]
    transparent = color_type in (4, 6)
    pos = 8
    while pos + 8 <= len(data):
        length = struct.unpack(">I", data[pos : pos + 4])[0]
        chunk_type = data[pos + 4 : pos + 8]
        next_pos = pos + 12 + length
        if next_pos > len(data):
            raise ValueError("PNG 块不完整")
        if chunk_type == b"tRNS":
            transparent = True
        if chunk_type == b"IEND":
            break
        pos = next_pos
    return width, height, transparent


def check_image(path: Path, problems: list[str]) -> None:
    suffix = path.suffix.lower()
    if suffix != ".png":
        problems.append(f"[图片] {rel(path)}：参考图要求 PNG，这个文件是 {suffix or '无后缀'}")
        return
    try:
        width, height, transparent = read_png(path)
    except (OSError, ValueError) as exc:
        problems.append(f"[图片] {rel(path)}：读 PNG 失败（{exc}）")
        return

    if not (MIN_SIDE <= width <= MAX_SIDE and MIN_SIDE <= height <= MAX_SIDE):
        problems.append(
            f"[图片] {rel(path)}：尺寸 {width}×{height}，每一边应在 {MIN_SIDE} 到 {MAX_SIDE}"
        )
    if width * 9 != height * 16:
        problems.append(f"[图片] {rel(path)}：尺寸 {width}×{height}，不是 16:9")
    short = min(width, height)
    long = max(width, height)
    if short == 0 or long > short * MAX_ASPECT:
        problems.append(f"[图片] {rel(path)}：宽高比超过 {MAX_ASPECT}:1")
    size = path.stat().st_size
    if size > MB_BINARY:
        problems.append(f"[图片] {rel(path)}：{size} 字节，超过 30×1024×1024")
    elif size > MB_DECIMAL:
        problems.append(
            f"[界限未写明] {rel(path)}：{size} 字节，在 30000000 与 31457280 之间。"
            "仓库没写明 30 MB 用哪一种算法，这不算违规"
        )
    if transparent:
        problems.append(f"[图片] {rel(path)}：有透明通道或 tRNS，参考图不要透明底")


def check_project(project: Path, problems: list[str]) -> tuple[int, int]:
    name = project.name
    image_count = 0
    blend_count = 0
    for directory in REQUIRED_DIRS:
        path = project / directory
        if not path.is_dir():
            problems.append(f"[缺目录] {name}/{directory}")
    for filename in REQUIRED_FILES:
        path = project / filename
        if not path.is_file():
            problems.append(f"[缺文件] {name}/{filename}")
    scripts = []
    inbox = project / "01-输入"
    if inbox.is_dir():
        scripts = [path for path in inbox.glob("*.md") if path.is_file()]
    if not scripts:
        problems.append(f"[缺文件] {name}/01-输入 里没有剧本")

    shot_png = False
    for directory in SHOT_IMAGE_DIRS:
        folder = project / directory
        if folder.is_dir() and any(folder.rglob("*.png")):
            shot_png = True
            break
    if shot_png and not (project / "04-素材-本片镜头/首帧现状.md").is_file():
        problems.append(f"[缺文件] {name}/04-素材-本片镜头/首帧现状.md")

    for directory in ASSET_DIRS:
        folder = project / directory
        if not folder.is_dir():
            continue
        for path in sorted(folder.rglob("*")):
            if not path.is_file() or path.name == ".gitkeep":
                continue
            suffix = path.suffix.lower()
            if suffix in IMAGE_SUFFIXES or suffix == ".blend":
                if not shows_shot_or_character(path):
                    problems.append(f"[文件名] {rel(path)}：看不出对应哪个镜头或哪个人物")
            if suffix == ".blend":
                blend_count += 1
            elif suffix in IMAGE_SUFFIXES:
                image_count += 1
                check_image(path, problems)

    generator = project / "05-生视频" / "拆段.py"
    progress = project / "进度.md"
    if progress.is_file() and not TRIAL_LINE.search(progress.read_text()):
        problems.append(f"[试片] {name}/进度.md 没有以「试片：」开头的一行")
    if generator.is_file():
        proc = subprocess.run(
            [sys.executable, str(generator), "--check"],
            capture_output=True,
            text=True,
        )
        if proc.returncode != 0:
            text = (proc.stdout or proc.stderr).strip()
            if not text:
                problems.append(f"[分镜] {rel(generator)} --check 失败")
            else:
                for line in text.splitlines():
                    problems.append(line if line.startswith("[") else f"[分镜] {line}")
    return image_count, blend_count


def main() -> int:
    problems: list[str] = []
    image_count = 0
    blend_count = 0
    found = projects()

    print("脚本只读，不修改、不移动、不重写任何文件。")
    print(
        "检查范围：每个含进度.md 和 01-输入的顶层项目。"
        "规定目录和文档、素材文件名、参考图的格式尺寸大小和透明。"
        "每个项目的进度都要有一行以「试片：」开头。"
        "有分镜生成器时，核对它和逐段工作稿一致，并报告没有声线文件、仍被标成暂不提交的镜头。"
        "不看画面内容，不看视频，不测成片时长。"
    )
    print("同时检查 pipeline/分工.md 和 pipeline/新项目模板/分工.md 在不在。")
    print(
        "参考图限制来自交接说明和参数：PNG，16:9，每边 240 到 8000 像素，"
        "宽高比不超过 8:1，单张不超过 30 MB，不要透明底。"
    )
    print(
        "30 MB 没有写明是十进制还是 1024 进制。"
        "超过 31457280 字节算超过；落在 30000000 与 31457280 之间只标成界限未写明。"
    )
    print()

    for harness in (
        ROOT / "pipeline" / "分工.md",
        ROOT / "pipeline" / "新项目模板" / "分工.md",
    ):
        if not harness.is_file():
            problems.append(f"[缺文件] {rel(harness)}")

    if not found:
        problems.append("[缺目录] 没有找到含进度.md 和 01-输入的项目")
    for project in found:
        print(f"项目：{project.name}")
        images, blends = check_project(project, problems)
        image_count += images
        blend_count += blends

    if problems:
        print(f"问题 {len(problems)} 个：")
        for item in problems:
            print(item)
    else:
        print("没有发现问题。")
    print(f"已检查图片 {image_count} 张，Blend {blend_count} 个。")
    return 1 if any(not item.startswith("[界限未写明]") for item in problems) else 0


if __name__ == "__main__":
    sys.exit(main())
