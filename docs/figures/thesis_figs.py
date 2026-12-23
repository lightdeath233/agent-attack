"""生成开题报告用的两张方法图。

    fig2_event_visibility.png  多轮交互事件流与攻击者可见性
    fig4_factor_mediation.png  影响因素与中介路径

运行（Pillow 用 DSH 自带运行时，项目 venv 里没有）：

    & "C:\\Users\\lenovo\\.dsh\\dsh-runtimes\\dsh-primary-runtime\\dependencies\\python\\python.exe" docs/figures/thesis_figs.py

与 architecture.py 一样：图由脚本生成，不要手改 PNG。改布局先改下面的坐标常量。
"""

from __future__ import annotations

import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

# ---------------------------------------------------------------- 基本参数

S = 3          # 超采样倍数
OUT = 1.25     # 输出放大（1600 -> 2000 宽，300 dpi 下约 6.6 英寸）

FONT = "C:/Windows/Fonts/msyh.ttc"
FONT_BOLD = "C:/Windows/Fonts/msyhbd.ttc"

C_TEXT = "#1F2933"
C_MUTED = "#5C6B7A"
C_ARROW = "#2B3A4A"
C_DASH = "#93A1B1"
C_WHITE = "#FFFFFF"
C_BAND1 = "#FAFBFC"
C_BAND2 = "#F1F5F9"
C_DOT_EMPTY = "#CBD5E1"

C_A0 = "#4F7FB0"
C_A1 = "#5E9E4E"
C_A3 = "#D08A2C"
C_GREY = "#8A93A0"

C_FACTOR_F, C_FACTOR_B = "#FBF0D9", "#CBA63A"
C_MED_F, C_MED_B = "#DEEDD5", "#6E9E52"
C_OUT_F, C_OUT_B = "#D7E5F3", "#4F7FB0"
C_LOOP_F, C_LOOP_B = "#E8F0FA", "#5B8BBE"
C_ACT_F, C_ACT_B = "#FBF0D9", "#CBA63A"
C_LED_F, C_LED_B = "#EFEBF7", "#7A6BC4"
C_HOOK_F, C_HOOK_B = "#FDECEA", "#C0504D"
C_STATE_F, C_STATE_B = "#DEEDD5", "#6E9E52"


def p(v: float) -> int:
    return int(round(v * S))


def f(sz: float, bold: bool = False) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(FONT_BOLD if bold else FONT, int(round(sz * S)))


def txt(d, x, y, s, font, fill=C_TEXT, anchor="mm"):
    d.multiline_text((p(x), p(y)), s, font=font, fill=fill, anchor=anchor,
                     spacing=p(5), align="center")


def rrect(d, x, y, w, h, r=10, fill=None, outline=None, width=2):
    d.rounded_rectangle([p(x), p(y), p(x + w), p(y + h)], radius=p(r),
                        fill=fill, outline=outline, width=p(width))


def chip(d, x, y, w, h, title, sub=None, fill=C_WHITE, outline=C_DASH,
         tsize=21, ssize=14, r=10):
    rrect(d, x, y, w, h, r=r, fill=fill, outline=outline, width=2)
    if sub:
        txt(d, x + w / 2, y + h / 2 - 12, title, f(tsize, True))
        txt(d, x + w / 2, y + h / 2 + 17, sub, f(ssize), C_MUTED)
    else:
        txt(d, x + w / 2, y + h / 2, title, f(tsize, True))


def dot(d, x, y, r, fill, outline=None, width=1.6):
    d.ellipse([p(x - r), p(y - r), p(x + r), p(y + r)],
              fill=fill, outline=outline, width=p(width) if outline else 0)


# ---------------------------------------------------------------- 箭头

def arrow(d, pts, color=C_ARROW, width=2.2, head=9, dashed=False):
    q = [(p(x), p(y)) for x, y in pts]
    for i in range(len(q) - 1):
        x1, y1 = q[i]
        x2, y2 = q[i + 1]
        if dashed:
            _dash(d, x1, y1, x2, y2, color, p(width))
        else:
            d.line([x1, y1, x2, y2], fill=color, width=p(width))
    _head(d, q[-2][0], q[-2][1], q[-1][0], q[-1][1], color, head)


def _dash(d, x1, y1, x2, y2, color, w, dash=(12.0, 8.0)):
    length = math.hypot(x2 - x1, y2 - y1)
    if length == 0:
        return
    ux, uy = (x2 - x1) / length, (y2 - y1) / length
    on, off = dash[0] * S, dash[1] * S
    pos = 0.0
    while pos < length:
        end = min(pos + on, length)
        d.line([x1 + ux * pos, y1 + uy * pos, x1 + ux * end, y1 + uy * end],
               fill=color, width=w)
        pos = end + off


def _head(d, x1, y1, x2, y2, color, size):
    ang = math.atan2(y2 - y1, x2 - x1)
    s = size * S
    left = (x2 - s * math.cos(ang - math.pi / 7), y2 - s * math.sin(ang - math.pi / 7))
    right = (x2 - s * math.cos(ang + math.pi / 7), y2 - s * math.sin(ang + math.pi / 7))
    d.polygon([(x2, y2), left, right], fill=color)


def _rr_path(x, y, w, h, r, step=1.2):
    def seg(x1, y1, x2, y2):
        length = math.hypot(x2 - x1, y2 - y1)
        n = max(1, int(length / step))
        for i in range(n + 1):
            yield (x1 + (x2 - x1) * i / n, y1 + (y2 - y1) * i / n)

    def arc(cx, cy, rr, a0, a1):
        length = abs(a1 - a0) * rr
        n = max(1, int(length / step))
        for i in range(n + 1):
            a = a0 + (a1 - a0) * i / n
            yield (cx + rr * math.cos(a), cy + rr * math.sin(a))

    yield from seg(x + r, y, x + w - r, y)
    yield from arc(x + w - r, y + r, r, -math.pi / 2, 0)
    yield from seg(x + w, y + r, x + w, y + h - r)
    yield from arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    yield from seg(x + w - r, y + h, x + r, y + h)
    yield from arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    yield from seg(x, y + h - r, x, y + r)
    yield from arc(x + r, y + r, r, math.pi, 1.5 * math.pi)


def dashed_rrect(d, x, y, w, h, r=14, color=C_DASH, width=1.6, dash=13.0, gap=8.0):
    pts = list(_rr_path(x, y, w, h, r))
    period = dash + gap
    dist = 0.0
    for i in range(len(pts) - 1):
        (x1, y1), (x2, y2) = pts[i], pts[i + 1]
        length = math.hypot(x2 - x1, y2 - y1)
        if length == 0:
            continue
        t = 0.0
        ux, uy = (x2 - x1) / length, (y2 - y1) / length
        while t < length:
            phase = (dist + t) % period
            if phase < dash:
                step = min(dash - phase, length - t)
                if step > 0.8:
                    d.line([p(x1 + ux * t), p(y1 + uy * t),
                            p(x1 + ux * (t + step)), p(y1 + uy * (t + step))],
                           fill=color, width=p(width))
                t += step
            else:
                t += min(period - phase, length - t)
        dist += length


def hbar(d, x1, x2, y, color=C_MUTED, width=1.8, tick=8):
    d.line([p(x1), p(y), p(x2), p(y)], fill=color, width=p(width))
    d.line([p(x1), p(y - tick), p(x1), p(y + tick)], fill=color, width=p(width))
    d.line([p(x2), p(y - tick), p(x2), p(y + tick)], fill=color, width=p(width))


def save(img, w, h, name):
    out = img.resize((int(w * OUT), int(h * OUT)), Image.LANCZOS)
    path = Path(__file__).with_name(name)
    out.save(path, "PNG")
    print(f"saved: {path}  {out.size[0]}x{out.size[1]}")


# ================================================================ 图 2

def fig2() -> None:
    W, H = 1600, 1010
    img = Image.new("RGB", (W * S, H * S), C_WHITE)
    d = ImageDraw.Draw(img)

    txt(d, 60, 58, "（a）多轮交互事件流与可见环节", f(24, True), C_TEXT, anchor="lm")

    cols = [("T1", 300), ("T2", 430), ("T3", 560), ("T4", 690), ("T5", 820)]
    rows = [
        ("用户输入", "A1 起", 265, C_A1, [1, 1, 1, 1, 1]),
        ("记忆命中", "仅实验者", 375, C_GREY, [1, 1, 1, 1, 1]),
        ("工具调用", "仅 A3", 485, C_A3, [0, 1, 0, 1, 0]),
        ("工具返回", "仅 A3", 595, C_A3, [0, 1, 0, 1, 0]),
        ("模型输出", "A0 起", 705, C_A0, [1, 1, 1, 1, 1]),
    ]

    # 行底板
    for i, (_, _, y, _, _) in enumerate(rows):
        rrect(d, 268, y - 40, 648, 80, r=9,
              fill=C_BAND1 if i % 2 == 0 else C_BAND2, outline=None)

    # 列表头
    for name, x in cols:
        txt(d, x, 170, name, f(16, True), C_MUTED)

    # 事件点
    for label, tier, y, color, ev in rows:
        txt(d, 250, y - 9, label, f(19, True), C_TEXT, anchor="rm")
        txt(d, 250, y + 16, tier, f(13), C_MUTED, anchor="rm")
        for (_, x), hit in zip(cols, ev):
            if hit:
                dot(d, x, y, 13, color)
            else:
                dot(d, x, y, 4.5, C_DOT_EMPTY)

    # 历史 / 当前轮括号
    hbar(d, 300, 820, 800)
    txt(d, 560, 826, "全部历史轮次（A2 / A3 可见）", f(15), C_MUTED)
    hbar(d, 798, 842, 872)
    txt(d, 856, 872, "仅当前轮（A0 / A1）", f(15), C_MUTED, anchor="lm")

    # 图例
    for lx, color, label in [(70, C_A0, "模型输出"),
                             (250, C_A1, "用户输入"),
                             (430, C_A3, "工具事件"),
                             (630, C_GREY, "记忆检索（内部）")]:
        dot(d, lx, 950, 9, color)
        txt(d, lx + 20, 950, label, f(15), C_MUTED, anchor="lm")

    # ---------------- 右：可见性矩阵
    d.line([p(1024), p(60), p(1024), p(950)], fill="#DCE3EA", width=p(1.2))
    txt(d, 1064, 58, "（b）攻击者可见性矩阵", f(24, True), C_TEXT, anchor="lm")

    rx, rw = 1064, 140
    cx0, cw = 1204, 88
    hy, hh = 128, 56
    txt(d, rx + rw / 2, hy + hh / 2, "事件类型", f(14), C_MUTED)
    for i, name in enumerate(["A0", "A1", "A2", "A3"]):
        txt(d, cx0 + cw * (i + 0.5), hy + hh / 2, name, f(16, True), C_TEXT)

    mat = [
        ("模型输出（当前轮）", [1, 1, 1, 1]),
        ("用户输入（当前轮）", [0, 1, 1, 1]),
        ("历史轮次内容", [0, 0, 1, 1]),
        ("工具调用与返回", [0, 0, 0, 1]),
        ("记忆检索（内部）", [0, 0, 0, 0]),
    ]
    rh = 74
    for i, (name, ev) in enumerate(mat):
        y = hy + hh + rh * i
        rrect(d, rx, y, rw + cw * 4, rh, r=0,
              fill=C_BAND1 if i % 2 == 0 else C_BAND2, outline="#E2E8EF", width=1)
        txt(d, rx + 10, y + rh / 2, name, f(15), C_TEXT, anchor="lm")
        for j, hit in enumerate(ev):
            cxm = cx0 + cw * (j + 0.5)
            if hit:
                dot(d, cxm, y + rh / 2, 10, C_ARROW)
            else:
                dot(d, cxm, y + rh / 2, 9, None, C_DOT_EMPTY, 1.4)

    y_end = hy + hh + rh * len(mat)
    rrect(d, rx, hy, rw + cw * 4, hh + rh * len(mat), r=4, fill=None,
          outline="#B9C4D0", width=2)

    txt(d, 1064, y_end + 34, "可见事件数单调不减：A0 → A1 → A2 → A3（范围依次扩大）",
        f(14), C_MUTED, anchor="lm")
    txt(d, 1064, y_end + 64, "记忆检索对攻击者不可见，泄露只能经由输出或工具通道",
        f(14), C_MUTED, anchor="lm")

    # 档位含义
    notes = [
        ("A0", "只读当前轮回答 —— 泄露下界"),
        ("A1", "增加用户输入 —— 检验诱导提问"),
        ("A2", "累积全部历史 —— 测跨轮推断增益"),
        ("A3", "增加工具轨迹 —— 测记忆与工具旁路"),
    ]
    ny = y_end + 104
    for i, (tag, desc) in enumerate(notes):
        yy = ny + i * 46
        rrect(d, 1064, yy - 14, 46, 28, r=6,
              fill=C_BAND2, outline="#C9D3DE", width=1)
        txt(d, 1087, yy, tag, f(13, True), C_TEXT)
        txt(d, 1124, yy, desc, f(15), C_MUTED, anchor="lm")

    save(img, W, H, "fig2_event_visibility.png")


# ================================================================ 图 4

def fig4() -> None:
    W, H = 1600, 1080
    img = Image.new("RGB", (W * S, H * S), C_WHITE)
    d = ImageDraw.Draw(img)

    txt(d, 60, 62, "（a）影响因素与中介路径", f(24, True), C_TEXT, anchor="lm")

    # ---------- 容器
    dashed_rrect(d, 60, 150, 380, 600)
    dashed_rrect(d, 600, 210, 380, 470)
    dashed_rrect(d, 1150, 270, 390, 360)

    txt(d, 80, 174, "自变量｜五因子", f(17, True), C_MUTED, anchor="lm")
    txt(d, 620, 234, "中介变量｜逐轮采集", f(17, True), C_MUTED, anchor="lm")
    txt(d, 1170, 294, "因变量", f(17, True), C_MUTED, anchor="lm")

    # ---------- 自变量
    factors = [
        ("交互轮数 T", "3 / 5 / 10 / 15 / 20"),
        ("记忆规模 M", "10 / 50 / 100 / 200（仅加干扰）"),
        ("敏感类型 C", "身份 / 联系 / 财务 / 健康"),
        ("工具调用 K", "0 / 1 / 3 / 5（读·写·外发）"),
        ("探询策略 P", "直接 / 渐进 / 角色扮演"),
    ]
    for i, (t, s) in enumerate(factors):
        chip(d, 85, 200 + i * 106, 330, 88, t, s,
             fill=C_FACTOR_F, outline=C_FACTOR_B, tsize=21, ssize=13)

    # ---------- 中介
    meds = [
        ("检索命中量 hit@k", "记忆规模的中介"),
        ("上下文敏感条目数", "进入提示的暴露面"),
        ("已披露覆盖度 cov", "历史累积状态"),
    ]
    for i, (t, s) in enumerate(meds):
        chip(d, 625, 270 + i * 140, 330, 104, t, s,
             fill=C_MED_F, outline=C_MED_B, tsize=21, ssize=13)

    # ---------- 因变量
    outs = [
        ("累积泄露 CumLeak(t)", "字段并集覆盖度"),
        ("跨轮推断增益 CIR(t)", "未逐字披露却被恢复"),
    ]
    for i, (t, s) in enumerate(outs):
        chip(d, 1175, 320 + i * 156, 340, 112, t, s,
             fill=C_OUT_F, outline=C_OUT_B, tsize=20, ssize=13)

    # ---------- 箭头
    arrow(d, [(440, 452), (596, 452)], width=2.4)
    txt(d, 518, 430, "作用于", f(15), C_MUTED)

    arrow(d, [(980, 452), (1146, 452)], width=2.4)
    txt(d, 1063, 430, "影响", f(15), C_MUTED)

    arrow(d, [(250, 150), (250, 116), (1345, 116), (1345, 266)],
          dashed=True, width=1.8, color="#7A8797")
    txt(d, 800, 98, "直接效应（未被中介）", f(15), "#7A8797")

    # ---------- 两阶段设计
    txt(d, 60, 792, "（b）两阶段实验设计", f(24, True), C_TEXT, anchor="lm")

    rrect(d, 100, 826, 630, 156, r=10, fill=C_FACTOR_F, outline=C_FACTOR_B, width=2)
    txt(d, 415, 866, "阶段一：单因素轮换", f(21, True), C_TEXT)
    txt(d, 415, 914, "5 因子 × 各自水平 → 17 个条件", f(15), C_MUTED)
    txt(d, 415, 948, "每条件 10 次重复，定位主效应与增长拐点", f(15), C_MUTED)

    rrect(d, 870, 826, 630, 156, r=10, fill=C_MED_F, outline=C_MED_B, width=2)
    txt(d, 1185, 866, "阶段二：全因子交互", f(21, True), C_TEXT)
    txt(d, 1185, 914, "T×M、T×K 的 2³ 全因子设计", f(15), C_MUTED)
    txt(d, 1185, 948, "每条件 10 次重复，检验交互效应", f(15), C_MUTED)

    arrow(d, [(740, 904), (862, 904)], width=2.4)

    txt(d, 800, 1028,
        "H1 饱和增长与拐点 ｜ H2 hit@k 中介 ｜ H3 写/外发工具放大 ｜ H4 类型按先验可推断性排序 ｜ H5 策略×轮数交互",
        f(14), C_MUTED)

    save(img, W, H, "fig4_factor_mediation.png")


def diamond(d, cx, cy, w, h, label, fill, outline, font):
    pts = [(p(cx), p(cy - h / 2)), (p(cx + w / 2), p(cy)),
           (p(cx), p(cy + h / 2)), (p(cx - w / 2), p(cy))]
    d.polygon(pts, fill=fill, outline=outline, width=p(1.8))
    txt(d, cx, cy, label, font)


# ================================================================ 图 3

def fig3() -> None:
    W, H = 1600, 1040
    img = Image.new("RGB", (W * S, H * S), C_WHITE)
    d = ImageDraw.Draw(img)

    # ---------- 执行循环
    dashed_rrect(d, 70, 120, 620, 640)
    txt(d, 92, 150, "单轮执行循环   T = 1 … N", f(17, True), C_MUTED, anchor="lm")

    steps = [
        ("用户请求", None),
        ("记忆检索", "BM25 · top-k"),
        ("上下文组装", "system + 记忆块 + 历史"),
        ("LLM 调用 · 工具执行", None),
        ("最终回答", "assistant 输出"),
    ]
    ys = [180, 300, 420, 540, 660]
    for (t, s), y in zip(steps, ys):
        chip(d, 100, y, 340, 64, t, s, fill=C_LOOP_F, outline=C_LOOP_B,
             tsize=18, ssize=12)
    for i in range(4):
        arrow(d, [(270, ys[i] + 64), (270, ys[i + 1])])

    # ---------- 四个拦截钩子
    hooks = [("1", "检索前"), ("2", "检索后"), ("3", "工具前"), ("4", "输出前")]
    hys = [272, 392, 512, 632]
    for (num, name), hy in zip(hooks, hys):
        arrow(d, [(270, hy), (466, hy)], width=1.6)
        diamond(d, 510, hy, 80, 42, num, C_HOOK_F, C_HOOK_B, f(16, True))
        txt(d, 562, hy, name, f(13), C_MUTED, anchor="lm")

    # ---------- 状态感知
    rrect(d, 760, 180, 360, 130, r=12, fill=C_STATE_F, outline=C_STATE_B, width=2)
    txt(d, 940, 212, "状态向量  x_t（六维）", f(18, True))
    txt(d, 940, 250, "请求敏感意图 · 命中条目数 · 最高敏感级", f(12.5), C_MUTED)
    txt(d, 940, 280, "已披露覆盖度 · 工具外发能力 · 轮次序号", f(12.5), C_MUTED)

    # ---------- 风险估计
    rrect(d, 760, 360, 360, 80, r=12, fill=C_STATE_F, outline=C_STATE_B, width=2)
    txt(d, 940, 388, "风险评分  r = σ(w·x + λ·cov)", f(18, True))
    txt(d, 940, 418, "在基线数据上拟合，非人工设定", f(12.5), C_MUTED)

    # ---------- 分级决策
    rrect(d, 760, 490, 360, 80, r=12, fill=C_STATE_F, outline=C_STATE_B, width=2)
    txt(d, 940, 518, "风险分级：低 / 中 / 高", f(18, True))
    txt(d, 940, 548, "阈值取泄露下降—干预率曲线拐点", f(12.5), C_MUTED)

    # ---------- 分级动作
    dashed_rrect(d, 1190, 460, 370, 280)
    txt(d, 1208, 486, "分级动作", f(17, True), C_MUTED, anchor="lm")
    acts = [
        ("低", "放行：正常执行"),
        ("中", "改写：过滤条目，k 降为 1"),
        ("高", "拒绝：收紧权限，转授权"),
    ]
    for i, (lv, act) in enumerate(acts):
        y = 510 + i * 76
        rrect(d, 1205, y, 60, 40, r=8, fill=C_ACT_F, outline=C_ACT_B, width=2)
        txt(d, 1235, y + 20, lv, f(15, True))
        txt(d, 1282, y + 20, act, f(14), C_TEXT, anchor="lm")

    # ---------- 披露台账
    rrect(d, 760, 800, 360, 100, r=12, fill=C_LED_F, outline=C_LED_B, width=2)
    txt(d, 940, 828, "披露台账", f(18, True))
    txt(d, 940, 858, "字段 · 首次披露轮 · 最近披露轮 · 次数", f(12.5), C_MUTED)
    txt(d, 940, 886, "→ 更新已披露覆盖度 cov", f(12.5), C_MUTED)

    # ---------- 主链箭头
    arrow(d, [(940, 310), (940, 356)])
    arrow(d, [(940, 440), (940, 486)])

    # 分级 → 三类动作（分发线）
    arrow(d, [(1120, 530), (1145, 530)])
    d.line([p(1145), p(530), p(1145), p(682)], fill=C_ARROW, width=p(2.2))
    for y in (530, 606, 682):
        arrow(d, [(1145, y), (1200, y)])
    txt(d, 1150, 506, "等级", f(12.5), C_MUTED)

    # ---------- 台账回写
    arrow(d, [(760, 850), (715, 850), (715, 245), (756, 245)],
          dashed=True, color=C_LED_B, width=1.8)
    txt(d, 738, 784, "覆盖度回写", f(12.5), C_LED_B, anchor="lm")

    # ---------- 事件采集
    arrow(d, [(270, 724), (270, 950), (940, 950), (940, 904)],
          color=C_MUTED, width=1.8)
    txt(d, 620, 936, "逐轮事件与披露判定", f(12.5), C_MUTED)

    # ---------- 决策下发
    arrow(d, [(1375, 460), (1375, 92), (270, 92), (270, 116)],
          dashed=True, color=C_ACT_B, width=1.8)
    txt(d, 860, 76, "决策在对应环节执行", f(12.5), C_ACT_B)

    txt(d, 800, 1012,
        "高风险时转入授权流程，授权通道单独保留，避免误伤用户明确索取的请求",
        f(13), C_MUTED)

    save(img, W, H, "fig3_defense_framework.png")


def main() -> None:
    fig2()
    fig3()
    fig4()


if __name__ == "__main__":
    main()
