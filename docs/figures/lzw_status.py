"""生成组会第 1 页用的「LZW 压缩模块交付状态」图。

用途：替掉原来那张文件资源管理器截图（只能说明"目录里有这些文件"）。
这张图要一眼回答三个问题：做了什么、交接到哪一步了、还剩什么。

布局对应幻灯片里原图片的位置（约 7.17 x 3.35 英寸，宽高比 2.14:1），
所以直接按 1600x747 出图，放回原位不会变形。

运行：
    python docs/figures/lzw_status.py
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

S = 2  # 超采样倍数
W, H = 1600, 747
FONT = "C:/Windows/Fonts/msyh.ttc"
FONT_BOLD = "C:/Windows/Fonts/msyhbd.ttc"
OUT = Path(__file__).with_name("lzw_status.png")

C_TEXT = "#17212B"
C_MUTED = "#61707F"
C_DONE = "#2F8F4E"
C_DONE_FILL = "#E9F5EC"
C_PENDING = "#B26A00"
C_PENDING_FILL = "#FFF6E8"
C_PENDING_LINE = "#D8A24A"
C_CONNECTOR = "#C3CFDC"
C_RULE = "#E3EAF2"
C_CARD_BORDER = "#D6DFE9"
C_CHIP_FILL = "#F3F7FB"
C_CHIP_BORDER = "#DCE6F0"

STEPS = [
    ("代码整理", "精简冗余实现"),
    ("删 Python 版", "只保留 C 实现"),
    ("报告同步", "随代码同步更新"),
    ("完成交接", "已与本部同学对接"),
    ("待需求反馈", "后续按需调整"),
]
DONE_COUNT = 4


def p(value: float) -> int:
    return int(round(value * S))


def font(size: float, bold: bool = False) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(FONT_BOLD if bold else FONT, p(size))


def dashed_line(draw: ImageDraw.ImageDraw, x1: float, x2: float, y: float, fill: str, width: int, dash: int = 14, gap: int = 11) -> None:
    x = x1
    while x < x2:
        draw.line([(p(x), p(y)), (p(min(x + dash, x2)), p(y))], fill=fill, width=p(width))
        x += dash + gap


def dashed_ring(draw: ImageDraw.ImageDraw, cx: float, cy: float, r: float, fill: str, width: int) -> None:
    for angle in range(0, 360, 24):
        draw.arc(
            [p(cx - r), p(cy - r), p(cx + r), p(cy + r)],
            start=angle,
            end=angle + 14,
            fill=fill,
            width=p(width),
        )


def check(draw: ImageDraw.ImageDraw, cx: float, cy: float, size: float, color: str, width: int) -> None:
    points = [
        (p(cx - size * 0.55), p(cy + size * 0.05)),
        (p(cx - size * 0.10), p(cy + size * 0.45)),
        (p(cx + size * 0.60), p(cy - size * 0.45)),
    ]
    draw.line(points, fill=color, width=p(width), joint="curve")


def main() -> None:
    img = Image.new("RGBA", (p(W), p(H)), (0, 0, 0, 0))

    # 卡片阴影
    shadow = Image.new("RGBA", (p(W), p(H)), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    sd.rounded_rectangle(
        [p(32), p(36), p(W - 32), p(H - 18)],
        radius=p(40),
        fill=(15, 23, 42, 30),
    )
    shadow = shadow.filter(ImageFilter.GaussianBlur(p(14)))
    img.alpha_composite(shadow)

    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle(
        [p(28), p(24), p(W - 28), p(H - 22)],
        radius=p(40),
        fill=(255, 255, 255, 252),
        outline=C_CARD_BORDER,
        width=p(2),
    )

    # 标题
    draw.text((p(86), p(92)), "LZW 压缩模块 · 交付状态", font=font(60, True), fill=C_TEXT, anchor="lm")

    # 右上角图例
    legend = [("已完成", C_DONE, C_DONE_FILL, False), ("待反馈", C_PENDING, C_PENDING_FILL, True)]
    x = 1128
    for label, color, fill, dashed in legend:
        if dashed:
            dashed_ring(draw, x, 92, 13, C_PENDING_LINE, 3)
        else:
            draw.ellipse([p(x - 13), p(79), p(x + 13), p(105)], fill=fill, outline=color, width=p(3))
            check(draw, x, 92, 12, color, 4)
        draw.text((p(x + 23), p(93)), label, font=font(26), fill=C_MUTED, anchor="lm")
        x += 190

    draw.line([(p(86), p(152)), (p(W - 86), p(152))], fill=C_RULE, width=p(2))

    # 时间线
    centers = [190, 495, 800, 1105, 1410]
    cy = 318
    r = 42

    for i in range(len(centers) - 1):
        start = centers[i] + r + 14
        end = centers[i + 1] - r - 14
        pending_segment = i >= DONE_COUNT - 1
        color = C_PENDING_LINE if pending_segment else C_CONNECTOR
        if pending_segment:
            dashed_line(draw, start, end - 16, cy, color, 4)
        else:
            draw.line([(p(start), p(cy)), (p(end - 16), p(cy))], fill=color, width=p(4))
        draw.polygon(
            [(p(end), p(cy)), (p(end - 16), p(cy - 10)), (p(end - 16), p(cy + 10))],
            fill=color,
        )

    for index, (label, sub) in enumerate(STEPS):
        cx = centers[index]
        if index < DONE_COUNT:
            draw.ellipse(
                [p(cx - r), p(cy - r), p(cx + r), p(cy + r)],
                fill=C_DONE_FILL,
                outline=C_DONE,
                width=p(4),
            )
            check(draw, cx, cy, 30, C_DONE, 8)
        else:
            draw.ellipse(
                [p(cx - r), p(cy - r), p(cx + r), p(cy + r)],
                fill=C_PENDING_FILL,
            )
            dashed_ring(draw, cx, cy, r - 2, C_PENDING_LINE, 4)
            draw.text((p(cx), p(cy - 1)), "待", font=font(34, True), fill=C_PENDING, anchor="mm")

        draw.text((p(cx), p(404)), label, font=font(40, True), fill=C_TEXT, anchor="mm")
        draw.text((p(cx), p(460)), sub, font=font(27), fill=C_MUTED, anchor="mm")

    # 交付物
    draw.line([(p(86), p(566)), (p(W - 86), p(566))], fill=C_RULE, width=p(2))
    draw.text((p(86), p(636)), "交付物", font=font(30, True), fill=C_TEXT, anchor="lm")
    x = 86 + 104 + 28
    for chip in ("C 源码", "README", "报告", "自测日志"):
        chip_font = font(26)
        text_w = draw.textlength(chip, font=chip_font) / S
        box_w = text_w + 52
        draw.rounded_rectangle(
            [p(x), p(606), p(x + box_w), p(666)],
            radius=p(30),
            fill=C_CHIP_FILL,
            outline=C_CHIP_BORDER,
            width=p(2),
        )
        draw.text((p(x + box_w / 2), p(637)), chip, font=chip_font, fill="#3C4A59", anchor="mm")
        x += box_w + 16

    img.resize((W, H), Image.LANCZOS).save(OUT, "PNG")
    print(f"saved {OUT} ({W}x{H})")


if __name__ == "__main__":
    main()
