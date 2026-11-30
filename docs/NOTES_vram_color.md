# v1.0.20 显存颜色 bug 追查记录

## 现象
- 显存数值显示正确（形如 `0.4G/2.3G`）
- 颜色红绿反了：空闲红、占用高绿
- 用户确认：改网页里的颜色，要「重建/刷新页面」才生效（这是配置色的固有行为，
  与动态档位色无关）

## 结论（2026-11-30 更新：根因已定位并修复）

显存颜色有两层来源，**两层都来自 cave `0xD90C0` 里同一段档位判断**：

1. **创建时**：`build_hud` 的值标签走 `jmp 0xD9660`（cave），按
   `0xCEFA0 + (metric&0xB)*4` 取 RGBA 写进 `CreateLabel` 的颜色参数。
   显存 metric type = 7 → 读 `0xCEFBC`，这个槽正是 `0xD90C0` 每秒写进去的档位色。
2. **每秒刷新时**：`0xD90C0` 调完 Text setter 后，再按同一档位从 `0xD8470`
   取浮点 RGBA，`CreateUIColor` + `mono_runtime_invoke(TextColor setter)`。

所以「重建后的颜色」和「实时颜色」是同一个桶算出来的，改一处没用。

### 档位为什么反了
显存那行文字 = `%.1fG/2.3G`，数值等于
`get_page_table_stats(1,2,…)` 两个输出的差，和内存行（`%.1fG/16G`）同一条减法，
是 **已用 GB**（不是剩余）。但 cave 的档位是按「剩余」写的：

| 解析出的整数 | 原逻辑 | 应该是（按已用） |
| --- | --- | --- |
| 0（已用 0.xG） | 红 2 | 绿 0 |
| 1（已用 1.xG） | 黄 1 | 黄 1 |
| ≥2（已用 2.xG） | 绿 0 | 红 2 |

于是空闲 0.xG 显示红、占用 2.xG 显示绿。

### 上次为什么"改档位常量没效果"
`redtest2.py` 只改了第一处（`0xD90F1`/`0xD90FC`，写配置槽的那份），
**第二处 `0xD91F9`/`0xD9204`（真正调 TextColor、决定屏幕上颜色的那份）没改**，
所以屏幕颜色不变。

## 修复（已注入验证）
`kus_fix\patch_vram_color.py`：把 **两处** 档位块的默认值/零档值对调

- `0xD90F1` `mov r8d,0` → `mov r8d,2`
- `0xD90FC` `mov r8d,2` → `mov r8d,0`
- `0xD91F9` `mov r8d,0` → `mov r8d,2`
- `0xD9204` `mov r8d,2` → `mov r8d,0`

结果：已用 <1G 绿、1G 黄、≥2G 红。
产物：`C:\Users\Administrator\Desktop\PS5加加_显存颜色修复.elf`
（935,712 字节，md5 `5d6eab8a25d73e75f506ea18250e48fa`），已发到 9021。

## 还没动的地方 / 备注
- 显存显示的是「已用/2.3G」，但网页 v4.14 的规格写的是
  `vramFreeG = 2.3*(1-pct)`，即 **剩余/2.3G**（`RULES.vram = {good:2, warn:1,
  higherBetter:true}`）。如果要和网页预览一致，要改的是数值而不是颜色：
  减法的两个输出里第二个就是剩余（内存行是 total-free=已用），
  把 `0x34F99` 的取值改成 `[rbp-0x50]` 即可。
- `0xD90C0` 会同时把同一个颜色写进 `0xCEFAC/0xCEFB0/0xCEFB4/0xCEFBC/0xCEFC8`
  （metric type 3/4/5/7/10 = cclk/gpu/gclk/vram/pwr），像是把「GPU 压力色」
  同步给这几项。重建时 GPU 可能短暂套用显存色，但它自己的 cave 每秒会覆盖，
  本次未改动。
- cave 里找 `#` + `0x7F7F7F7F` 再写配置字符串那步永远不会命中（配置里没有这种
  哨兵），是死代码，不影响显示。

## 相关地址速查
| 项 | 地址 |
| --- | --- |
| 显存文字块 | `_start` 0x34F4D 起，格式串 `0xD97D0 "%.1fG/2.3G"` |
| 显存文字计算 | `0x34F99` `mov eax,[rbp-0x1C0]`；`0x34FA3` `sub eax,[rbp-0x50]` |
| 显存 hook | `0x35039` → cave `0xD90C0` |
| 值标签创建 hook | `0x3643E` → cave `0xD9660` → `0x3644A` call create_hud_label |
| 颜色 dword 表 | `0xD8620`：0=`18F218FF` 绿、1=`E6D200FF` 黄、2=`FF0000FF` 红 |
| 颜色 float 表 | `0xD8470`（3 组 RGBA，与上表同色） |
| 兜底绿色 | `0xD86A0`；风扇蓝 `0xD86C0`；1/255 `0xD8630` |
| 运行时颜色槽 | `0xCEFA0 + i*4`（bss 末尾外的 0x60 字节空洞） |
| 配置项颜色串 | `g_config+0x71 + 0x1C*type`（8 字节 `#RRGGBB`） |
| metric type | 0 fps,1 cpu,2 load,3 cclk,4 gpu,5 gclk,6 ram,7 vram,8 ssd,9 fan,10 pwr,11 ip |

## 假值测试方法（可复用）
- 强制数值：`0x34F99` 处 `8B8540FEFFFF` → `B8 imm32 90`（mov eax,imm; nop）
- 同时把 `0x34FA3` 的 `2B45B0`（sub eax,[rbp-0x50]）→ `909090`
- 换算常量不是 0.001，是 **1/1024**（`0x64310` = 0.0009765625）；
  imm=2150 → `2.1G/2.3G`

---

# v4.15：默认配置 + 配置文件生成（2026-11-30）

## OverlayConfig 字段（已验证：/api/reset 产出的 JSON 与在用配置逐字节一致）
| 偏移 | 字段 |
| --- | --- |
| +0x00 | enabled (u8) |
| +0x04 / +0x08 | pos_v / pos_h (int) |
| +0x0C / +0x10 | offset_x / offset_y (float) |
| +0x14 | font_size (int) |
| +0x18 | bar_height (float) |
| +0x1C | bg_visible (u8) |
| +0x1D | bg_color (8 字节 `#RRGGBB\0`) |
| +0x34 | bg_opacity (float) |
| +0x38 | port (int, 默认 8585) |
| +0x40 | order[12] (int) |
| +0x70 + 0x1C*i | 指标项：+0 enabled、+1 颜色串(8B)、+0x0C/+0x10/+0x14 RGB float |

（bar_width 不在结构体里，网页存在 localStorage，接口里的 820 是另一处默认值。）

## 补丁做法（build_v1021.py，产物 PS5加加_v4.15.elf）
- 复用**无调用者**的 `CreateLabel`(0x0BD0~0x1090) 放新代码：
  * `0x0BD0 my_defaults`：`call config_set_defaults` 后覆盖上面字段
    → 两个调用点 `0x37B9A`（启动加载）、`0x3ABBF`（/api/reset）改成调它
  * `0x0E80 save_alt`：先 `config_save`(原路径)，再 `config_save(&g_config,
    "/user/data/overlay/config.ini")`；`config_load` 找不到文件时的那次
    `config_save`(`0x37D05`) 改成调它
- 网页标题版本串在 0xD1408（4.14→4.15，5 字节等长替换）。
- 注意：这一版里 `call` 有的带 `67` 前缀（`67 e8 ...`），打补丁要按 6 字节算。

## 验证
- 注入后 `POST /api/reset` → `GET /api/config` 与作者在用配置完全一致
  （字体 14、条高 24、居中、偏移 0、#000000/0.70、12 项颜色 #878787、
  cclk/gclk/pwr 关闭），说明偏移全部正确。

## 已知限制
- 如果某固件连 `/user/data` 都不可写，仍然生成不了文件；但此时 HUD 会直接用
  上面的默认值，观感与作者一致。
