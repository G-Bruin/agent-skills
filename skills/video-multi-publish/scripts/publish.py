#!/usr/bin/env python3
"""Project-agnostic CLI wrapper around Social Auto Upload (SAU).

Uses Python standard library only. Never reads cookie contents, never uses
shell=True, and strips unrelated environment variables when invoking SAU.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from typing import Any

PLATFORMS = ("douyin", "tencent", "xiaohongshu")
TITLE_LIMITS = {
    "xiaohongshu": 20,
    "douyin": 30,
    "tencent": 150,
}
PASSTHROUGH_ENV = (
    "PATH",
    "SystemRoot",
    "WINDIR",
    "TEMP",
    "TMP",
    "USERPROFILE",
    "LOCALAPPDATA",
    "APPDATA",
    "HOME",
    "LANG",
    "DISPLAY",
    "WAYLAND_DISPLAY",
    "XDG_RUNTIME_DIR",
    "XAUTHORITY",
    "PROGRAMFILES",
    "PROGRAMFILES(X86)",
    "COMSPEC",
)
BAD_CHARS_RE = re.compile(r"[{}\\\x00-\x1f]")
TAG_BAD_RE = re.compile(r"[,#\x00-\x1f]")


def sau_python(sau_dir: Path) -> Path:
    if os.name == "nt":
        return sau_dir / ".venv" / "Scripts" / "python.exe"
    return sau_dir / ".venv" / "bin" / "python"


def find_sau_dir(explicit: str | None = None) -> Path | None:
    candidates: list[Path] = []
    if explicit:
        candidates.append(Path(explicit).expanduser())
    env_home = os.environ.get("SAU_HOME", "").strip()
    if env_home:
        candidates.append(Path(env_home).expanduser())
    candidates.extend(
        [
            Path.cwd() / "data" / "sau",
            Path.home() / "social-auto-upload",
            Path.home() / "sau",
        ]
    )
    for cand in candidates:
        if (cand / "sau_cli.py").is_file():
            return cand.resolve()
    return candidates[0].resolve() if explicit and candidates else None


def detect_accounts(sau_dir: Path) -> dict[str, dict[str, bool]]:
    """Scan cookies/<platform>_<account>.json filenames only; never read contents."""
    cookies_dir = sau_dir / "cookies"
    accounts: dict[str, dict[str, bool]] = {}
    if not cookies_dir.is_dir():
        return accounts
    for entry in sorted(cookies_dir.iterdir()):
        if not entry.is_file() or entry.suffix != ".json":
            continue
        stem = entry.stem
        for platform in PLATFORMS:
            prefix = f"{platform}_"
            if stem.startswith(prefix):
                acc = stem[len(prefix) :]
                if not acc or acc.endswith(".identity"):
                    continue
                size_ok = entry.stat().st_size > 0
                accounts.setdefault(acc, {p: False for p in PLATFORMS})
                accounts[acc][platform] = size_ok
                break
    return accounts


def pick_account(explicit: str | None, accounts: dict[str, dict[str, bool]]) -> str:
    if explicit and explicit.strip():
        return explicit.strip()
    env_acc = os.environ.get("SAU_ACCOUNT", "").strip()
    if env_acc:
        return env_acc
    if len(accounts) == 1:
        return next(iter(accounts))
    if "default" in accounts:
        return "default"
    if accounts:
        return sorted(accounts)[0]
    return "default"


def probe_video(video_path: Path) -> dict[str, Any] | None:
    ffprobe = shutil.which("ffprobe")
    if not ffprobe or not video_path.is_file():
        return None
    cmd = [
        ffprobe,
        "-v",
        "error",
        "-select_streams",
        "v:0",
        "-show_entries",
        "stream=width,height:format=duration",
        "-of",
        "json",
        str(video_path),
    ]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=15, check=False)
        if proc.returncode != 0:
            return None
        data = json.loads(proc.stdout)
        streams = data.get("streams") or []
        fmt = data.get("format") or {}
        if not streams:
            return None
        width = int(streams[0].get("width", 0))
        height = int(streams[0].get("height", 0))
        duration = round(float(fmt.get("duration", 0.0)), 2)
        return {"width": width, "height": height, "duration": duration}
    except Exception:
        return None


def validate_spec(spec: dict[str, Any], check_files: bool = True) -> list[str]:
    errors: list[str] = []
    platform = str(spec.get("platform", "")).strip()
    if platform not in PLATFORMS:
        errors.append(f"不支持的平台: {platform!r}（可选: {', '.join(PLATFORMS)}）")

    title = spec.get("title")
    if not isinstance(title, str) or not title.strip():
        errors.append("title 为必填非空字符串")
    else:
        title_s = title.strip()
        if BAD_CHARS_RE.search(title_s):
            errors.append("title 不能包含 {}、\\ 或控制字符")
        limit = TITLE_LIMITS.get(platform, 150)
        if len(title_s) > limit:
            errors.append(f"{platform} 标题长度 {len(title_s)} 超过上限 {limit} 字")

    desc = spec.get("description", "")
    if not isinstance(desc, str):
        errors.append("description 必须是字符串")
    else:
        if len(desc) > 1000:
            errors.append(f"description 长度 {len(desc)} 超过上限 1000 字")
        if "\x00" in desc or "{" in desc or "}" in desc or "\\" in desc:
            errors.append("description 不能包含 {}、\\ 或空字符")

    tags = spec.get("tags", [])
    if not isinstance(tags, list):
        errors.append("tags 必须是字符串数组")
    else:
        if len(tags) > 10:
            errors.append(f"tags 数量 {len(tags)} 超过上限 10 个")
        for idx, tag in enumerate(tags):
            if not isinstance(tag, str) or not tag.strip():
                errors.append(f"tags[{idx}] 不能为空")
            elif len(tag) > 40:
                errors.append(f"tags[{idx}] 超过 40 字")
            elif TAG_BAD_RE.search(tag):
                errors.append(f"tags[{idx}] 不能包含逗号、# 或控制字符")

    video = spec.get("video")
    if not isinstance(video, str) or not video.strip():
        errors.append("video 为必填路径")
    elif check_files and not Path(video).is_file():
        errors.append(f"找不到视频文件: {video}")

    cover = spec.get("cover")
    if cover is not None and cover != "":
        if not isinstance(cover, str):
            errors.append("cover 必须是路径字符串")
        elif check_files and not Path(cover).is_file():
            errors.append(f"找不到封面文件: {cover}")

    return errors


def build_upload_args(
    sau_cli: Path,
    spec: dict[str, Any],
    account: str,
    landscape: bool = False,
) -> list[str]:
    platform = str(spec["platform"]).strip()
    title = str(spec["title"]).strip()
    desc = str(spec.get("description", ""))
    tags = ",".join(str(t).strip() for t in (spec.get("tags") or []))
    args = [
        str(sau_cli),
        platform,
        "upload-video",
        "--account",
        account,
        "--headed",
        "--file",
        str(Path(spec["video"]).resolve()),
    ]
    cover = spec.get("cover")
    if isinstance(cover, str) and cover.strip():
        flag = "--thumbnail-landscape" if (platform != "xiaohongshu" and landscape) else "--thumbnail"
        args.extend([flag, str(Path(cover).resolve())])
    args.extend([f"--title={title}", f"--desc={desc}", f"--tags={tags}"])
    return args


def sanitized_env() -> dict[str, str]:
    env: dict[str, str] = {}
    for key in PASSTHROUGH_ENV:
        if key in os.environ:
            env[key] = os.environ[key]
    return env


def run_sau(sau_dir: Path, cli_args: list[str], timeout: int) -> subprocess.CompletedProcess[str]:
    py = sau_python(sau_dir)
    cmd = [str(py), "-E", "-s", "-X", "utf8", *cli_args]
    return subprocess.run(
        cmd,
        cwd=str(sau_dir),
        env=sanitized_env(),
        timeout=timeout,
        check=False,
    )


def print_json(data: dict[str, Any], exit_code: int = 0) -> int:
    print(json.dumps(data, ensure_ascii=False, indent=2))
    return exit_code


def cmd_status(args: argparse.Namespace) -> int:
    sau_dir = find_sau_dir(args.sau_dir)
    if sau_dir is None:
        return print_json(
            {
                "ready": False,
                "sau_dir": None,
                "message": "未找到 Social Auto Upload 目录，请设置 SAU_HOME 或传入 --sau-dir",
                "saved": {p: False for p in PLATFORMS},
            }
        )
    py = sau_python(sau_dir)
    cli = sau_dir / "sau_cli.py"
    ready = py.is_file() and cli.is_file()
    accounts = detect_accounts(sau_dir)
    account = pick_account(args.account, accounts)
    saved = accounts.get(account, {p: False for p in PLATFORMS})
    result: dict[str, Any] = {
        "ready": ready,
        "sau_dir": str(sau_dir),
        "python": str(py),
        "account": account,
        "accounts": sorted(accounts),
        "saved": saved,
    }
    if args.video:
        vp = Path(args.video).expanduser().resolve()
        result["video"] = {"path": str(vp), "exists": vp.is_file()}
        if vp.is_file():
            result["probe"] = probe_video(vp)
    if args.cover:
        cp = Path(args.cover).expanduser().resolve()
        result["cover"] = {"path": str(cp), "exists": cp.is_file()}
    return print_json(result)


def cmd_login(args: argparse.Namespace) -> int:
    sau_dir = find_sau_dir(args.sau_dir)
    if sau_dir is None or not sau_python(sau_dir).is_file() or not (sau_dir / "sau_cli.py").is_file():
        return print_json({"ok": False, "status": "not_ready", "message": "SAU 环境未就绪"}, 1)
    accounts = detect_accounts(sau_dir)
    account = pick_account(args.account, accounts)
    cli_args = [str(sau_dir / "sau_cli.py"), args.platform, "login", "--account", account, "--headed"]
    try:
        proc = run_sau(sau_dir, cli_args, timeout=180)
    except subprocess.TimeoutExpired:
        return print_json({"ok": False, "status": "timeout", "platform": args.platform, "message": "登录超时"}, 1)
    if proc.returncode != 0:
        return print_json({"ok": False, "status": "auth_failed", "platform": args.platform, "message": "登录未完成"}, 1)
    return print_json({"ok": True, "status": "logged_in", "platform": args.platform, "account": account})


def cmd_publish(args: argparse.Namespace) -> int:
    if not args.confirmed:
        return print_json(
            {"ok": False, "status": "rejected", "message": "缺少 --confirmed 参数，必须经用户审核确认后才可发布"},
            2,
        )
    spec_path = Path(args.spec).expanduser()
    if not spec_path.is_file():
        return print_json({"ok": False, "status": "invalid", "message": f"找不到 spec 文件: {spec_path}"}, 2)
    try:
        spec = json.loads(spec_path.read_text(encoding="utf-8"))
    except Exception as exc:
        return print_json({"ok": False, "status": "invalid", "message": f"spec JSON 解析失败: {exc}"}, 2)
    if not isinstance(spec, dict):
        return print_json({"ok": False, "status": "invalid", "message": "spec 必须是 JSON 对象"}, 2)

    errors = validate_spec(spec, check_files=True)
    if errors:
        return print_json({"ok": False, "status": "invalid", "errors": errors}, 2)

    sau_dir = find_sau_dir(args.sau_dir)
    if sau_dir is None or not sau_python(sau_dir).is_file() or not (sau_dir / "sau_cli.py").is_file():
        return print_json({"ok": False, "status": "not_ready", "message": "SAU 环境未就绪"}, 1)

    accounts = detect_accounts(sau_dir)
    account = pick_account(args.account, accounts)
    platform = str(spec["platform"]).strip()
    sau_cli = sau_dir / "sau_cli.py"

    check_args = [str(sau_cli), platform, "check", "--account", account]
    try:
        chk = run_sau(sau_dir, check_args, timeout=60)
    except subprocess.TimeoutExpired:
        return print_json(
            {"ok": False, "status": "auth_failed", "platform": platform, "message": "登录检查超时，未上传"},
            1,
        )
    if chk.returncode != 0:
        return print_json(
            {"ok": False, "status": "auth_failed", "platform": platform, "message": "未通过登录检查，未上传"},
            1,
        )

    probe = probe_video(Path(spec["video"]).resolve())
    landscape = bool(probe and probe.get("width", 0) > probe.get("height", 0))
    upload_args = build_upload_args(sau_cli, spec, account, landscape=landscape)
    try:
        proc = run_sau(sau_dir, upload_args, timeout=900)
    except subprocess.TimeoutExpired:
        return print_json(
            {
                "ok": False,
                "status": "unknown",
                "platform": platform,
                "message": "上传超时，请先到平台后台核对，避免重复发布",
            },
            1,
        )
    if proc.returncode != 0:
        return print_json(
            {
                "ok": False,
                "status": "unknown",
                "platform": platform,
                "message": "未确认发布结果，请先到平台后台核对，避免重复发布",
            },
            1,
        )
    return print_json(
        {
            "ok": True,
            "status": "submitted",
            "platform": platform,
            "account": account,
            "message": "工具已提交，审核与上线状态请到平台查看",
        }
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Multi-platform video publish helper for SAU")
    sub = parser.add_subparsers(dest="command", required=True)

    p_status = sub.add_parser("status", help="Inspect SAU readiness, saved logins, and video metadata")
    p_status.add_argument("--sau-dir", default=None)
    p_status.add_argument("--account", default=None)
    p_status.add_argument("--video", default=None)
    p_status.add_argument("--cover", default=None)
    p_status.set_defaults(func=cmd_status)

    p_login = sub.add_parser("login", help="Open Chromium to log into a platform account")
    p_login.add_argument("--platform", required=True, choices=PLATFORMS)
    p_login.add_argument("--sau-dir", default=None)
    p_login.add_argument("--account", default=None)
    p_login.set_defaults(func=cmd_login)

    p_pub = sub.add_parser("publish", help="Validate and upload a video after user confirmation")
    p_pub.add_argument("--spec", required=True, help="UTF-8 JSON spec file")
    p_pub.add_argument("--confirmed", action="store_true", help="Required flag confirming user approval")
    p_pub.add_argument("--sau-dir", default=None)
    p_pub.add_argument("--account", default=None)
    p_pub.set_defaults(func=cmd_publish)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
