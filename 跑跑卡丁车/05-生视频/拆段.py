#!/usr/bin/env python3
"""按锁定剧本生成参考模式的分镜提示词。

不上传，不调用 HappyWan。运行后覆盖同目录的逐段工作稿.md。
台词从剧本逐字取出。两处长台词只在句号处切开，字不改、顺序不改。
"""

import math
import re
import wave
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SCRIPT = ROOT / "01-输入/剧本-跑跑卡丁车.md"
OUT = HERE / "逐段工作稿.md"
AUDIO = HERE / "参考音频"

CPS = 5  # 针对成片偏慢，按每秒 5 个字估算。不是试读。

# 人物介绍行有冒号，但不是对白。
BIOS = {6, 7, 8, 103, 104}
UTTERANCES = [
    17, 20, 23, 29, 31, 32, 33, 40, 44, 50, 53, 54, 55, 56, 57, 58,
    66, 70, 71, 72, 73, 74, 75, 76, 77, 78, 92, 93, 97, 110, 115,
    125, 127, 129, 131, 133, 135, 136, 140, 142, 144, 153,
]
# 第一段截止到这个句子（含标点）。后一段是剩下的字。
SPLIT_END = {
    125: "那你的人生还有什么意义？",
    140: "游戏有BUG，没关系。",
}

A1A = "../04-素材-本片镜头/返修/office/A1a_候选1_补盒.png"
A1B = "../04-素材-本片镜头/返修/office/A1b_正面_贴好.png"
A1C = "../04-素材-本片镜头/返修/office/A1c_候选1_补线.png"
A2_IN = "../04-素材-本片镜头/返修/office/A2_进门_同机位.png"
A2_HAND = "../04-素材-本片镜头/返修/office/A2_递手机_候选2_同墙同景.png"
A3 = "../04-素材-本片镜头/返修/office/A3_探头_同机位.png"
B1 = "../04-素材-本片镜头/首帧/noodle-shop/B1_峰哥极近_候选1.png"
B2 = "../04-素材-本片镜头/返修/noodle-shop/B2_两碗面_候选1.png"
B3 = "../04-素材-本片镜头/返修/noodle-shop/B3_SELF背影_候选1.png"
B4 = "../04-素材-本片镜头/返修/noodle-shop/B4_面馆中景_候选2.png"

DEPT_A = "../03-素材-可复用/人物/部门总_A_正面.png"
DEPT_B = "../03-素材-可复用/人物/部门总_B_低头.png"
TECH_A = "../03-素材-可复用/人物/技术员_A_持手机.png"
BOSS_B = "../03-素材-可复用/人物/视频会议老板_B_讲话.png"
FENG_A = "../03-素材-可复用/人物/峰哥_西装_A_正面.png"
FENG_B = "../03-素材-可复用/人物/峰哥_西装_B_侧身讲话.png"
SELF_B = "../03-素材-可复用/人物/SELF_B_面馆背影.png"
EXTRA_OFFICE = "../03-素材-可复用/人物/群演_办公室员工.png"
EXTRA_DINER = "../03-素材-可复用/人物/群演_面馆客人.png"
EXTRA_COOK = "../03-素材-可复用/人物/群演_后厨老板.png"

VOICE_FILE = {
    "部门总": "声线-部门总.wav",
    "技术员": "声线-技术员.wav",
    "视频会议老板": "声线-视频会议老板.wav",
    "峰哥": "声线-峰哥.wav",
}
VOICE_ORDER = ("部门总", "技术员", "视频会议老板", "峰哥", "SELF")
SPEAKERS = r"^(部门总|技术员|视频会议老板|峰哥|SELF)(（.*?）)?："


def load_lines():
    return SCRIPT.read_text().splitlines()


def joined(lines, n):
    text = lines[n - 1]
    if "：" not in text:
        prev = lines[n - 2]
        text = (prev if prev.endswith("：") else "峰哥：") + text
    return text


def split_speaker(text):
    speaker, body = text.split("：", 1)
    return speaker, body


def units(body):
    stripped = re.sub(r"（.*?）", "", body)
    return len(re.findall(r"[\w]", stripped))


def parts_of(body, n):
    if n not in SPLIT_END:
        return [body]
    mark = SPLIT_END[n]
    end = body.find(mark)
    if end < 0:
        raise SystemExit(f"第 {n} 行找不到切点：{mark}")
    cut = end + len(mark)
    first, second = body[:cut], body[cut:]
    if not first or not second:
        raise SystemExit(f"第 {n} 行切开后有空段")
    if first + second != body:
        raise SystemExit(f"第 {n} 行切开后和原文不一致")
    return [first, second]


def resolve(lines, item):
    kind = item[0]
    if kind == "line":
        speaker, body = split_speaker(joined(lines, item[1]))
        return speaker, body
    if kind == "part":
        _, n, which = item
        speaker, body = split_speaker(joined(lines, n))
        return speaker, parts_of(body, n)[which - 1]
    raise SystemExit(f"未知台词项：{item}")


def wav_seconds(name):
    path = AUDIO / name
    with wave.open(str(path)) as handle:
        return handle.getnframes() / handle.getframerate()


# 每条：镜号、标题、台词项、动作秒、参考图 (说明, 路径)、出声的人、调度。
# 参考图只定构图和长相，不锁第一帧。出声的人里，没有声线文件的会在提示词里写明缺什么。
SHOTS = [
    ("A1a", "走廊推进", [], 5,
     [("构图，走廊推进", A1A), ("办公室员工", EXTRA_OFFICE)],
     [],
     "白天，室内。镜头从走廊推进，经过玻璃隔断，进入跑跑卡丁车游戏工作室的 BUG 检测部门。几名员工坐在电脑前工作。墙上有游戏地图、赛车模型和测试流程图。落到远处部门总的背影就停。不要切到他的正脸，也不要出现会议。五秒走完。"),
    ("A1b", "会议屏幕", [("line", 17)], 0,
     [("构图，会议屏幕", A1B), ("视频会议老板", BOSS_B)],
     ["视频会议老板"],
     "电脑屏幕特写。屏幕里的公司高层神情严肃，背后是会议室。只有他在讲话。屏幕上的字和曲线不要画，留给剪辑贴。"),
    ("A1c", "转笔听会", [("line", 20)], 0,
     [("构图，部门总听会", A1C), ("部门总", DEPT_A), ("视频会议老板", BOSS_B), ("办公室员工", EXTRA_OFFICE)],
     ["视频会议老板"],
     "部门总坐在自己的桌前看屏幕，手里转着笔，时不时点头，实际上心不在焉。桌上有几份 BUG 检测报告。老板只出画外音，人留在屏幕里。部门总不要动嘴。"),
    ("A1d", "低头嘀咕", [("line", 23)], 2,
     [("构图，仍是听会这张桌子", A1C), ("部门总低头", DEPT_B)],
     ["部门总"],
     "他低头看自己的电脑。屏幕位置是 BUG 检测清单，字不要生成。先轻轻叹气，再小声嘀咕。低头和叹气用这两秒，嘀咕不要拖。"),
    ("A2a", "敲门进来", [("line", 29)], 2,
     [("构图，进门", A2_IN), ("部门总", DEPT_A), ("技术员", TECH_A), ("办公室员工", EXTRA_OFFICE)],
     ["部门总"],
     "咚咚咚三下敲门要快。部门总说进来。技术员推门进来，手里拿着手机，神情急切，人跨进门就停。门用这张图的开放门洞。"),
    ("A2b", "那个self", [("line", 31), ("line", 32), ("line", 33)], 1,
     [("构图，进门", A2_IN), ("部门总", DEPT_A), ("技术员", TECH_A)],
     ["部门总", "技术员"],
     "三句接紧。最后一句说完，手机刚递向部门总，不要送到屏幕特写。"),
    ("A2c", "毛笔车", [("line", 40)], 1,
     [("构图，递手机", A2_HAND), ("部门总", DEPT_A), ("技术员", TECH_A)],
     ["技术员"],
     "手机已经递到部门总面前。技术员说这一句。屏幕上的标题不要生成，剪辑再贴，不加书名号。"),
    ("A2d", "穿过栅栏", [("line", 44)], 0,
     [("构图，手机仍在面前", A2_HAND), ("部门总", DEPT_A), ("技术员", TECH_A)],
     ["技术员"],
     "这一句是画外音。部门总看手机，不要出声。不要生成游戏画面，也不要生成终点提示音。剪辑会用游戏插片盖住这条的画面。"),
    ("A2e", "到终点", [("line", 50)], 1,
     [("构图，递手机", A2_HAND), ("部门总", DEPT_A), ("技术员", TECH_A)],
     ["部门总", "技术员"],
     "技术员说完，部门总皱起眉头，接过手机。接手机放在这一秒里，不要再看第二遍。"),
    ("A2f", "挨批评", [("line", 53), ("line", 54), ("line", 55), ("line", 56)], 0,
     [("构图，人在桌前", A2_HAND), ("部门总", DEPT_A), ("技术员", TECH_A)],
     ["部门总", "技术员"],
     "部门总看完抬眼，把不满说完。技术员先答对，再问怎么办。这张图的门是玻璃门，和进出那张不是同一扇，这条不要做出门。"),
    ("A2g", "赶紧修复", [("line", 57), ("line", 58)], 2,
     [("构图，开放门洞", A2_IN), ("部门总", DEPT_A), ("技术员", TECH_A)],
     ["部门总", "技术员"],
     "部门总说完，技术员应声，转身从开放门洞走出。出门用这两秒，人出画就停。"),
    ("A3a", "会没散", [("line", 66)], 1,
     [("构图，回到电脑", A1C), ("部门总", DEPT_A), ("视频会议老板", BOSS_B)],
     ["视频会议老板"],
     "部门总重新看向电脑。视频会议还没结束，老板仍在讲话，只出画外音。说完留一秒若有所思。技术员还不要入画。屏幕不要换成清单。"),
    ("A3b", "探头", [("line", 70), ("line", 71), ("line", 72), ("line", 73)], 1,
     [("构图，门口探头", A3), ("部门总", DEPT_A), ("技术员", TECH_A), ("办公室员工", EXTRA_OFFICE)],
     ["部门总", "技术员"],
     "刚出门的技术员从门洞探回头，只露头和肩，不要再进门一次。四句接紧。「其实」后面的省略号只顿一下。"),
    ("A3c", "关注度", [("line", 74), ("line", 75), ("line", 76)], 0,
     [("构图，门口探头", A3), ("部门总", DEPT_A), ("技术员", TECH_A), ("办公室员工", EXTRA_OFFICE)],
     ["部门总", "技术员"],
     "技术员越说越快，停在「虽然」。不要替他把下一句说出来。"),
    ("A3d", "物理引擎", [("line", 77), ("line", 78)], 1,
     [("构图，门口探头", A3), ("部门总", DEPT_A), ("技术员", TECH_A)],
     ["部门总", "技术员"],
     "两句说完，技术员把手机翻过来。翻手机用这一秒。评论不要念，字不要生成。"),
    ("A3e", "盯手机抬头", [], 3,
     [("构图，部门总在桌前", A3), ("部门总", DEPT_A)],
     [],
     "没有对白，不要发出人声。部门总盯着手机，表情复杂，然后抬头看向电脑。三秒内完成。评论、下降曲线、播放量和评论增长都由剪辑切进去。"),
    ("A3f", "好事坏事", [("line", 92), ("line", 93), ("line", 97)], 2,
     [("构图，门口探头", A3), ("部门总", DEPT_A), ("技术员", TECH_A)],
     ["部门总", "技术员"],
     "技术员问完，部门总那一行省略号不读出声。沉默只留半秒，视线在电脑和手机之间换一次，马上自言自语。不要停三秒。"),
    ("B1", "极近", [("line", 110)], 1,
     [("构图，峰哥极近", B1), ("峰哥正面", FENG_A)],
     ["峰哥"],
     "中午，破旧牛肉面馆。峰哥的脸占满画面，直视前方，神情严肃，语气坚定。第一句说完，停顿只留半秒，再反问。不要露出桌子，也不要露出对面的人。"),
    ("B2", "油桌", [("line", 115)], 0,
     [("构图，两碗面", B2), ("峰哥侧身", FENG_B), ("面馆客人", EXTRA_DINER), ("后厨老板", EXTRA_COOK)],
     ["峰哥"],
     "说话的同时镜头小幅后退。说到最后一句时，已经看见他坐在油腻小桌旁：两碗牛肉面、一盘放了很久的咸菜、几张纸巾、褪色菜单、脱落的墙皮、发亮的桌面。他身体微微前倾。对面的人这一镜不入画。参考图右缘已有的耳朵和侧颊不要出现。说完停住。"),
    ("B3a", "背影前半", [("part", 125, 1)], 0,
     [("构图，SELF 背影", B3), ("峰哥侧身", FENG_B), ("SELF 背影", SELF_B), ("面馆客人", EXTRA_DINER), ("后厨老板", EXTRA_COOK)],
     ["峰哥"],
     "硬切进来。SELF 背对镜头，坐姿拘谨，面前一碗牛肉面，筷子拿在手里，一直不动。峰哥把这一段说完，停在「意义」。句子之间只换气。不要喝汤。"),
    ("B3b", "背影后半", [("part", 125, 2)], 0,
     [("构图，SELF 背影", B3), ("峰哥侧身", FENG_B), ("SELF 背影", SELF_B)],
     ["峰哥"],
     "还是这两个人。把追求、事业、方向三句说完就停。不要喝汤，也不要拉成全店。"),
    ("B4", "喝汤", [], 3,
     [("构图，SELF 背影", B3), ("峰哥侧身", FENG_B), ("SELF 背影", SELF_B)],
     [],
     "没有对白。峰哥端起自己的碗喝一口面汤，放下。三秒内完成。SELF 仍背对镜头，筷子不动。"),
    ("B5", "巴峰特", [("line", 127)], 0,
     [("构图，SELF 背影", B3), ("峰哥侧身", FENG_B), ("SELF 背影", SELF_B)],
     ["峰哥"],
     "峰哥接着把这一整段说完。SELF 不出声。说完就停。"),
    ("B6", "嗯", [("line", 129)], 0,
     [("构图，SELF 背影", B3), ("峰哥侧身", FENG_B), ("SELF 背影", SELF_B)],
     ["SELF"],
     "只有 SELF 轻声说这一声。峰哥闭嘴。不要加词。"),
    ("B7a", "前女友", [("line", 131)], 0,
     [("构图，SELF 背影", B3), ("峰哥侧身", FENG_B), ("SELF 背影", SELF_B)],
     ["峰哥"],
     "峰哥把这一段问完。SELF 先不要回答。"),
    ("B7b", "没什么天赋", [("line", 133)], 1,
     [("构图，SELF 背影", B3), ("峰哥侧身", FENG_B), ("SELF 背影", SELF_B)],
     ["SELF"],
     "SELF 小声说完。尾音可以落下，不要拖过这一秒。峰哥闭嘴。"),
    ("B8a", "你不是SELF", [("line", 135)], 0,
     [("构图，SELF 背影", B3), ("峰哥侧身", FENG_B), ("SELF 背影", SELF_B)],
     ["峰哥"],
     "峰哥立刻接上，问完这两句就停。"),
    ("B8b", "能力价值", [("line", 136)], 0,
     [("构图，SELF 背影", B3), ("峰哥侧身", FENG_B), ("SELF 背影", SELF_B)],
     ["峰哥"],
     "接着把天赋、能力、价值说完。不要夹面。"),
    ("B9a", "吃面前半", [("part", 140, 1)], 2,
     [("构图，SELF 背影", B3), ("峰哥侧身", FENG_B), ("SELF 背影", SELF_B)],
     ["峰哥"],
     "先夹起一筷子牛肉面，吃一口，这两秒完成，然后自然地接着说，说到「游戏有BUG，没关系。」就停。SELF 还没有低头。"),
    ("B9b", "吃面后半", [("part", 140, 2)], 0,
     [("构图，SELF 背影", B3), ("峰哥侧身", FENG_B), ("SELF 背影", SELF_B)],
     ["峰哥"],
     "接上一镜没说完的后半，说到「这就叫成长。」停住。SELF 还没有低头吃面。"),
    ("B10a", "那我怎么办", [("line", 142)], 1,
     [("构图，SELF 背影", B3), ("峰哥侧身", FENG_B), ("SELF 背影", SELF_B)],
     ["SELF"],
     "SELF 问完就停。峰哥先不要答。"),
    ("B10b", "先把面吃了", [("line", 144)], 0,
     [("构图，SELF 背影", B3), ("峰哥侧身", FENG_B), ("SELF 背影", SELF_B)],
     ["峰哥"],
     "峰哥回答。SELF 还没开始吃。"),
    ("B11", "中景吃面", [("line", 153)], 2,
     [("构图，面馆中景", B4), ("峰哥侧身", FENG_B), ("SELF 背影", SELF_B), ("面馆客人", EXTRA_DINER), ("后厨老板", EXTRA_COOK)],
     ["峰哥"],
     "中景。几张桌子零散坐着客人，老板在后厨下面，墙上的风扇缓慢转动。峰哥继续说，声音是画外音。SELF 终于低头，开始吃面，默默吃一口。画面保持明亮。不要切黑，切黑由剪辑接在后面。"),
]


def dialogue_block(lines, speech):
    rows = []
    for item in speech:
        speaker, body = resolve(lines, item)
        rows.append(f"{speaker}：{body}")
    return rows


def pron_flags(rows):
    bodies = "\n".join(row.split("：", 1)[1] for row in rows)
    return (re.search(r"self", bodies, re.I) is not None, "BUG" in bodies)


def audio_plan(voices, want_self, want_bug):
    files = []
    for name in VOICE_ORDER:
        if name in voices and name in VOICE_FILE:
            files.append((name, VOICE_FILE[name], "声线"))
    if want_self:
        files.append(("self", "发音-SELF.wav", "读音"))
    if want_bug:
        files.append(("BUG", "发音-BUG.wav", "读音"))
    return files


def seconds_for(rows, action):
    count = sum(units(row.split("：", 1)[1]) for row in rows)
    if not rows:
        sec = action
    else:
        sec = max(2, math.ceil(count / CPS + action))
    if not 2 <= sec <= 45:
        raise SystemExit(f"时长 {sec} 不在 2 到 45 秒")
    return sec


def prompt_text(shot_id, rows, images, audios, voices, direction, sec):
    lines = [
        "写实电影，16:9。这一条里不要切镜头。说完或动作做完就停，下一条是新镜头。",
        "无字幕，无配乐。不要生成屏幕上的字。",
        (
            f"这条没有对白。动作在这 {sec} 秒内做完，不要加人声。"
            if not rows
            else (
                f"这句很短。用正常语速说完就停，不要把字拉长去填满这 {sec} 秒。"
                if sum(units(row.split("：", 1)[1]) for row in rows) / CPS < 1.2
                else f"用满这 {sec} 秒。对白说完就停，不要放慢去填时间，也不要说完还空等。"
            )
        ),
    ]
    if shot_id.startswith("A"):
        lines.append("冷色办公室窗光。不要出现可辨认的 NEXON 标志。")
    else:
        lines.append("破旧面馆，中午暖光。峰哥穿深蓝色西装和领带。这是 2026-12-15 的造型决定，剧本原文不改。")
    if any(name == "SELF" for name in voices) or shot_id.startswith("B3") or shot_id in {"B4", "B5", "B6", "B7a", "B7b", "B8a", "B8b", "B9a", "B9b", "B10a", "B10b", "B11"}:
        if shot_id != "B1" and shot_id != "B2":
            lines.append("SELF 是水洗蓝连帽衫的年轻男性，背对镜头，不转正脸。")
    for index, (label, _path) in enumerate(images, 1):
        lines.append(f"@Image{index} 参考{label}。它不是第一帧，只供构图、景别或长相。")
    for index, (who, _file, kind) in enumerate(audios, 1):
        if kind == "声线":
            lines.append(f"@Audio{index} 只取{who}的音色、音高和语速，不要念参考音频里的句子。")
        elif who == "self":
            lines.append(f"@Audio{index} 只提供英语词 self 的读音。台词里的“self”和 SELF 都按这个读，一个音节。不要改用这条的嗓音，也不要读成塞尔夫或赛尔夫。")
        else:
            lines.append(f"@Audio{index} 只提供英语词 bug 的读音。台词里的 BUG 按这个读，一个音节。不要改用这条的嗓音，也不要读成巴格或八格。")
    if "SELF" in voices:
        lines.append("SELF 没有声线文件。他的声音要轻、短、慢，音量低于峰哥。不要用峰哥、技术员或童声。缺的录音见参考音频/说明.md。")
    if "视频会议老板" in voices:
        lines.append("视频会议老板的声线文件是暂用。他要更正式，听着像从笔记本电脑扬声器里出来，不要换成部门总或技术员。")
    lines.append(direction)
    if rows:
        lines.append("普通话。按顺序逐字说，不加词，不改词序。角色名和括号里的提示不读。只有当前说话人动嘴。画外音不带动在场的人动嘴。")
        lines.extend(rows)
    return "\n".join(lines)


def check_coverage(lines, rendered_rows):
    script_rows = [joined(lines, n) for n in UTTERANCES]
    script_body = [split_speaker(row)[1] for row in script_rows]
    spoken = []
    for row in rendered_rows:
        spoken.append(split_speaker(row)[1])
    stream = "".join(spoken)
    pos = 0
    for body in script_body:
        found = stream.find(body, pos)
        if found < 0:
            raise SystemExit(f"台词没有按原文出现：{body[:40]}")
        pos = found + len(body)
    if pos != len(stream):
        raise SystemExit("提示词里有剧本没有的对白")
    present = set()
    for n, line in enumerate(lines, 1):
        if re.match(SPEAKERS, line) and n not in BIOS:
            present.add(n)
    # 说话人名单独成行时，正文在下一行，正文行号才在 UTTERANCES 里。
    covered = set(UTTERANCES)
    missing = []
    for n in sorted(present):
        if n in covered or (n + 1) in covered:
            continue
        missing.append(n)
    if missing:
        raise SystemExit(f"这些说话行没有进入分镜：{missing}")


def render():
    lines = load_lines()
    for path in [A1A, A1B, A1C, A2_IN, A2_HAND, A3, B1, B2, B3, B4, DEPT_A, DEPT_B, TECH_A, BOSS_B, FENG_A, FENG_B, SELF_B, EXTRA_OFFICE, EXTRA_DINER, EXTRA_COOK]:
        if not (HERE / path).is_file():
            raise SystemExit(f"找不到参考图：{path}")
    rendered_rows = []
    blocks = []
    total = 0
    table = ["| 镜 | 秒 | 生成时间 | 对白 |", "| --- | ---: | --- | --- |"]
    for shot_id, title, speech, action, images, voices, direction in SHOTS:
        rows = dialogue_block(lines, speech)
        rendered_rows.extend(rows)
        sec = seconds_for(rows, action)
        want_self, want_bug = pron_flags(rows)
        audios = audio_plan(voices, want_self, want_bug)
        audio_total = sum(wav_seconds(name) for _who, name, _kind in audios)
        if audio_total > 45:
            raise SystemExit(f"{shot_id} 参考音频合计 {audio_total:.1f} 秒，超过 45 秒")
        start, end = total, total + sec
        who = "、".join(voices) if voices else "无对白"
        table.append(f"| {shot_id} {title} | {sec} | {start}–{end} | {who} |")
        image_lines = [f"{i}. {label}：`{path}`" for i, (label, path) in enumerate(images, 1)]
        if audios:
            audio_lines = [f"{i}. `{name}`（{kind}，{who}）" for i, (who, name, kind) in enumerate(audios, 1)]
            audio_note = f"本条参考音频约 {audio_total:.1f} 秒，上限 45 秒。"
        else:
            audio_lines = ["无。"]
            audio_note = "本条不传参考音频。"
        body = prompt_text(shot_id, rows, images, audios, voices, direction, sec)
        blocks.append("\n".join([
            f"## {shot_id} · {title} · {start}–{end} 秒（{sec} 秒）",
            "",
            f"参数：`reference_task_type=reference`，`ratio=16:9`，`duration={sec}`，`audio=true`。分辨率先用 480P 或 720P。不要传 `first_frame`、`last_frame`，也不要 `duration=-1`。",
            "",
            "参考图按这个顺序传入，类型都是 `reference_image`：",
            *image_lines,
            "",
            "参考音频按这个顺序传入，类型都是 `reference_audio`：",
            *audio_lines,
            audio_note,
            "",
            "```text",
            body,
            "```",
        ]))
        total += sec
    check_coverage(lines, rendered_rows)
    cost_480 = total * 0.05
    cost_720 = total * 0.10
    header = [
        "# 参考模式分镜 · 2026-12-17",
        "",
        "这一稿替换 2026-12-16 的 20 段、353 秒首尾帧方案。那一稿停用。没有提交 HappyWan。",
        "",
        "每一条是一个镜头，在切点结束。下一条是新镜头。成片用硬切接，不再提取上一条的末帧去锁下一条。",
        "",
        "选定的十张静帧还在，只作构图和人物参考，不再是第一帧。图片没有改，也没有删。屏幕上的字仍由剪辑贴，不交给模型画。参考图不锁像素，模型会试着重画字，所以屏幕图不放进参考图。",
        "",
        "计时：去掉括号提示后，汉字和英文字母各算 1，标点不算，每秒 5 字，再加必须看见的动作秒，向上取整，限制在 2 到 45 秒。5 字每秒是针对成片偏慢收紧的估算，不是演员试读。剧本里的停顿和沉默还在台词里，画面上只留半秒到一秒，不再留三秒空场。",
        "",
        "两处长台词在句号处切开，分到相邻两镜：峰哥谈事业的那一段，以及吃面之后谈成长的那一段。用字和顺序没有改。",
        "",
        f"{len(SHOTS)} 条，生成合计 {total} 秒。国际站不传参考视频时，一遍 480P ${cost_480:.2f}，一遍 720P ${cost_720:.2f}。参考图不计秒数。官方写明参考视频按秒另计；参考音频的单价这页没有写，下面不把参考音频算进美元。游戏插片是已经交回的 8 秒文件，剪辑后贴，不另计生成秒数。",
        "",
        "声线和发音见 [参考音频/说明.md](参考音频/说明.md)。后贴、插片和切黑见 [合成单.md](合成单.md)。",
        "",
        *table,
    ]
    text = "\n\n".join(["\n".join(header), *blocks])
    return text.rstrip() + "\n", total


def main():
    text, total = render()
    OUT.write_text(text)
    print(f"写入 {OUT.name}，{total} 秒")


if __name__ == "__main__":
    main()
