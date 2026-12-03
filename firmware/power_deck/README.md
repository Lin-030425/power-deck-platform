# Power Deck 固件使用说明

这个目录是 **ESP32-C6 的完整 ESP-IDF 工程根目录**。当前默认独立生成仿真坐标，通过 Wi-Fi UDP 发送给电脑，每 200 ms 一条，目标频率 5 Hz。

## 1. 硬件与环境

- Power Deck 主控：ESP32-C6，原理图标注 `ESP32-C6-MINI-1-N4`。
- SDK：使用已验证的 ESP-IDF 6.1，VS Code 扩展发布者为 Espressif Systems。
- 一根可传数据的 USB 线；电脑与板卡加入可互通网络，板卡使用 2.4 GHz Wi-Fi。
- 默认 `COORD_SIM_ONLY=1`，不依赖 Apollo、定位模块或 INA226 读数。

保留现有 `sdkconfig`：目标 `esp32c6`、FreeRTOS 100 Hz、Flash 配置 2 MB。原理图模块型号与 Flash 配置不同，不据此自动修改分区或 Flash 设置；如需调整，应独立核对硬件与镜像布局。

## 2. 配置 Wi-Fi

从本目录执行：

```bash
cp main/Inc/deck_config.local.example.h main/Inc/deck_config.local.h
```

编辑新文件，填写自己的网络：

```c
#define POWER_WIFI_SSID "你的2.4GHz网络名称"
#define POWER_WIFI_PASSWORD "你的网络密码"
```

`deck_config.local.h` 已被仓库 `.gitignore` 忽略，Git 不会提交它，源码 ZIP 也不会带它。主配置头会自动加载该文件；没有本地文件时使用占位符，因此应在实际烧录前填写网络。

**如果正在使用本次整理后的本机工作目录，这个本地文件已保留了现用网络配置，可以直接使用，不要用示例覆盖。** 新克隆或解压 ZIP 的用户需要自行创建。

## 3. 用 VS Code 打开

1. “文件 → 打开文件夹”，选择本仓库的 `firmware/power_deck`。打开后应看到 `main`、`CMakeLists.txt` 和 `sdkconfig`。
2. 选择 ESP-IDF 6.1 环境。命令面板：`ESP-IDF: Select Current ESP-IDF Version`。
3. 目标应为 `esp32c6`；需要改变时使用 `ESP-IDF: Set Espressif Device Target`。
4. USB 连接板卡，使用 `ESP-IDF: Select Port to Use` 选择实际串口。本仓库不预设个人 SDK 路径或串口号。
5. 执行 `ESP-IDF: Build, Flash and Start a Monitor on your Device`。选择烧录方式时使用 UART，端口以电脑实际识别为准。

命令面板在 Mac 使用 `⌘ + Shift + P`，Windows/Linux 使用 `Ctrl + Shift + P`。

## 4. 使用 ESP-IDF 终端

在已激活的 ESP-IDF 终端进入本目录：

```bash
idf.py build
idf.py -p <实际串口> flash monitor
```

把 `<实际串口>` 整体替换为电脑识别的端口，例如 macOS 的 `/dev/cu.usbmodemXXXX` 或 Windows 的 `COMx`，不要照抄占位符。`idf.py --version` 可确认 SDK。

若新环境需要重设目标，先运行 `idf.py set-target esp32c6`，再构建。ESP-IDF 自己管理 Python 与 RISC-V 工具链；上位机的 Python 环境与此分别管理。

如果未自动进入下载模式，按住 BOOT，按一下 RESET，再释放 BOOT 并烧录。烧录后释放 BOOT，再复位运行。持续显示 `waiting for download` 表示尚处于下载模式。退出 monitor 使用 `Ctrl + ]`。

## 5. 获取板卡 IP 并接收

应用启动并连网后，串口中会出现类似：

```text
I (3250) wifi_sta: got ip:192.168.1.105
```

`got ip:` 后是**板卡 IP**。示例 IP 不能直接照搬；更换网络或重新分配地址后应重新查看。若打开日志太晚错过这一行，在 monitor 打开时按 RESET 重看。

上位机操作见 [电脑端使用说明](../../apps/power_deck_monitor/README.md)。USB 串口用于烧录和日志，上位机坐标数据走 Wi-Fi。

板端等待电脑向 UDP `5006` 发送 `PDHELLO1`，然后每 200 ms 向该电脑心跳源 IP/端口发送当前坐标。电脑默认端口为 `5005`，每秒续租一次，租约约 5 秒。未启动接收端时 `peer=0`、`skip` 增加属于正常等待状态。

## 6. 修改采样与轨迹

| 内容 | 位置 | 当前值 |
| --- | --- | --- |
| 独立模式 | `main/Inc/deck_config.h` → `COORD_SIM_ONLY` | `1` |
| 采样周期 | 同上 → `COORD_SAMPLE_PERIOD_MS` | `200` ms |
| 无人机标识 | 同上 → `COORD_SIM_DRONE_ID` | `1` |
| 板卡发现端口 | 同上 → `STREAM_DISCOVERY_PORT` | `5006` |
| 坐标公式 | `main/Src/coord_protocol.c` → `coord_sim_sample` | 半径 2 m，20 s 一圈 |
| 周期任务与发送 | `main/Src/coord_sim.c` | FreeRTOS 调度、非阻塞 UDP |

公式、JSON 字段与坐标系详见 [协议说明](../../docs/power_deck/protocol.md)。板端公式修改后要重新编译烧录；上位机本地演示的公式在它自己的后端中，若希望演示同步也应相应修改。

## 7. 保留的原有模块

将 `COORD_SIM_ONLY` 改为 `0` 可编译原有功耗/深度流加坐标的组合模式。这会重新启用原 INA226 与 SPI 数据流，资源需求、Apollo 接线和上游数据条件仍按原工程处理。坐标窗口只显示坐标，不显示 CSI 图像。

当前独立模式不初始化这些接口。原 SPI 配置使用 GPIO6/7/4（SCK/MOSI/CS）；此版原理图将 GPIO4 标作 LP_UART_RXD，组合模式需要核对实际接线并避免一脚同时承担冲突用途。当前 I2C 配置为 SDA GPIO19、SCL GPIO18。

## 8. 常见日志

| 日志/字段 | 含义或处理 |
| --- | --- |
| `retry to connect to the AP` | 检查 Wi-Fi 名称、密码和 2.4 GHz 网络。 |
| `got ip:` | 网络地址已获得，将其填入上位机。 |
| `wifi=1` | 当前 Wi-Fi/IP 状态就绪。 |
| `peer=1` | 已有有效电脑接收端心跳。 |
| `tx` | 累计成功提交给 UDP 发送接口的数量，不等同于电脑收到数量。 |
| `skip` | 未连网、没有接收端或发送接口等待重试时跳过的发送。 |
| `err` | 发送接口初始化或发送失败次数。 |

更完整的验证范围见 [验证记录](../../docs/validation.md)。软件构建与回环测试不能替代实物无线收包测量。
