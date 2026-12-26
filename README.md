# PS5加加

PS5 主界面性能监控 HUD：中文界面，12 项实时数据，网页里直接调颜色 / 字号 / 位置 / 背景。

> **基于 [smoxa/ps5-new-overlay](https://github.com/smoxa/ps5-new-overlay) `v1.0.19` 修改。**
> 感谢原作者 **smoxa** 开源了 Mono / PUI 标签、TextColor setter 与网页面板这一整套方案，没有它就没有这个中文版。
> 中文适配 / 修改：**鱼加面汉化**

---

![PS5加加 HUD 预览](docs/preview.jpg)

![HUD 细节：绿 / 黄 / 红三档](docs/preview-detail.png)

网页控制面板（`http://<主机IP>:8585`）：

![网页面板](docs/webui.png)

---

## 功能

- **12 项监控**：FPS、CPU / GPU / 固态温度、CPU 负载、主频、显频、内存、显存、风扇、功耗、时间
- **三档配色**：数值随负载实时变绿 / 黄 / 红（不重建 HUD）
- **网页面板**：`http://<主机IP>:8585`，可改颜色、字号、条高、位置、偏移、背景、指标开关与排序
- **内存 / 显存共用 16G 口径**：两行各显示「已用/16G」，颜色按两者**已用相加**判档（`≤8` 绿、`8–12` 黄、`>12` 红），两行永远同色（jj27）
- **配置文件自动生成**：`/data` 不可写时自动改写到 `/user/data/overlay/config.ini`

## 安装

1. 主机上启动加载器（监听 `9021`）；
2. 把 [`PS5加加_v4.37_jj27.elf`](PS5加加_v4.37_jj27.elf) 发送到 `9021`（或经 PLM 的 payload 槽位加载）；
3. 浏览器打开 `http://<主机IP>:8585`，标题旁显示 **v4.37**。
   `v4.37` 上叠加的是 `jj27` 补丁集，版本串本身未改。

> 之前注入过旧版、HUD 有重影时，先重启主机再注入。
> 想留旧版做对照，用 PLM 新建一个独立槽位装新版，别覆盖在用的那个槽位。

## 配置

默认值（没有配置文件时使用）：

| 项 | 值 |
| --- | --- |
| 字号 / 条高 | 14 / 24 |
| 位置 | 顶部居中，偏移 0 |
| 背景 | `#000000`，70% |
| 指标颜色 | 全部 `#878787`（数值颜色仍随档位实时变） |
| 默认关闭 | 主频、显频、功耗 |

配置文件查找顺序：`/data/overlay/config.ini` → `/data/ps5_overlay.ini` → `/user/data/overlay/config.ini`。
已有配置文件时以文件为准，不会被默认值覆盖。

## jj27 更新（最新）

- **显存分母改真值**：`%.1fG/2.3G` → `%.1fG/16G`（PS5 显存与内存共用 16G 统一内存，2.3G 是错口径）
- **合计判色**：内存、显存各自显示已用，颜色改按「内存已用 + 显存已用」判档，两行共用同一合计色
- **边界**：`≤8G` 绿、`8G<x≤12G` 黄、`>12G` 红（按整数位比较）
- **修掉内测版崩溃**：v24–v26 在 PIE 基址偏移下用绝对地址写全局，导致 `SceShellUI` 重启；jj27 改 RIP 相对寻址并把桩放进死方法体 `0xC63..0xCEA`，实机稳定

完整说明见 [更新日志_jj27.md](更新日志_jj27.md)，技术细节见 [docs/NOTES_jj27.md](docs/NOTES_jj27.md)。

## v4.15 更新

- 修复显存颜色红绿反转（原来空闲红、占用高绿）
- 修复部分固件注入后不生成配置文件
- 默认配置改为当前在用配置
- 插件 / 网页版本号统一为 `v4.15`

完整说明见 [更新日志_v4.15.md](更新日志_v4.15.md)。

## 校验

```
PS5加加_v4.37_jj27.elf    935,712 字节
md5  8163530a0136210d4bf131de73199696   ← 当前成品

PS5加加_v4.37_base.elf    935,712 字节
md5  2374020dc5d0a2598c0cc6a3e7ab9766   ← 打补丁的底座（v4.37 原版）

PS5加加_v4.15.elf         935,712 字节
md5  477ceaa43a8fe10d65eb8de89f3fcade   ← 历史版本
```

## 源码 / 实现

上游 C++ 工程不在本仓库（原始项目 [smoxa/ps5-new-overlay](https://github.com/smoxa/ps5-new-overlay) 只发布 ELF）。
所以这里的「源码」= **网页面板源码 + 二进制补丁脚本**，它们合起来能完整复现 v4.15：

| 路径 | 内容 |
| --- | --- |
| [`webui/index.html`](webui/index.html) | 网页面板 v4.15 源码（含指标定义、三档阈值 `RULES`、预览渲染、配置读写），改完替换 ELF 里对应片段即可 |
| [`tools/`](tools/) | 逆向 / 补丁脚本：内嵌 ELF 解析、带注解的反汇编、显存颜色修复、v4.15 全量构建、假值测试、预览图渲染 |
| [`docs/NOTES_vram_color.md`](docs/NOTES_vram_color.md) | 踩坑笔记：显存颜色链路、`OverlayConfig` 字段偏移、metric type 对照、配置文件生成路径 |
| [`tools/build_v27.py`](tools/build_v27.py) | jj27 二进制补丁脚本：分母串替换 + 四处判色重定向 + RIP 相对桩（输入 `PS5加加_v4.37_base.elf`，输出 `PS5加加_v4.37_jj27.elf`） |
| [`docs/NOTES_jj27.md`](docs/NOTES_jj27.md) | jj27 补丁笔记：两段判色链路、整数位解析、PIE 绝对地址崩溃根因、改动面与已知限制 |

构建方式：

```bash
pip install capstone keystone-engine pyelftools pillow
python tools/build_v1021.py          # 生成 PS5加加_v4.15.elf（历史，底座 v4.15）
python tools/build_v27.py            # 生成 PS5加加_v4.37_jj27.elf（当前，底座 v4.37）
python tools/build_v1021.py --inject # 直接推到主机 9021
```

> ELF 是「外层 loader + `0x1ADF0` 处内嵌插件 ELF」的双层结构，脚本里所有地址都是内嵌 ELF 的 VA，
> 细节见 [tools/README.md](tools/README.md)。

## 致谢

- [smoxa/ps5-new-overlay](https://github.com/smoxa/ps5-new-overlay) `v1.0.19` —— 原始项目（HUD 构建、Mono 调用、Web 面板、配置系统）
- **鱼加面汉化** —— 中文适配与界面
- 帮忙测试各版本固件、反馈显存颜色与配置文件问题的朋友

## 免责声明

仅供个人学习、自用主机折腾。修改固件 / 注入进程有风险，使用后果自负。
原始项目未附带开源许可证，本项目仅作为**非商业的修改版分发**，原项目版权归其作者所有；如原作者有异议会立即下架。
