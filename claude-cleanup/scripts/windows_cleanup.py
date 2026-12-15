"""Windows user-profile backup and reversible cache cleanup (Python 3.10+)."""
import csv
import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import sys
import subprocess


def system_tool(name):
    import ctypes
    buffer = ctypes.create_unicode_buffer(32768)
    size = ctypes.windll.kernel32.GetSystemDirectoryW(buffer, len(buffer))
    if not 0 < size < len(buffer):
        raise OSError("无法定位 Windows 系统目录")
    return str(Path(buffer.value) / name)


def restrict_backup(batch):
    # Apply a private inheritable DACL before copying credentials into the directory.
    if sys.platform == "win32":
        output = subprocess.check_output([system_tool("whoami.exe"), "/user", "/fo", "csv", "/nh"])
        row = next(csv.reader([output.decode("ascii", errors="replace").strip()]), [])
        sid = row[-1] if row else ""
        if not re.fullmatch(r"S-1-(?:[0-9]+-)+[0-9]+", sid):
            raise RuntimeError("无法确认备份所有者")
        subprocess.run([system_tool("icacls.exe"), str(batch), "/inheritance:r",
                        "/grant:r", f"*{sid}:(OI)(CI)F"], check=True, stdout=subprocess.DEVNULL)


def check_root(path, *, directory):
    try:
        info = path.lstat()
    except FileNotFoundError:
        return
    expected = stat.S_ISDIR if directory else stat.S_ISREG
    if not expected(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        raise ValueError(f"路径类型异常或指向链接：{path}")


def entries(path):
    info = path.lstat()
    if getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        if info.st_reparse_tag not in (stat.IO_REPARSE_TAG_SYMLINK, stat.IO_REPARSE_TAG_MOUNT_POINT):
            raise ValueError(f"不支持的重解析点：{path}")
        yield path, "link"
    elif stat.S_ISDIR(info.st_mode):
        yield path, "dir"
        for child in path.iterdir():
            yield from entries(child)
    elif stat.S_ISREG(info.st_mode):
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
        try:
            root.lstat()
        except FileNotFoundError:
            continue
        for path, kind in entries(root):
            if path == root and kind != ("dir" if root.name == ".claude" else "file"):
                raise ValueError(f"配置根路径类型异常：{path}")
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


def backup(home, final):
    batch = final.with_name(final.name + '.partial')
    if os.path.lexists(final):
        raise FileExistsError(final)
    snapshot = inventory(home)
    if not snapshot:
        raise ValueError("没有可备份的 Claude 配置")
    check_root(batch.parent, directory=True)
    batch.mkdir(parents=True, exist_ok=False)
    restrict_backup(batch)
    for key, record in snapshot.items():
        target = batch / key
        if record[0] == "dir":
            target.mkdir()
        elif record[0] == "file":
            check_root(home / key, directory=False)
            shutil.copy2(home / key, target, follow_symlinks=False)
            check_root(target, directory=False)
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
    batch.rename(final)


def cache_targets(home, protected):
    root = home / ".claude"
    check_root(root, directory=True)
    check_root(home / ".claude.json", directory=False)
    names = {name.casefold() for name in protected} | {".git", ".codex", "usage-data"}
    targets = []
    for name in ("cache", "stats-cache.json"):
        path = root / name
        try:
            info = path.lstat()
        except FileNotFoundError:
            continue
        expected = stat.S_ISDIR if name == "cache" else stat.S_ISREG
        if not expected(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            print(f"保留链接或类型异常的目标：{path}")
            continue
        for child, kind in entries(path):
            if kind == "link" or child.suffix.lower() == ".jsonl" or child.name.casefold() in names:
                print(f"保留含受保护内容的目标：{path}")
                break
        else:
            targets.append(path)
    return targets


def process_report():
    script = r"""$ErrorActionPreference='Stop'
$session=(Get-Process -Id $PID).SessionId
Get-CimInstance Win32_Process | Where-Object {
    $_.SessionId -eq $session -and ($_.Name -match '^claude([.-].*)?\.exe$' -or
       ($_.Name -eq 'node.exe' -and (!$_.CommandLine -or $_.CommandLine -match '@anthropic-ai[\\/]claude-code[\\/]')))
} | ForEach-Object {
    Write-Output ("{0} PID={1}" -f $_.Name,$_.ProcessId)
}"""
    command = [system_tool(r"WindowsPowerShell\v1.0\powershell.exe"), "-NoProfile", "-NonInteractive", "-Command", script]
    result = subprocess.run(command, capture_output=True, timeout=30)
    if result.returncode:
        raise RuntimeError("无法检查 Windows 进程，请检查 CIM 服务和访问权限")
    return result.stdout.decode("ascii", errors="replace").strip()


def ensure_idle():
    processes = process_report()
    if processes:
        raise RuntimeError(f"请先退出 Claude 或核对无法辨认的同用户 Node 进程：{processes}")


def run(home, audit, under_claude, cli, protected):
    if os.environ.get("CLAUDE_CONFIG_DIR"):
        raise ValueError("Windows 清理只支持默认配置目录；自定义目录可使用 --context")
    if sys.platform == "win32":
        # Use extended-length paths for deep project transcripts, including UNC homes.
        raw = str(home.absolute())
        prefix = "\\\\?\\"
        if not raw.startswith(prefix):
            home = Path(prefix + ("UNC" + raw[1:] if raw.startswith("\\\\") else raw))
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    parent = home / "Claude-Backups"
    check_root(parent, directory=True)
    batch = parent / stamp
    targets = cache_targets(home, protected)
    print("配置来源：", home / ".claude", home / ".claude.json")
    print("备份位置：", batch, "（包含凭据）")
    for path in targets:
        print("待隔离缓存：", path)
    zone = subprocess.check_output([system_tool("tzutil.exe"), "/g"], text=True).strip()
    print("Windows 时区：", zone)
    if audit:
        print('相关进程：', process_report() or '无')
        return 0
    if under_claude or not sys.stdin.isatty():
        raise RuntimeError("请退出 Claude 并在交互终端执行")
    logout = input("通过 Claude CLI 退出本机登录？[y/N] ").strip().lower() == "y"
    taipei = zone != "Taipei Standard Time" and input("切换到台北时区？[y/N] ").strip().lower() == "y"
    print("备份并校验后隔离以上缓存；退出 CLI：", logout, "；设为台北时区：", taipei)
    cli_path = cli() if logout else None
    if input("输入 CONFIRM 执行：").strip() != "CONFIRM":
        print("已取消，没有修改任何内容。")
        return 1
    ensure_idle()
    backup(home, batch)
    print("备份已校验：", batch, flush=True)
    ensure_idle()
    if cache_targets(home, protected) != targets:
        raise RuntimeError("缓存清单已变化，请重新审计")
    quarantine = batch / "quarantine"
    for path in targets:
        quarantine.mkdir(exist_ok=True)
        try:
            path.rename(quarantine / path.name)
        except OSError as error:
            raise RuntimeError(f"隔离在 {path} 处停止；已移入的项目位于 {quarantine}，请按原名恢复。") from error
        print("已隔离：", path)
    if logout:
        subprocess.run([cli_path, "auth", "logout"], check=True)
        print("已退出 Claude CLI")
    if taipei:
        print("请在 Windows 设置 → 时间和语言 → 日期和时间关闭“自动设置时区”。")
        subprocess.run([system_tool("tzutil.exe"), "/s", "Taipei Standard Time"], check=True)
        if subprocess.check_output([system_tool("tzutil.exe"), "/g"], text=True).strip() != "Taipei Standard Time":
            raise RuntimeError("台北时区验证失败")
    return 0
