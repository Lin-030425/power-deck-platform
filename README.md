# Power Deck 固件与上位机

本仓库包含 **Power Deck 固件**和**电脑端坐标监测上位机**两个代码模块，分别维护使用说明和构建环境。通信协议与验证记录放在 docs，自动测试放在 tests。

当前可用功能：ESP32-C6 生成三维仿真坐标，每 200 ms（目标 5 Hz）通过 Wi-Fi UDP 发送；电脑窗口显示坐标、平面轨迹、高度变化及接收统计，并支持 CSV 记录。坐标明确标记为 `simulated=true`，不是实际定位结果。当前协议不包含飞行控制命令。

## 获取代码

独立仓库：[Lin-030425/power-deck-platform](https://github.com/Lin-030425/power-deck-platform)。这是私有仓库，需要登录拥有访问权限的 GitHub 账号。

在仓库网页选择 **Code → Download ZIP**，下载后完整解压，再用 VS Code 打开对应目录。也可以使用已配置 GitHub SSH 登录的电脑克隆：

```bash
git clone git@github.com:Lin-030425/power-deck-platform.git
cd power-deck-platform
```

## 仓库结构

```text
power-deck-platform/
├── README.md                          # 总览与使用入口
├── start.py                           # python3 start.py 启动上位机
├── .gitignore                         # 忽略本地凭据、构建缓存、录制数据
├── THIRD_PARTY_NOTICES.md              # 来源与许可说明
├── firmware/
│   └── power_deck/                    # ESP32-C6 / ESP-IDF 完整工程
│       ├── README.md                  # 配置、编译、烧录、查 IP
│       ├── CMakeLists.txt
│       ├── sdkconfig
│       ├── sdkconfig.defaults
│       └── main/                      # 坐标、Wi-Fi、UDP 等板端源码
├── apps/
│   └── power_deck_monitor/            # 电脑端窗口与终端接收器
│       ├── README.md                  # 启动、连接、演示、CSV
│       ├── start.py                   # 自动选择可用的 Tkinter 环境
│       ├── launch_gui.py
│       ├── tools/                     # 界面、接收后端与终端工具
│       ├── Power Deck 坐标监测.app/    # Mac 启动器，依赖同目录源码
│       ├── 启动坐标上位机.command
│       └── 启动坐标上位机.bat
├── docs/
│   ├── power_deck/protocol.md         # 坐标格式、端口、心跳与轨迹
│   ├── repository-layout.md           # 两个代码模块的目录约定
│   └── validation.md                 # 验证范围与未验证事项
└── tests/
    ├── power_deck/                    # C 编码器与 Python 解码互通
    ├── power_deck_monitor/            # GUI 后端 UDP、线程、CSV
    └── repository/                    # 本地配置与启动器检查
```

## 使用入口

| 任务 | 使用说明 | VS Code 打开目录 |
| --- | --- | --- |
| 配置并烧录 Power Deck | [Power Deck 使用说明](firmware/power_deck/README.md) | `firmware/power_deck` |
| 打开电脑上位机窗口 | [上位机使用说明](apps/power_deck_monitor/README.md) | `apps/power_deck_monitor` |
| 查看通信约定 | [UDP 与坐标协议](docs/power_deck/protocol.md) | 无需打开工程 |

## 快速跑通 Power Deck

1. 新克隆或解压后的工程，先按 [固件说明](firmware/power_deck/README.md) 创建本地 Wi-Fi 配置。`deck_config.local.h` 被 Git 忽略，不会随仓库分发。
2. VS Code 打开 `firmware/power_deck`，使用 ESP-IDF 6.1，目标选择 `esp32c6`，编译并烧录。
3. 串口日志中找到 `got ip:` 后的板卡地址。USB 用于烧录和日志；坐标通过 Wi-Fi 发送。
4. 关闭旧终端接收程序或旧 GUI。在本仓库根目录启动上位机：

   ```bash
   python3 start.py
   ```

   启动脚本会自动查找已安装且包含 Tkinter 的 Python；也可进入 `apps/power_deck_monitor` 后运行同样的 `python3 start.py`。Mac 也可双击 `apps/power_deck_monitor/Power Deck 坐标监测.app` 或 `.command` 启动器；Windows 可使用 `.bat`。
5. 窗口填写板卡 IP，保留电脑端口 `5005`、板卡端口 `5006`，点击“连接板卡”。如果板端已运行上一版坐标固件，整理仓库后使用新上位机不需要重新烧录。

仅查看窗口效果，可从仓库根目录运行：

```bash
python3 start.py --demo
```

这是电脑生成的本地演示数据，不会连接板卡。

## 验证

在仓库根目录执行：

```bash
python3 -m unittest discover -s tests -v
```

测试依赖 Python 3.10+、本机 C 编译器 `cc`，以及本机 UDP 回环通信权限。自动测试不要求安装 Tkinter，也不需要连接板卡；实际打开图形窗口时才需要 Tkinter。ESP-IDF 固件构建请进入 `firmware/power_deck` 执行 `idf.py build`。

验证结果及限制见 [validation.md](docs/validation.md)。

## 本地配置与分发

- 实际 Wi-Fi 配置放在被 Git 忽略的 `deck_config.local.h` 中，Git 历史和分发 ZIP 不包含这份配置。新机器使用示例文件填写自己的网络；已有本地配置时不要用示例覆盖。
- 构建目录、个人 SDK 路径、实际串口号、录制 CSV、日志及系统缓存不放入版本库。
- `sdkconfig` 保留当前固件可复现的芯片与构建设置；`sdkconfig.old` 和 `build/` 被忽略。
- 克隆仓库会保留 `.git` 提交历史和远程地址；通过网页下载的源码 ZIP 不包含 `.git`，适合直接解压使用。

固件基于 [Lin-030425/apollo-power-deck](https://github.com/Lin-030425/apollo-power-deck) 的提交 `6f46e9d8723cf89939031b1e0e1158f605de2d84`，结合当前使用的坐标发送和窗口代码整理。保留的旧功耗/深度驱动仍在固件中；原 Apollo STM32 工程和 CSI 图像 GUI 没有导入本仓库。来源与许可见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。
