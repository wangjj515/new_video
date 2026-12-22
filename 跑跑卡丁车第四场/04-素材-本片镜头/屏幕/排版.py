#!/usr/bin/env python3
"""第四场屏幕静帧。文字用 Pillow 排版，不交给图片模型写。"""

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parent
W, H = 1920, 1080
FONT_PATH = "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc"

# 剧本原文。书名号只出现在剧本写法里，画面上的标题不加书名号。
TITLE_GAME = "跑跑卡丁车"
MAP_MOON = "月光之城"
MAP_SECRET = "月光之城 秘密通道"
PLAYER_ID = "Mr.Right"
FIRST = "第一名：Self。"
SECOND = "第二名：Mr.Right。"
INVITE_NOW = "Self，加入我们车队吧。相信我，只有我知道你有多强。"
MSG_COME = "来一把？"
MSG_THESIS = "等一下，在写论文。"
MSG_AGAIN = "再来。"
MSG_TEAM = "我们准备组车队了。"
MSG_JOIN_Q = "你来不来？"
MSG_CLOSE = "差一点。"
MSG_KEEP = "继续练。"
MSG_JOIN = "Self，加入我们吧。"
TYPED = "我考虑一下。"
ORDER_TIME = "时间：3:00（凌晨）"
ORDER_ITEM = "订单：咖喱拌饭一份。"
ORDER_STATUS = "配送状态：即将送达。"
ORDER_LEFT = "剩余订单数量：0。"
CALLING = "电话正在呼叫。"
NO_ANSWER = "无人接听。"
BEST = "个人最佳成绩提升0.5秒。"
YEARS = "两年间"
FRIEND_OK = "好友添加成功。"
CHAT_PARTNER = "Mr.Right"


def font(size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(FONT_PATH, size)


def new(color: str) -> Image.Image:
    return Image.new("RGB", (W, H), color)


def save(im: Image.Image, name: str) -> None:
    path = OUT / name
    im.convert("RGB").save(path, "PNG")
    print(path.name, im.size)


def text_size(draw: ImageDraw.ImageDraw, text: str, fnt) -> tuple[int, int]:
    box = draw.textbbox((0, 0), text, font=fnt)
    return box[2] - box[0], box[3] - box[1]


def wrap(draw: ImageDraw.ImageDraw, text: str, fnt, max_w: int) -> list[str]:
    if text_size(draw, text, fnt)[0] <= max_w:
        return [text]
    lines: list[str] = []
    current = ""
    for ch in text:
        trial = current + ch
        if current and text_size(draw, trial, fnt)[0] > max_w:
            # 尽量在标点后断开，避免把句号单独留在下一行。
            break_at = -1
            for i, c in enumerate(current):
                if c in "，。？、：":
                    break_at = i
            if break_at >= 0 and break_at < len(current) - 1:
                lines.append(current[: break_at + 1])
                current = current[break_at + 1 :] + ch
            else:
                lines.append(current)
                current = ch
        else:
            current = trial
    if current:
        lines.append(current)
    return lines


def draw_center(draw, xy, text, fnt, fill):
    draw.text(xy, text, font=fnt, fill=fill, anchor="mm")


def rounded(draw, box, radius, fill, outline=None, width=1):
    draw.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)


def phone_status(draw, time_text: str, dark: bool = False) -> None:
    fill = "#F2F2F2" if dark else "#111111"
    muted = "#C8C8C8" if dark else "#333333"
    fnt = font(28)
    draw.text((48, 28), time_text, font=fnt, fill=fill)
    # 信号、Wi-Fi、电量只是界面装饰，不是剧本规定的字。
    x = 1760
    for i, h in enumerate((10, 16, 22, 28)):
        draw.rectangle((x + i * 12, 52 - h, x + i * 12 + 8, 52), fill=muted)
    draw.arc((1820, 26, 1856, 58), 200, 340, fill=muted, width=3)
    draw.rounded_rectangle((1870, 30, 1910, 52), 4, outline=muted, width=2)
    draw.rectangle((1910, 36, 1916, 46), fill=muted)
    draw.rounded_rectangle((1874, 34, 1902, 48), 2, fill=muted)


def wechat_header(draw, title: str) -> None:
    draw.rectangle((0, 0, W, 168), fill="#EDEDED")
    phone_status(draw, "21:16")
    draw.line((0, 168, W, 168), fill="#D0D0D0", width=2)
    # 返回箭头
    draw.polygon([(56, 118), (84, 96), (84, 140)], fill="#111111")
    draw_center(draw, (W // 2, 118), title, font(44), "#111111")
    draw.ellipse((1828, 104, 1844, 120), fill="#111111")
    draw.ellipse((1856, 104, 1872, 120), fill="#111111")
    draw.ellipse((1884, 104, 1900, 120), fill="#111111")


def wechat_input(draw, typed: str | None) -> None:
    top = 930
    draw.rectangle((0, top, W, H), fill="#F7F7F7")
    draw.line((0, top, W, top), fill="#D9D9D9", width=2)
    # 语音、输入框、表情、加号
    draw.ellipse((36, 962, 108, 1034), outline="#333333", width=3)
    draw.rounded_rectangle((132, 958, 1560, 1038), 12, fill="#FFFFFF", outline="#E2E2E2", width=2)
    draw.ellipse((1592, 962, 1664, 1034), outline="#333333", width=3)
    draw.ellipse((1700, 962, 1772, 1034), outline="#333333", width=3)
    draw.line((1736, 980, 1736, 1016), fill="#333333", width=3)
    draw.line((1718, 998, 1754, 998), fill="#333333", width=3)
    if typed:
        draw.text((160, 978), typed, font=font(40), fill="#111111")
        # 光标
        tw, _ = text_size(draw, typed, font(40))
        draw.rectangle((168 + tw, 976, 172 + tw, 1022), fill="#07C160")
        rounded(draw, (1796, 962, 1892, 1034), 10, "#07C160")
        draw_center(draw, (1844, 998), "发送", font(30), "#FFFFFF")
    else:
        # 空白输入框：里面没有任何字。
        draw.rectangle((160, 976, 164, 1022), fill="#07C160")


def avatar(draw, x, y, label: str, fill: str) -> None:
    draw.rounded_rectangle((x, y, x + 72, y + 72), 10, fill=fill)
    draw_center(draw, (x + 36, y + 36), label, font(28), "#FFFFFF")


def bubble_height(draw, text: str) -> int:
    fnt = font(36)
    lines = wrap(draw, text, fnt, 1280)
    return max(72, 46 * len(lines) + 28)


def bubble(draw, text: str, *, mine: bool, y: int) -> int:
    fnt = font(36)
    max_w = 1280
    lines = wrap(draw, text, fnt, max_w)
    line_h = 46
    pad_x, pad_y = 24, 16
    widths = [text_size(draw, line, fnt)[0] for line in lines]
    bw = max(widths) + pad_x * 2
    bh = max(72, line_h * len(lines) + pad_y * 2)
    if mine:
        avatar(draw, 1804, y, "S", "#3A7AFE")
        x1 = 1788 - bw
        rounded(draw, (x1, y, 1788, y + bh), 14, "#95EC69")
        tx = x1 + pad_x
        color = "#111111"
    else:
        avatar(draw, 40, y, "R", "#5B6B8C")
        x1 = 128
        rounded(draw, (x1, y, x1 + bw, y + bh), 14, "#FFFFFF")
        tx = x1 + pad_x
        color = "#111111"
    text_y = y + (bh - line_h * len(lines)) // 2 - 2
    for i, line in enumerate(lines):
        draw.text((tx, text_y + i * line_h), line, font=fnt, fill=color)
    return y + bh + 18


def wechat_chat(messages, typed: str | None, date_label: str | None, name: str) -> None:
    im = new("#EDEDED")
    draw = ImageDraw.Draw(im)
    wechat_header(draw, CHAT_PARTNER)
    y = 188
    if date_label:
        fnt = font(28)
        draw_center(draw, (W // 2, y + 16), date_label, fnt, "#888888")
        y += 52
    total = 0
    for _, text in messages:
        total += bubble_height(draw, text) + 18
    limit = 910
    if y + total > limit:
        y = max(176, limit - total)
    for side, text in messages:
        y = bubble(draw, text, mine=(side == "self"), y=y)
    wechat_input(draw, typed)
    save(im, name)


def wechat_list() -> None:
    im = new("#EDEDED")
    draw = ImageDraw.Draw(im)
    draw.rectangle((0, 0, W, 168), fill="#EDEDED")
    phone_status(draw, "21:16")
    draw.line((0, 168, W, 168), fill="#D0D0D0", width=2)
    draw_center(draw, (W // 2, 118), "微信", font(44), "#111111")
    # 一条会话：对象 Mr.Right，预览是五天前那条邀请。
    draw.rectangle((0, 168, W, 340), fill="#FFFFFF")
    avatar(draw, 48, 196, "R", "#5B6B8C")
    draw.text((164, 198), CHAT_PARTNER, font=font(40), fill="#111111")
    draw.text((164, 258), INVITE_NOW, font=font(30), fill="#888888")
    draw.text((1680, 206), "五天前", font=font(28), fill="#B0B0B0")
    draw.line((164, 340, W, 340), fill="#E6E6E6", width=2)
    # 底部栏
    draw.rectangle((0, 960, W, H), fill="#F7F7F7")
    draw.line((0, 960, W, 960), fill="#D9D9D9", width=2)
    labels = [("微信", True), ("通讯录", False), ("发现", False), ("我", False)]
    for i, (lab, on) in enumerate(labels):
        x = 240 + i * 480
        color = "#07C160" if on else "#666666"
        draw_center(draw, (x, 1020), lab, font(32), color)
    save(im, "镜头05_手机_微信_聊天列表_对象Mr.Right.png")


def results(second: bool, name: str) -> None:
    im = new("#0B1020")
    draw = ImageDraw.Draw(im)
    for i in range(H):
        shade = 11 + int(18 * i / H)
        draw.line((0, i, W, i), fill=(shade, shade + 6, shade + 22))
    draw.rectangle((0, 0, W, 12), fill="#F0C14A")
    draw_center(draw, (W // 2, 160), "比赛结算", font(64), "#F0C14A")
    draw_center(draw, (W // 2, 250), TITLE_GAME, font(36), "#C9D4F0")
    # 名次牌
    rounded(draw, (360, 360, 1560, 560), 24, "#1A2440", outline="#F0C14A", width=3)
    draw_center(draw, (W // 2, 460), FIRST, font(84), "#FFFFFF")
    if second:
        rounded(draw, (360, 600, 1560, 800), 24, "#1A2440", outline="#8FA0C8", width=3)
        draw_center(draw, (W // 2, 700), SECOND, font(84), "#E8EEFF")
        draw_center(draw, (W // 2, 920), MAP_MOON, font(36), "#9AABC8")
    else:
        draw_center(draw, (W // 2, 700), MAP_MOON, font(36), "#9AABC8")
    save(im, name)


def delivery() -> None:
    im = new("#F4F6F8")
    draw = ImageDraw.Draw(im)
    draw.rectangle((0, 0, W, 200), fill="#1F6F5B")
    phone_status(draw, "3:00", dark=True)
    draw_center(draw, (W // 2, 140), "外卖订单", font(48), "#FFFFFF")
    rows = [
        (ORDER_TIME, "#12352C"),
        (ORDER_ITEM, "#12352C"),
        (ORDER_STATUS, "#C45C12"),
        (ORDER_LEFT, "#12352C"),
    ]
    y = 260
    for text, color in rows:
        rounded(draw, (180, y, 1740, y + 150), 20, "#FFFFFF")
        draw.text((240, y + 48), text, font=font(56), fill=color)
        y += 180
    save(im, "镜头12_手机_外卖订单_3点咖喱拌饭即将送达剩余0.png")


def phone_call(status: str, name: str, ended: bool) -> None:
    im = new("#101418")
    draw = ImageDraw.Draw(im)
    phone_status(draw, "3:04", dark=True)
    draw.ellipse((810, 220, 1110, 520), fill="#2A3340")
    draw_center(draw, (960, 370), "顾客", font(48), "#D5DDE8")
    draw_center(draw, (W // 2, 600), status, font(72), "#FFFFFF")
    if ended:
        draw_center(draw, (W // 2, 700), "呼叫结束", font(36), "#9AA6B5")
        rounded(draw, (860, 860, 1060, 980), 60, "#C0392B")
        draw_center(draw, (960, 920), "关闭", font(36), "#FFFFFF")
    else:
        draw_center(draw, (W // 2, 700), "正在等待对方接听", font(36), "#9AA6B5")
        rounded(draw, (860, 860, 1060, 980), 60, "#C0392B")
        draw_center(draw, (960, 920), "挂断", font(36), "#FFFFFF")
    save(im, name)


def computer_game(map_name: str, filename: str) -> None:
    im = new("#070B14")
    draw = ImageDraw.Draw(im)
    # 赛道画面空着：这里不画示意赛道，也不放假的比赛动作。
    draw.rectangle((0, 0, W, H), fill="#070B14")
    draw.rectangle((0, 0, W, 96), fill="#10182A")
    draw.text((48, 28), TITLE_GAME, font=font(40), fill="#FFFFFF")
    draw.text((1420, 32), "玩家ID：" + PLAYER_ID + "。", font=font(36), fill="#F0C14A")
    draw.rectangle((0, 984, W, H), fill="#10182A")
    draw.text((48, 1010), "地图：" + map_name + "。", font=font(36), fill="#E8EEFF")
    # 空视口边框，留给后来贴上的真实赛道画面。
    draw.rectangle((80, 140, 1840, 940), outline="#243049", width=3)
    save(im, filename)


def personal_best() -> None:
    im = new("#070B14")
    draw = ImageDraw.Draw(im)
    draw.rectangle((0, 0, W, 96), fill="#10182A")
    draw.text((48, 28), TITLE_GAME, font=font(40), fill="#FFFFFF")
    draw.text((1420, 32), "玩家ID：" + PLAYER_ID + "。", font=font(36), fill="#F0C14A")
    draw.rectangle((80, 140, 1840, 940), outline="#243049", width=3)
    rounded(draw, (360, 430, 1560, 650), 24, "#1A2440", outline="#F0C14A", width=3)
    draw_center(draw, (W // 2, 540), BEST, font(64), "#FFFFFF")
    draw.rectangle((0, 984, W, H), fill="#10182A")
    draw.text((48, 1010), "地图：" + MAP_MOON + "。", font=font(36), fill="#E8EEFF")
    save(im, "镜头49-59_电脑_个人最佳成绩提升0.5秒.png")


def subtitle() -> None:
    im = new("#000000")
    draw = ImageDraw.Draw(im)
    draw_center(draw, (W // 2, H // 2), YEARS, font(120), "#FFFFFF")
    save(im, "镜头60_字幕_两年间.png")


def friend_added() -> None:
    im = new("#EDEDED")
    draw = ImageDraw.Draw(im)
    phone_status(draw, "3:28")
    rounded(draw, (560, 390, 1360, 690), 28, "#FFFFFF")
    draw.ellipse((888, 430, 1032, 574), fill="#07C160")
    draw.line((930, 508, 958, 538), fill="#FFFFFF", width=10)
    draw.line((958, 538, 1000, 478), fill="#FFFFFF", width=10)
    draw_center(draw, (W // 2, 630), FRIEND_OK, font(52), "#111111")
    save(im, "镜头57_手机_好友添加成功.png")


def main() -> None:
    results(False, "镜头01_电脑_比赛结算_第一名Self.png")
    results(True, "镜头65-72_电脑_比赛结算_第一名Self_第二名Mr.Right.png")

    wechat_list()
    wechat_chat(
        [("right", INVITE_NOW)],
        None,
        "五天前",
        "镜头06-77_手机_微信_Mr.Right_五天前邀请未回复.png",
    )
    wechat_chat(
        [("right", MSG_COME), ("self", MSG_THESIS)],
        None,
        None,
        "镜头61_手机_微信_来一把_等一下在写论文.png",
    )
    wechat_chat(
        [("right", MSG_COME), ("self", MSG_THESIS), ("right", MSG_AGAIN)],
        None,
        None,
        "镜头66_手机_微信_再来.png",
    )
    wechat_chat(
        [
            ("right", MSG_COME),
            ("self", MSG_THESIS),
            ("right", MSG_AGAIN),
            ("right", MSG_TEAM),
            ("right", MSG_JOIN_Q),
        ],
        None,
        None,
        "镜头70_手机_微信_组车队_你来不来.png",
    )
    wechat_chat(
        [
            ("right", MSG_COME),
            ("self", MSG_THESIS),
            ("right", MSG_AGAIN),
            ("right", MSG_TEAM),
            ("right", MSG_JOIN_Q),
            ("right", MSG_CLOSE),
        ],
        None,
        None,
        "镜头73_手机_微信_差一点.png",
    )
    wechat_chat(
        [
            ("right", MSG_COME),
            ("self", MSG_THESIS),
            ("right", MSG_AGAIN),
            ("right", MSG_TEAM),
            ("right", MSG_JOIN_Q),
            ("right", MSG_CLOSE),
            ("self", MSG_KEEP),
        ],
        None,
        None,
        "镜头74_手机_微信_继续练.png",
    )
    wechat_chat(
        [
            ("right", MSG_COME),
            ("self", MSG_THESIS),
            ("right", MSG_AGAIN),
            ("right", MSG_TEAM),
            ("right", MSG_JOIN_Q),
            ("right", MSG_CLOSE),
            ("self", MSG_KEEP),
            ("right", MSG_JOIN),
        ],
        None,
        None,
        "镜头76_手机_微信_加入我们吧.png",
    )
    wechat_chat(
        [("right", INVITE_NOW)],
        TYPED,
        "五天前",
        "镜头79_手机_微信_输入我考虑一下.png",
    )
    wechat_chat(
        [("right", INVITE_NOW)],
        None,
        "五天前",
        "镜头81_手机_微信_删掉后空白输入框.png",
    )

    delivery()
    phone_call(CALLING, "镜头18_手机_电话正在呼叫.png", ended=False)
    phone_call(NO_ANSWER, "镜头18-21_手机_无人接听.png", ended=True)
    computer_game(MAP_MOON, "镜头32_电脑_跑跑卡丁车_月光之城_玩家ID_Mr.Right.png")
    computer_game(MAP_SECRET, "镜头71_电脑_跑跑卡丁车_月光之城秘密通道_玩家ID_Mr.Right.png")
    personal_best()
    subtitle()
    friend_added()


if __name__ == "__main__":
    main()
