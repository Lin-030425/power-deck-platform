# 本次整理范围

本仓库收录 Power Deck 固件及新增的坐标监测窗口。原 Apollo STM32 工程、原 CSI GUI、烧录工具和其二进制资源不在本仓库中。以下保留上游完整仓库的来源说明，涉及未收录目录的许可文件仍应到上游项目查询；不据此宣称本仓库包含这些文件。

基线：https://github.com/Lin-030425/apollo-power-deck ，提交 `6f46e9d8723cf89939031b1e0e1158f605de2d84`。新增的坐标发送、接收窗口及本次目录整理没有重新统一授权第三方代码；保留每个文件的现有声明。

---

# 代码来源和第三方许可

本仓库是当前联调工程的整理快照，不把第三方代码重新统一许可为 MIT 或其他许可证。请保留原文件头和目录内的许可文件。

| 内容 | 来源 |
| --- | --- |
| Apollo 基础工程 | https://github.com/shibonW/Apollo_base 的本机工作副本 |
| Power Deck、原始上位机和网络协议 | https://github.com/treelazy123/Apollo_Power_Deck 的本机工作副本 |
| CSI 上位机改动 | 本机 PowerDeck_CSI_GUI 0.6.0 |
| Apollo 原版烧录工具 | 本机 Downloads/scripts，保留原脚本文件 |
| NOR 外部加载器 | 本机 Nor_flash_test/ExtMemLoader 的 STM32N6_MT25QU02_4S4S4S.stldr |

已保留的许可文件包括 STM32 HAL、CMSIS、FreeRTOS 和 STM32 ExtMem Manager 各自目录中的 LICENSE 文件。VL53L9、转换库、其他项目文件和二进制加载器的使用条件以原作者提供的声明为准；本仓库没有替原作者补发新的授权。

`tools/scripts/assets/seu_logo.png` 沿用原工具资源及原脚本中的来源说明，不表示第三方商标授权。
