"""从锁定剧本导出逐段提示词，不上传素材或发起生成。"""
from pathlib import Path
import math
import re

here = Path(__file__).resolve().parent
lines = (here.parent / "01-输入/剧本-跑跑卡丁车.md").read_text().splitlines()

# 编号、首帧、尾帧、动作留秒、台词行、调度。续表示上一段实际末帧。
# 首尾栏指向 Jiajun 已选的文件。标成「续」的仍用上一段实际末帧，不是这批选定图。
A1A = "A1a 走廊推进，返修，候选1，`../04-素材-本片镜头/返修/office/A1a_候选1_补盒.png`"
A1B = "A1b 会议屏幕，返修，正面机位，贴好，`../04-素材-本片镜头/返修/office/A1b_正面_贴好.png`"
A1C = "A1c 部门总听会，返修，候选1，`../04-素材-本片镜头/返修/office/A1c_候选1_补线.png`"
A2_IN = "A2 技术员进门，返修，第三轮同机位，`../04-素材-本片镜头/返修/office/A2_进门_同机位.png`"
A2_HAND = "A2 递手机，返修，候选2，`../04-素材-本片镜头/返修/office/A2_递手机_候选2_同墙同景.png`"
A3 = "A3 门口探头，返修，第三轮同机位，`../04-素材-本片镜头/返修/office/A3_探头_同机位.png`"
B1 = "B1 峰哥极近，原版，候选1，`../04-素材-本片镜头/首帧/noodle-shop/B1_峰哥极近_候选1.png`"
B2 = "B2 两碗面，返修，候选1，`../04-素材-本片镜头/返修/noodle-shop/B2_两碗面_候选1.png`"
B3 = "B3 SELF 背影，返修，候选1，`../04-素材-本片镜头/返修/noodle-shop/B3_SELF背影_候选1.png`"
B4 = "B4 面馆中景，返修，候选2，`../04-素材-本片镜头/返修/noodle-shop/B4_面馆中景_候选2.png`"

shots = [
    ("A1a", A1A, "", 6, [], "沿玻璃隔断平稳推进，员工自然打字，落到远处部门总背影。只有键盘和空调声。"),
    ("A1b", A1B, "", 3, [17], "锁机，只有屏内高层严肃讲话，末句略停。保留屏幕四角，后期覆盖图表。"),
    ("A1c", A1C, "", 5, [20,23], "老板只出画外音。部门总右手转笔，敷衍点头，低头看清单，叹气后才轻声嘀咕。"),
    ("A2a", "续", A2_IN, 5, [29], "三声敲门之后部门总抬头回应，镜头向右摇出门框，技术员持手机从画右跨过门槛，手势随步伐落下。"),
    ("A2b", A2_IN, A2_HAND, 3, [31,32,33], "技术员急步从画右到桌右，借肩背遮住门区，部门总把笔搁在键盘旁，技术员最后才俯身递手机，屏幕朝部门总。"),
    ("A2c", A2_HAND, "", 5, [40,44,50], "技术员指向手机，前四秒说第一句，随后八秒保持手机稳定，第二句作画外音，说完留白。第十二秒再说最后一句，不生成提示音。部门总皱眉接过。"),
    ("A2d", "续", "", 3, [53,54,55,56], "部门总看完抬眼，压着不满抱怨，技术员等他说完才追问。"),
    ("A2e", "续", "", 5, [57,58], "部门总指向手机强调栅栏，交还手机。技术员握稳后部门总才松手，重新拿起笔。技术员应声从画右退出，焦点留在部门总脸上。"),
    ("A3a", "续", A3, 4, [66], "部门总回看电脑沉思。老板仅画外音；话快结束时技术员才从右门外探回头。"),
    ("A3b", A3, "", 3, [70,71,72,73,74,75,76], "保持探身姿势轻唤，不再进门一次。部门总已经看向门口，只微抬下巴反问；技术员迟疑后越说越快，最后欲言又止。"),
    ("A3c", "续", "", 6, [77,78], "技术员忍笑，讲完才走近翻转手机，部门总先看手机再看电脑。"),
    ("A3d", "续", "", 5, [92,97], "技术员发问。部门总沉默三秒，不念省略号，视线在电脑与手机间来回，最后自语。"),
    ("B1", B1, "", 2, [110], "正面极近，直视前方，第一句斩钉截铁，停一拍再反问。"),
    ("B2", "续", B2, 3, [115], "从眼睛沿原轴缓缓后退，依次露出领带、桌沿和两碗面。峰哥前倾，反问时稍等，没等对方答就自己接上。末尾允许蓝衣听众耳侧虚入右缘，不抢焦。"),
    ("B3a", B2, B3, 4, [125], "从右缘已有的肩头继续后移，逐渐交代蓝帽衫听众的完整背影。峰哥逐次加重排比，话毕双手端自己的碗喝一口汤，放回原处再松手。"),
    ("B3b", B3, "", 3, [127,129], "极慢后移。峰哥一本正经解释收费，SELF只轻声回应。"),
    ("B3c", "续", "", 3, [131,133,135], "保持同速后移。峰哥连问，SELF小声否认，峰哥立即反问。"),
    ("B3d", "续", "", 4, [136], "强调能力和价值，停下讲话，峰哥夹面吃一口，咽下再接下段。"),
    ("B3e", "续", B4, 3, [140,142,144], "继续缓拉到中景。峰哥自然接话，SELF问完等回答，仍未低头。"),
    ("B4", B4, "", 4, [153], "中景停稳，后厨下面，墙扇慢转。峰哥画外音，SELF终于低头吃一口。最后稳留一拍，保持画面明亮，不淡出。"),
]


def dialogue(n):
    text = lines[n-1]
    if "：" not in text:
        text = (lines[n-2] if lines[n-2].endswith("：") else "峰哥：") + text
    return text


def prompt(name, action, speech, end):
    body = ["写实电影，表演克制，保持首帧人物、衣着、光向与道具。无字幕、配乐或新增文字，屏幕图文不重绘。"]
    if name.startswith("A"):
        body.append("冷色办公室窗光，空调低鸣，远处轻微键盘声。")
        if name not in ("A1a", "A1b"):
            body.append("深蓝衬衫细框眼镜的部门总声线偏低，疲惫但不发火。")
        if name.startswith(("A2", "A3")):
            body.append("灰绿夹克技术员不带肩带，年轻男声，语速稍快。背景员工安静工作，焦点始终留在前景。")
        if name in ("A1b", "A1c", "A3a"):
            body.append("会议老板低沉严肃，声音带轻微电脑扬声器质感。")
    else:
        body.append("旧面馆暖午光，远处锅水沸腾，偶有碗筷轻响。峰哥浓眉短须，深蓝西装白衬衫红纹领带，中年男声，笃定得像在讲常识，不刻意逗笑。")
        if name != "B1":
            body.append("不切镜、不变焦，菜单固定，曝光不跳。SELF是水洗蓝连帽衫年轻男生，轻声拘谨，不转向镜头。")
        if name.startswith("B3"):
            body.append("延续缓慢后拉，不重新起速。SELF抬头听，右手筷子不动。")
    body.append(action)
    if end:
        body.append("动作自然落到指定尾帧，不叠化、不定格。")
    if speech:
        body.append("普通话，按顺序逐字说，仅当前发言人对口型，画外音不带动在场人口型。角色名与括号提示不读，不加词。")
        body.extend(speech)
    return "\n".join(body)


def render():
    used = [n for *_, numbers, action in shots for n in numbers]
    speakers = r"^(部门总|技术员|视频会议老板|峰哥|SELF)(（.*?）)?："
    expected = []
    for n, line in enumerate(lines, 1):
        if n in (6,7,8,93,103,104):
            continue
        if re.match(speakers, line):
            expected.append(n + int(line.endswith("：")))
    expected.extend([127,136])
    if used != sorted(expected):
        raise ValueError("剧本对白行发生变化，请重新核对分段")
    parts = ["# HappyWan 逐段提示词 · 2026-12-16",
             "每次只复制对应段的代码块，首尾图和秒数单独设置。实际末帧须等上一段通过后提取。后贴和切黑见[合成单](合成单.md)。时间和成本仅为预估，未提交生成，付费另行确认。由 `python3 跑跑卡丁车/05-生视频/拆段.py` 重建。"]
    total = 0
    for name, start, end, pad, numbers, action in shots:
        speech = [dialogue(n) for n in numbers]
        count = sum(len(re.findall(r"[\w]", re.sub("（.*?）", "", s.split("：",1)[1]))) for s in speech)
        sec = math.ceil(count / 4) + pad
        if not 2 <= sec <= 45:
            raise ValueError(f"{name} 需再拆分：{sec} 秒")
        first = f"{prev} 实际末帧" if start == "续" else start
        parts.extend([f"## {name} · {total}–{total+sec} 秒（{sec} 秒）",
                      f"首：{first}；尾：{end or '不指定'}。",
                      "```text\n" + prompt(name, action, speech, end) + "\n```"])
        total += sec
        prev = name
    parts.insert(1, f"{len(shots)} 段，共 {total} 秒。按每秒 4 个字母或汉字向上取整，另加动作停顿。国际站单遍 480P ${total*.05:.2f}，720P ${total*.10:.2f}。")
    return "\n\n".join(parts).rstrip() + "\n"


if __name__ == "__main__":
    (here / "逐段工作稿.md").write_text(render())
