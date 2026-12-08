"""Windows user-profile backup and reversible cache cleanup (Python 3.10+)."""
import datetime
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import sys
import subprocess


def entries(path):
    info = path.lstat()
    if getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        if info.st_reparse_tag not in (stat.IO_REPARSE_TAG_SYMLINK, stat.IO_REPARSE_TAG_MOUNT_POINT):
            raise ValueError(f"不支持的重解析点：{path}")
        yield path, "link"
    elif path.is_dir():
        yield path, "dir"
        for child in path.iterdir():
            yield from entries(child)
    elif path.is_file():
        yield path, "file"
    else:
        raise ValueError(f"不支持的文件类型：{path}")


def digest(path):
    result = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            result.update(block)
    return result.hexdigest()


def inventory(home):
    result = {}
    for root in (home / ".claude", home / ".claude.json"):
        if not os.path.lexists(root):
            continue
        for path, kind in entries(root):
            if path == root and kind == "link":
                raise ValueError(f"配置根路径是链接：{path}")
            key = path.relative_to(home).as_posix()
            if kind == "link":
                info = path.lstat()
                result[key] = [kind, info.st_reparse_tag, os.readlink(path),
                               bool(info.st_file_attributes & stat.FILE_ATTRIBUTE_DIRECTORY)]
            elif kind == "file":
                result[key] = [kind, digest(path)]
            else:
                result[key] = [kind]
    return result


def backup(home, batch):
    snapshot = inventory(home)
    if not snapshot:
        raise ValueError("没有可备份的 Claude 配置")
    batch.mkdir(parents=True, exist_ok=False)
    for key, record in snapshot.items():
        target = batch / key
        if record[0] == "dir":
            target.mkdir()
        elif record[0] == "file":
            shutil.copy2(home / key, target)
            if digest(target) != record[1]:
                raise RuntimeError(f"备份校验失败：{key}")
    if inventory(home) != snapshot:
        raise RuntimeError("复制期间源目录发生变化")
    # Store links as inert metadata, including dangling junctions. A browsed backup
    # must never provide a writable shortcut into the live profile.
    manifest = batch / "manifest.json"
    manifest.write_text(json.dumps(snapshot, ensure_ascii=True, indent=2), encoding="utf-8")
    if json.loads(manifest.read_text(encoding="utf-8")) != snapshot:
        raise RuntimeError("清单校验失败")


def cache_targets(home):
    root = home / ".claude"
    if root.is_symlink() or (root.exists() and getattr(root.lstat(), "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
        raise ValueError("配置目录是链接")
    targets = []
    for name in ("cache", "stats-cache.json"):
        path = root / name
        if not os.path.lexists(path):
            continue
        for child, kind in entries(path):
            if (kind == "link" or child.suffix.lower() == ".jsonl"
                    or child.name.lower() in {"claude.md", "skills", "hooks"}):
                print(f"保留含受保护内容的目标：{path}")
                break
        else:
            targets.append(path)
    return targets


def ensure_idle():
    script = r"""$ErrorActionPreference='Stop'
$p=Get-CimInstance Win32_Process | Where-Object {
    $_.Name -match '^claude([.-].*)?\.exe$' -or
    ($_.Name -eq 'node.exe' -and (!$_.CommandLine -or $_.CommandLine -match 'claude-code'))
}
if ($p) { exit 1 }"""
    subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", script], check=True)


def run(home, audit, under_claude, cli):
    if os.environ.get("CLAUDE_CONFIG_DIR"):
        raise ValueError("Windows 清理只支持默认配置目录；自定义目录可使用 --context")
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    parent = home / "Claude-Backups"
    if os.path.lexists(parent) and parent.resolve() != parent:
        raise ValueError("备份父目录是链接")
    batch = parent / stamp
    targets = cache_targets(home)
    print("配置来源：", home / ".claude", home / ".claude.json")
    print("备份位置：", batch, "（包含凭据）")
    for path in targets:
        print("待隔离缓存：", path)
    zone = subprocess.check_output(["tzutil.exe", "/g"], text=True).strip()
    print("Windows 时区：", zone)
    if audit:
        return 0
    if under_claude or not sys.stdin.isatty():
        raise RuntimeError("请退出 Claude 并在交互终端执行")
    logout = input("通过 Claude CLI 退出本机登录？[y/N] ").strip().lower() == "y"
    taipei = zone != "Taipei Standard Time" and input("切换到台北时区？[y/N] ").strip().lower() == "y"
    print("备份并校验后隔离以上缓存；退出 CLI：", logout, "；设为台北时区：", taipei)
    if input("输入 CONFIRM 执行：").strip() != "CONFIRM":
        return 0
    ensure_idle()
    backup(home, batch)
    print("备份已校验：", batch, flush=True)
    ensure_idle()
    if cache_targets(home) != targets:
        raise RuntimeError("缓存清单已变化，请重新审计")
    quarantine = batch / "quarantine"
    for path in targets:
        quarantine.mkdir(exist_ok=True)
        path.rename(quarantine / path.name)
        print("已隔离：", path)
    if logout:
        subprocess.run([cli(), "auth", "logout"], check=True)
        print("已退出 Claude CLI")
    if taipei:
        print("请在 Windows 设置 → 时间和语言 → 日期和时间关闭“自动设置时区”。")
        subprocess.run(["tzutil.exe", "/s", "Taipei Standard Time"], check=True)
        if subprocess.check_output(["tzutil.exe", "/g"], text=True).strip() != "Taipei Standard Time":
            raise RuntimeError("台北时区验证失败")
    return 0
