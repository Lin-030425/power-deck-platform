#!/usr/bin/env python3
"""Launch the Power Deck desktop window from any working directory."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent / 'tools'))
try:
    from coord_gui import main
except ModuleNotFoundError as error:
    if error.name not in ('tkinter', '_tkinter'):
        raise
    raise SystemExit(
        '当前 Python 缺少 Tkinter。请使用包含 Tkinter 的 Python 3.10+。\n'
        '可先执行 python3 -m tkinter 检查；macOS Homebrew 的 Python 需安装匹配版本的 python-tk。\n'
        '也可使用本目录的“启动坐标上位机.command”，它会自动查找可用环境。'
    ) from None

if __name__ == '__main__':
    main()
