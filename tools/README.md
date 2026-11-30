# tools —— 改二进制用的脚本

这一版没有上游 C++ 工程可用，所有修改都是**直接打二进制补丁**。这里的脚本就是干这个的，
也是 v4.15 能复现的唯一途径。

## 依赖

```
Python 3.12
pip install capstone keystone-engine pyelftools pillow
```

## 结构提示

`PS5加加_v1.0.20.elf` 不是一个普通 ELF：外层是个 loader（0x0~0x12b73），
**偏移 0x1ADF0 处还嵌着一个完整的插件 ELF**（段映射、符号表都在里面）。
本目录所有地址都是**内嵌 ELF 的 VA**，换算关系见 `inner_elf.py`：

| 区段 | 内嵌 VA | 文件偏移（外层） |
| --- | --- | --- |
| 代码 | 0x0 ~ 0x3E200 | 0x1EDF0 + VA |
| 只读数据 | 0x40000 ~ 0x70150 | 0x5EDF0 + VA |
| 数据/附加页 | 0xCF000 ~ 0xD9E90 | 0x78210 + (VA-0xCF000) |

## 脚本说明

| 文件 | 作用 |
| --- | --- |
| `inner_elf.py` | 解析内嵌 ELF：段映射、节、符号、字符串搜索、VA↔文件偏移 |
| `elfmap.py` | 外层 ELF 的最小解析（早期用的，保留） |
| `annotate.py` | 带符号名 / 字符串注解的反汇编（capstone），排查 HUD 逻辑的主力 |
| `xrefs.py` | 扫 `.text` 里的 RIP 相对引用和 call 目标，用来找「谁引用了这个字符串/函数」 |
| `relocs.py` | 解析 `.rela.dyn`，看 `call 0` 之类的导入调用到底是谁 |
| `config_probe.py` | 定位配置文件路径、config_load / save / defaults 的调用点 |
| `patch_vram_color.py` | 显存颜色档位修复（4 字节），单独可跑 |
| `build_v1021.py` | **v4.15 全量构建**：显存颜色 + 默认配置 + 配置文件备用路径 + 版本号 |
| `faketest_vram_red.py` | 假值测试：把显存固定成 2.1G，验证高占用变红 |
| `render_preview.py` | 渲染 README 用的 HUD 预览图（背景 + 透明条 + 三档颜色） |

## 用法

```bash
# 1) 把 build_v1021.py 里的 SRC 改成你的 v1.0.20 ELF 路径
# 2) 生成
python build_v1021.py
# 3) 直接推到主机（9021）
python build_v1021.py --inject
```

## 已知坑

- 部分 `call` 带 `67` 前缀（`67 e8 ...`），补丁要按 6 字节算，`patch_call()` 已处理。
- keystone 的立即数按**十六进制**解析，写 `cmp ecx, 10` 会变成 0x10，务必写 `0xa`。
- 显存数值换算常量是 **1/1024**（不是 0.001）。
- 配置结构体字段偏移、颜色槽、metric type 对照表都在 `docs/NOTES_vram_color.md`。
