# -*- coding: utf-8 -*-
"""渲染 PS5加加 HUD 预览图（用于 README）。

按真实 HUD 的参数画：
- 1920x1080 基准，条宽 820、条高 24、字号 14（渲染时按 2x 便于阅读）
- 背景 rgba(0,0,0,0.70)，名字纯白，数值按档位色
- 指标顺序与默认配置一致，只画启用的项
"""
from PIL import Image, ImageDraw, ImageFont

BG = r'C:\Users\Administrator\Documents\deepseek-harness\default-workspace\bg_preview.jpg'
OUT_FULL = r'C:\Users\Administrator\Desktop\github\PS5加加\docs\preview.png'
OUT_DETAIL = r'C:\Users\Administrator\Desktop\github\PS5加加\docs\preview-detail.png'

FONT_BOLD = r'C:\Windows\Fonts\msyhbd.ttc'

OK, WARN, BAD = (24, 242, 24), (230, 210, 0), (255, 0, 0)
HZ, FAN, WHITE = (51, 224, 255), (0, 145, 255), (255, 255, 255)

# (名字, 数值, 颜色)
ITEMS = [
    ('FPS', '62', OK),
    ('CPU', '58°C', OK),
    ('负载', '46%', OK),
    ('GPU', '74°C', WARN),
    ('内存', '11.2G/16G', WARN),
    ('显存', '2.1G/2.3G', BAD),
    ('固态', '52°C', OK),
    ('风扇', '62%', FAN),
    ('时间', '18:23:45', WHITE),
]

SCALE = 2          # 相对 1920x1080 基准放大 2 倍画
W, H = 1920 * SCALE, 1080 * SCALE
BAR_W = 820 * SCALE
BAR_H = 24 * SCALE
FONT_SZ = 14 * SCALE
GAP = round(5 * SCALE)
ITEM_GAP = round(12.6 * SCALE)   # 0.9em @14px


def build():
    bg = Image.open(BG).convert('RGB').resize((W, H), Image.LANCZOS)
    # 顶部压一点暗，让 HUD 更清楚（模拟真实桌面会有的暗角）
    shade = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shade)
    for i in range(H // 3):
        a = int(70 * (1 - i / (H / 3)))
        sd.line([(0, i), (W, i)], fill=(0, 0, 0, a))
    bg = Image.alpha_composite(bg.convert('RGBA'), shade)

    font = ImageFont.truetype(FONT_BOLD, FONT_SZ)

    # 先量自然宽度
    probe = ImageDraw.Draw(Image.new('RGBA', (10, 10)))
    widths = []
    for name, val, _ in ITEMS:
        nw = probe.textlength(name, font=font)
        vw = probe.textlength(val, font=font)
        widths.append(nw + GAP + vw)
    nat = sum(widths) + ITEM_GAP * (len(ITEMS) - 1)

    fsz = FONT_SZ
    if nat > BAR_W - 16 * SCALE:
        fsz = int(FONT_SZ * (BAR_W - 16 * SCALE) / nat * 0.97)
        font = ImageFont.truetype(FONT_BOLD, fsz)
        widths = []
        for name, val, _ in ITEMS:
            widths.append(probe.textlength(name, font=font) + GAP + probe.textlength(val, font=font))
        nat = sum(widths) + ITEM_GAP * (len(ITEMS) - 1)

    layer = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)

    x0 = (W - BAR_W) // 2
    d.rectangle([x0, 0, x0 + BAR_W - 1, BAR_H - 1], fill=(0, 0, 0, 178))

    x = x0 + (BAR_W - nat) // 2
    for (name, val, color), wdt in zip(ITEMS, widths):
        ty = (BAR_H - fsz) // 2 - round(fsz * 0.12)
        d.text((x, ty), name, font=font, fill=WHITE + (255,))
        vx = x + probe.textlength(name, font=font) + GAP
        d.text((vx, ty), val, font=font, fill=color + (255,))
        x += wdt + ITEM_GAP

    out = Image.alpha_composite(bg, layer).convert('RGB')
    out.save(OUT_FULL, 'PNG')

    # 细节图：截条带再放大
    crop = out.crop((x0 - 8 * SCALE, 0, x0 + BAR_W + 8 * SCALE, BAR_H + 8 * SCALE))
    crop = crop.resize((crop.width * 2, crop.height * 2), Image.LANCZOS)
    crop.save(OUT_DETAIL, 'PNG')
    print('ok', OUT_FULL, out.size, 'font', fsz)


if __name__ == '__main__':
    import os
    os.makedirs(os.path.dirname(OUT_FULL), exist_ok=True)
    build()
