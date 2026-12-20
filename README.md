![小爪 Mini M13，搭载双麦克风的四层小板与续航版外壳。图为工程模型渲染。](docs/cover.png)

# 🐾 小爪 Mini · 随身语音盒

想做一只小小的语音盒，从这里开始。**23.4 × 30 mm** 的板子上有两颗麦克风、两个侧键和一个 USB-C 口。把它装进薄壳，就能放在桌边用 USB 供电。换个带电池仓的底座，就能试做随身版。

[**📦 下载完整工程**](https://github.com/hanghang0321/LittlePaw-Mini/releases/download/M13/LittlePaw-Mini-M13-Hardware.zip)　·　[嘉立创三件套](https://github.com/hanghang0321/LittlePaw-Mini/releases/download/M13/LittlePaw-Mini-M13-JLC.zip)　·　[外壳打印包](https://github.com/hanghang0321/LittlePaw-Mini/releases/download/M13/LittlePaw-Mini-M13-Print.zip)　·　[🪄 下载 3D 装配动画](https://github.com/hanghang0321/LittlePaw-Mini/releases/download/M13/LittlePaw-Mini-M13-Assembly.html)

> **第一次来，先看动画就好。** 下载上面的 HTML，用电脑上的 Chrome 或 Edge 打开。先选「续航版」或「轻薄版」，再打开「每步停」，就可以一边转动模型，一边看插头和键帽怎么装。动画单独下载就能离线用。

**当前进度**　M13 是供首件试制的开源硬件，已做文件检查和数字试装，尚未实物打样、打印或通电。硬件包中保留离线自检程序，配套日常语音固件已单独提供。

## 🎙️ 让小爪开口说话

**[下载Mini M13 推荐语音固件](https://github.com/hanghang0321/LittlePaw-Firmware/releases/download/v1.0.0/LittlePaw-Mini-M13-Voice-0x0.bin)**　·　[Windows 控制台，内置镜像](https://github.com/hanghang0321/LittlePaw-Console/releases/download/v1.0.0/LittlePaw-Console-Windows-x64.exe)　·　[其他系统](https://github.com/hanghang0321/LittlePaw-Console/releases/tag/v1.0.0)

第一次上电，请先按[原版工装手册](hardware/06-首件测试/Mini-Fixture/01-先做首板自检.md)做硬件自检。通过后，再到 [software](software) 使用这一版的语音程序。原硬件压缩包仍按发布时的内容保留。日常程序从 `0x0` 写入，会覆盖配网区。换 Wi-Fi 时不用重刷。

[配网和按键说明](software/README.md)　·　[校验值](software/SHA256SUMS.txt)　·　[本板固件源码](https://github.com/hanghang0321/LittlePaw-Firmware/tree/v1.0.0/mini)　·　[控制台源码](https://github.com/hanghang0321/LittlePaw-Console)

## 🧸 先挑一个小窝

| | 续航版 · 预留电池仓 | 轻薄版 · 只用 USB |
|:--|:--|:--|
| 外形 | ![续航版正面模型](hardware/02-打印与装配/Case/Images/Battery_Front.png) | ![薄款正面模型](hardware/02-打印与装配/Case/Images/Thin_Front.png) |
| 含键尺寸 | 38.6 × 49.5 × 39.55 mm | 29.65 × 41 × 21.75 mm |
| 整盘打印 | [6 件，含两个键帽](hardware/02-打印与装配/M12-Plates/Battery_M12.3mf) | [4 件，含两个键帽](hardware/02-打印与装配/M12-Plates/Thin_M12.3mf) |
| 怎么出声 | 托架与隔板之间的三侧开口 | 背面八条槽，建议侧立使用 |
| 装配预览 | [看分解图](hardware/02-打印与装配/Case/Images/Battery_E_Front.png) · 13 步 | [看分解图](hardware/02-打印与装配/Case/Images/Thin_E_Front.png) · 10 步 |

两款共用同一块 PCB，**只打印选中的一盘**。保留毫米、100% 比例和原始方向，两个键帽已经排好。面盖上两处拾音孔别被胶带、毛刺或装饰挡住。第一次做，推荐先用 USB 验证声音，再考虑电池。

看到三个版本号也不用猜。**M1** 是主板型号，**M13** 是这次的工程版本，**M12** 是继续兼容的打印件版本。[打印参数](hardware/02-打印与装配/M12-Plates/README.md) · [逐件 STL 与装配](hardware/02-打印与装配/Case/README.md) · [密封垫实尺寸图](hardware/02-打印与装配/密封垫与固定贴-实尺寸.pdf)

## 🧩 从下载到第一块板

1. **在电脑上看全套。** 完整解压 `LittlePaw-Mini-M13-Hardware.zip`，进入 `hardware`，双击 `00-先看这里.html`。这里可以切换两种壳、查零件、算物料费，还能在本机核对打样文件。在 GitHub 看到 HTML 源码时，请下载后打开。
2. **选对三个文件。** 单独解压 `LittlePaw-Mini-M13-JLC.zip` 一次，或直接进入工程里的 [01-JLC](hardware/01-JLC)。下面三项必须来自同一版本。保留里面的 Gerber 压缩包原样，两个 CSV 也不要用表格软件另存。
3. **让工厂先回传预览。** 对照[可复制的工艺确认单](hardware/03-采购和工艺/嘉立创工艺确认单.txt)和[嘉立创图册](hardware/03-采购和工艺/嘉立创工艺图册-M13.pdf)，确认材料、层序、缺料、朝向和分板方式，再决定首件数量。

| 嘉立创页面 | 选哪个文件 | 预览时核什么 |
|:--|:--|:--|
| PCB 制板 | [LittlePaw-Mini-M1-Gerber.zip](hardware/01-JLC/LittlePaw-Mini-M1-Gerber.zip) | 80 × 80 mm 工艺框，中间只有一块小板 |
| BOM 物料表 | [BOM.csv](hardware/01-JLC/BOM.csv) | 买哪些零件，共 47 个料号 |
| CPL 贴片坐标 | [CPL.csv](hardware/01-JLC/CPL.csv) | 零件放在哪儿，共 131 处，背面 101、正面 30 |

**板子为什么变大了？** 机器靠外框夹住小板。框上有四座实心连接桥，贴片后要用合适的治具铣开，不能手掰。先与工厂约好谁来分板。双面贴片，背面先做，正面后做。

<details>
<summary>🔍 展开看四层顺序和钻孔工艺</summary>

FR-4，成品厚 1.20 mm，沉金，绿油白字。由正面向背面排列。内层不可互换，坐标按整框左下角，底面无需自行镜像。

| L1 · GTL | L2 · G1 | L3 · G2 | L4 · GBL |
|:--|:--|:--|:--|
| 正面器件、USB | 参考地 | 电源、信号 | 背面器件、信号 |

机械贯通孔，过孔双面盖油。没有盲埋孔、盘中孔或激光微孔。USB-C 四个固定槽须金属化。有受控阻抗需求时先读[可选工艺](hardware/03-采购和工艺/可选阻抗管控/如何选择.md)。材料、阻抗和贴片条件由工厂复核。

</details>

## 🎙️ 认准正反面，再买喇叭和电池

![USB-C 向下。左边是复位键，右边是下载键。背面的 H3 两针接喇叭，J1 三针接电池。](docs/board-guide.png)

[放大看正面](hardware/04-主板工程/PCB-top.png) · [放大看背面](hardware/04-主板工程/PCB-bottom.png) · [板外件清单](hardware/02-打印与装配/Case/外购件.csv) · [采购与费用范围](hardware/03-采购和工艺/先看采购与报价.md)

- **喇叭接 H3。** 选带插头的 8 Ω、1 W 独立音腔。**1 脚黑负，2 脚红正，两脚都不能接地。** 这个顺序和完整版相反。候选 [C51889623](https://item.szlcsc.com/54562906.html) 的商城摘要写 12 mm，[厂家图纸第 5 页](https://atta.szlcsc.com/upload/public/pdf/source/20250904/5386C8D024C743911263C974AEB68507.pdf#page=5)写 10.5 ± 0.3 mm。下单前要确认实物不超过 **20.80 × 16.20 × 10.80 mm**，12 mm 的装不下。
- **电池接 J1。** 轻薄版留空。续航版按 103035 级 3.7 V、1000 mAh 成品包预留，要求独立保护板、贴芯 10 kΩ B3435 温感和 PHR-3 插头。**1 正、2 温感、3 负。** 还没有确认完全匹配的现货。照[电池订货单](hardware/03-采购和工艺/电池订货与首测/01-电池成品包订货要求.md)核对线长、保护和尺寸，先用[无电量规](hardware/02-打印与装配/可选无电试装/试装方法.md)试装，不能靠合盖挤压电池。

## 🟢 第一声，慢慢来

- [ ] **断电检查。** 不插电池。核对方向和焊点，排查短路，断电接好合格的 H3 喇叭。
- [ ] **先测供电。** 用单路限流 USB 供电，按[首板自检](hardware/06-首件测试/Mini-Fixture/01-先做首板自检.md)核对电压。异常发热或电流异常立刻断电。
- [ ] **只给全新的 Mini 空白板写工装。** 按说明确认镜像和设备。观察绿灯与串口，分别在左右麦附近轻声说话，再按手册触发短暂试音。请勿刷到原微雪板、完整版或日常使用的设备。
- [ ] **最后考虑电池。** 在具备条件的工位完成[温感与禁充验证](hardware/03-采购和工艺/电池订货与首测/02-供电预算与首件温感验收.md)，通过后断开 USB，再接验收合格的电池。没有这些条件时，先用 USB 版。

📋 [可打印的 8 页工单与验收表](hardware/小爪Mini-M13-工单与验收.pdf) · [上电和音频记录表](hardware/03-采购和工艺/电池订货与首测/上电与音频记录.csv)

## 🛠️ 想自己改一改

主控用 ESP32-S3-WROOM-1-N16R8，ES7210 负责采集，ES8311 配合 PAM8302A 驱动小喇叭。Mini 为了省空间，省去了屏幕、相机排线座、扩展排针、TF 卡和七彩灯环。想要这些接口，可以去看[小爪完整版](https://github.com/hanghang0321/LittlePaw-Full)。

| 想做什么 | 从这里打开 |
|:--|:--|
| 看电路、改布线 | [原理图 PDF](hardware/04-主板工程/LittlePaw-Mini-M1.pdf) · [KiCad 10.0.9 工程](hardware/04-主板工程/KiCad) · [整板 STEP](hardware/04-主板工程/LittlePaw-Mini-M1.step) |
| 改外壳或动画 | [结构源码](hardware/02-打印与装配/Case/Source) · [装配 STEP](hardware/02-打印与装配/Case/Assembly) · [动画构建说明](hardware/07-复核与动画源码/装配动画/构建说明.md) |
| 复核检查结果 | [验证范围](hardware/05-工程复核/00-实际验证范围.md) · [附加规则下的 37 个标签提示](hardware/05-工程复核/原理图复核/02-附加规则与网络名对照.md) · [自检源码](hardware/06-首件测试/Mini-Fixture) |

<details>
<summary>🧪 可选，用一分钟核对完整下载</summary>

完整解压后，在能看到 `verify.py` 的目录打开终端，使用 Python 3.10 或更新版本运行 `python -B verify.py`。这个小工具只读本地文件，不联网、不访问设备。它会核对硬件文件的 SHA-256、Gerber 内的图层与钻孔文件，以及 BOM 和贴片表的位号与数量。改图或填表前请先另存工作副本。

</details>

## 🐾 一起养小爪

本项目原创硬件设计采用 [CERN-OHL-P 2.0](LICENSE)，允许商用和改版。分发时请保留许可和来源说明，分发修改版源文件时请写明改了什么、何时修改。参考设计与第三方组件各自适用的条款见 [NOTICE](NOTICE.md)。

[本版发布页](https://github.com/hanghang0321/LittlePaw-Mini/releases/tag/M13) · [硬件文件校验表](hardware/SHA256SUMS.txt) · [反馈打样结果](https://github.com/hanghang0321/LittlePaw-Mini/issues)

欢迎带上版本号、照片和测量条件来分享第一台小爪。贴图前记得遮住地址、订单号和设备标识。
