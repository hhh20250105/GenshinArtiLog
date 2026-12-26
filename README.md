# GenshinArtiLog · 圣遗物手记

Windows 上的《原神》圣遗物掉落记录与统计工具。通过本地 OCR 识别简体中文圣遗物详情，按套装、部位和词条统计掉落，支持标记出货、对比 GOOD 背包和导出 CSV。

**[桌面版图文使用说明](docs/使用说明.md)**：从第一次全屏采集到核对掉落、计算出货率、导出与备份，附[常见问题](docs/使用说明.md#常见问题)。

## 从源码启动

仓库包含源码和图标，不含打包后的 EXE。安装 64 位 Python 3.10，在项目根目录打开 PowerShell：

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-desktop.txt
.\.venv\Scripts\python.exe desktop.py
```

生成单文件桌面程序：退出正在运行的桌面版，再执行 `.\.venv\Scripts\python.exe -m PyInstaller --noconfirm --distpath . desktop.spec`。

## 独立 Windows 版（推荐）

直接双击项目目录下的 `圣遗物手记.exe`，无需打开 CMD、浏览器或网页服务。点「开始采集」后可关闭窗口，程序会收起到系统托盘，右键花朵图标可停止采集或退出。再次双击同一程序会唤回窗口。可直接查看掉落记录、待确认、数据分析；支持截图导入、粘贴、手动登记、GOOD 对比和 CSV 导出。

程序直接使用 EXE 同目录的 `data/journal.sqlite3`。移到别处使用时请退出手记后连同 data 目录一起移动。默认启动时不采集，直接运行 `圣遗物手记.exe --capture` 可启动托盘采集。网页和桌面版共用记录，采集开关各自独立，请只开启其中一个。

更新桌面图标时可在安装 Node 开发依赖后使用 `node tools/desktop-assets.mjs`。

## 旧版网页入口

本机启动：双击 `启动圣遗物手记.cmd` 打开 http://127.0.0.1:17383/ ，或双击 `开始后台采集.cmd` 直接进入托盘采集。服务只监听本机。SQLite 文件位于 `data/journal.sqlite3`，数据不在浏览器缓存中。备份时请先停止写入。不同游戏账号的数据没有自动分区。

## Windows 后台采集

1. 点击首页「原神后台采集」或使用独立采集入口。自动匹配 YuanShen.exe / GenshinImpact.exe 主窗口。切回全屏游戏即可，浏览器可以关闭。游戏最小化时暂停取帧，恢复后自动重连。黑屏时建议使用无边框全屏。
2. 在刷本结算页逐件点开 +0 圣遗物详情，先停留 3 至 5 秒，听到系统提示音后换下一件。提示音表示新增了一条记录，含待确认项。完全相同的重复件不会响。仅显示图标时无法记录完整词条。
3. 连续两次识别一致、包含结算提示且无识别警告的记录自动计入统计。背包或结算标记不清晰的记录、读数冲突的记录先进入「待确认」。只想手动核对时取消「结算自动入库」。不要在开启采集时长时间翻看旧库存，以免产生无关待确认项。
4. 托盘中的花朵图标有绿色标记时表示采集已开启。右键可查看状态、停止采集、切换提示音、打开统计页或退出程序。关闭浏览器不会停止后台采集。游戏结束后可在托盘停止，避免下次打开游戏时自动重连。停止后本次计数保留到下一次开始，历史统计一直保留。

## 其他采集方式

1. 浏览器采集：在 Chrome 或 Edge 打开手记，点「浏览器采集」，在浏览器的**窗口**列表选《原神》。此模式关闭页面即停止。看不到游戏窗口时用上面的 Windows 后台采集。
2. 在结算页或背包逐件展示简体中文、未强化（+0）的详情面板。保持窗口未最小化，每件先留 3 至 5 秒；具体取决于电脑速度。要统计全部掉落，不能只看想留的。只有图标的奖励列表不足以判断词条。
3. 点「停止采集」。打开「待确认」，核对星级、主副词条及数量。用铅笔修正并确认，星芒按钮标记满意的掉落。无警告不等于识别绝对正确。确认后才计入统计。
4. 漏记时，在首页点选部位、词条后「记录掉落」，或粘贴、拖放一张单件详情图，支持选择多张图片。副词条可全部不记；选了词条后，数值可留空。点击右上角下载图标导出当前筛选范围的 CSV。
5. 每日统计按本地日历日期计算，不以游戏凌晨重置时间划分。日期可以在表单中修改。

**口径**：总数和标记出货率按已确认件数计算。出货由你自己标记，不等于双暴。双暴是副词条中同时存在暴击率与暴击伤害。双暴率、初始四词条率和副词条出现率只以填过副词条的已确认件为分母；请筛选五星查看五星单独表现。按件统计，不是按秘境次数、树脂或官方概率。多种副词条可同时出现，各自出现率相加不一定为 100%。

**去重**：窗口和截图按当天套装、星级、部位、主词条及副词条数值组合去重，采集会话还会记住已识别的组合。完全相同的两件可能合并，需手动补记。OCR 读数变化可能产生多余候选，在待确认里删除即可。没有自动读取账号、游戏内存或控制键鼠。只处理用户主动选择的窗口或图片，原始帧在本地服务中处理，不写入数据库，不向外部 OCR 服务发送。

## 现成扫描器

「背包对比」接收两份 GOOD JSON（如 [Yas](https://github.com/wormtql/yas) 的 GOOD 导出），分别是同一账号、相同扫描范围的刷本前后快照。工具按属性组合比较未强化库存的件数，不受排序、装备位置和锁定状态影响。仅将新增的 +0 件送入待确认。请在强化、分解或合成前导出，期间发生的其它来源新增也可能被计入。若用过窗口采集，请核对重复提示。不支持直接导入单次库存充当掉落历史。

## 维护

运行时只需 Python，已附本地图标和套装目录。重建环境（Windows，Python 3.10）：

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py --open
```

测试：`.\.venv\Scripts\python.exe -m unittest discover -s tests -v`；安装 Node 开发依赖 `npm.cmd ci` 后可以运行 `npm.cmd test`（Chrome）。界面测试使用独立临时库。若存在 `test-output/sample.jpg`（[测试样图](https://github.com/yllhwa/GenshinSpider/blob/main/CV/python/test1.jpg)），同时测试真实截图识别与模拟窗口流。套装数据可用 `npm.cmd run assets` 再生成。

## 来源

- [genshin-db](https://github.com/theBowja/genshin-db)：套装、星级、名称和图标标识，当前目录含 65 套、309 件；图标经 [Enka.Network](https://enka.network/) 获取，游戏素材归原权利方所有。
- [RapidOCR](https://github.com/RapidAI/RapidOCR)：离线中文识别。界面图标由 [Lucide](https://lucide.dev/) 提供，见 `static/lucide-license.txt`。
- 参考了 [GenshinArtifactRecorder](https://github.com/kyloris0660/GenshinArtifactRecorder) 的掉落记录字段和 [Yas 的 GOOD 导出结构](https://github.com/wormtql/yas/blob/main/yas-genshin/src/export/artifact/good.rs)。无需运行这些项目即可使用手记的手动和图像采集功能。
