#!/usr/bin/env python3
"""Start the desktop monitor, selecting an installed Python with Tkinter."""
import os
from pathlib import Path
import shutil
import subprocess
import sys


def python_candidates():
    """Prefer the current environment, then other existing installations."""
    candidates = [sys.executable, getattr(sys, '_base_executable', None),
                  shutil.which('python3'), shutil.which('python')]
    for version in ('3.14', '3.13', '3.12', '3.11', '3.10'):
        name = 'python' + version
        candidates.append(shutil.which(name))
        if sys.platform == 'darwin':
            for prefix in ('/opt/homebrew/bin', '/usr/local/bin'):
                candidates.append(str(Path(prefix) / name))
    if sys.platform == 'darwin':
        candidates.extend(str(p) for p in sorted(
            (Path.home() / '.cache/codex-runtimes').glob('*/dependencies/python/bin/python3'),
            reverse=True,
        ))
    seen = set()
    for candidate in candidates:
        if not candidate:
            continue
        try:
            executable = str(Path(candidate).expanduser().absolute())
            if not Path(executable).is_file():
                continue
        except (OSError, RuntimeError):
            continue
        if executable not in seen and os.access(executable, os.X_OK):
            seen.add(executable)
            yield executable


def supports_tk(executable):
    try:
        result = subprocess.run(
            [executable, '-c',
             'import sys, tkinter; '
             'assert sys.version_info >= (3, 10) and tkinter.TkVersion >= 8.6'],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL, timeout=4,
        )
        return result.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def main():
    entry = Path(__file__).resolve().parent / 'launch_gui.py'
    if not entry.is_file() or not (entry.parent / 'tools/coord_gui.py').is_file():
        raise SystemExit('未找到上位机代码。请将 start.py、launch_gui.py 和 tools 保留在同一文件夹。')
    for executable in python_candidates():
        if supports_tk(executable):
            print('正在启动 Power Deck 坐标上位机…', flush=True)
            # Run the GUI entry directly; never re-enter this selector.
            os.execv(executable, [executable, str(entry), *sys.argv[1:]])
    raise SystemExit(
        '没有找到包含 Tkinter 8.6+ 的 Python 3.10+。\n'
        '请安装包含 Tkinter 的 Python，再运行 python3 start.py。\n'
        '检查命令：python3 -m tkinter\n'
        'macOS 的 Homebrew Python 需要安装与其版本匹配的 python-tk。'
    )


if __name__ == '__main__':
    main()
