#!/bin/bash
# Launch from Finder; prefer a Python installation that includes Tkinter.
gui_root="$(cd "$(dirname "$0")" && pwd)"
cd "$gui_root" || exit 1
for gui_python in "$(command -v python3)" /opt/homebrew/bin/python3.13 /opt/homebrew/bin/python3.12 /usr/local/bin/python3 /usr/bin/python3 "$HOME"/.cache/codex-runtimes/*/dependencies/python/bin/python3; do
    if [ -x "$gui_python" ] && "$gui_python" -c 'import sys, tkinter; assert sys.version_info >= (3, 10) and tkinter.TkVersion >= 8.6' >/dev/null 2>&1; then
        "$gui_python" "$gui_root/launch_gui.py" "$@"
        gui_result=$?
        if [ "$gui_result" -ne 0 ]; then
            echo "窗口启动失败，请保留上方错误信息。"
            read -r -p "按回车键关闭…" gui_reply
        fi
        exit "$gui_result"
    fi
done
echo "没有找到包含 Tkinter 的 Python 3。"
echo "请安装带 Tkinter 的 Python 3.10+，再双击本文件。"
echo "Homebrew Python 可安装匹配版本的 python-tk；先用 python3 -m tkinter 检查。"
read -r -p "按回车键关闭…" gui_reply
exit 1
