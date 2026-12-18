#!/usr/bin/env python3
"""按锁定剧本生成参考模式的分镜提示词。

不上传，不调用 HappyWan。运行后覆盖同目录的逐段工作稿.md。
台词从剧本逐字取出，不改字、不调序。
同一构图里的连续对白合成一条。只有机位或构图变了才切。
同一构图放不下 45 秒时才切开，并写明是时长上限，不是新机位。
剧本里的（停顿）和整行沉默各留 3 秒，不收成半秒。
"""

import math
import re
import sys
import wave
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SCRIPT = ROOT / "01-输入/剧本-跑跑卡丁车.md"
OUT = HERE / "逐段工作稿.md"
AUDIO = HERE / "参考音频"
PROGRESS = ROOT / "进度.md"

CPS = 5  # 针对成片偏慢，按每秒 5 个字估算。不是试读。

# 人物介绍行有冒号，但不是对白。
BIOS = {6, 7, 8, 103, 104}
UTTERANCES = [
    17, 20, 23, 29, 31, 32, 33, 40, 44, 50, 53, 54, 55, 56, 57, 58,
    66, 70, 71, 72, 73, 74, 75, 76, 77, 78, 92, 93, 97, 110, 115,
    125, 127, 129, 131, 133, 135, 136, 140, 142, 144, 153,
]
A1A = "../04-素材-本片镜头/返修/office/A1a_候选1_补盒.png"
A1B = "../04-素材-本片镜头/返修/office/A1b_正面_贴好.png"
A1C = "../04-素材-本片镜头/返修/office/A1c_候选1_补线.png"
A2_IN = "../04-素材-本片镜头/返修/office/A2_进门_同机位.png"
A2_HAND = "../04-素材-本片镜头/返修/office/A2_递手机_候选2_同墙同景.png"
A3 = "../04-素材-本片镜头/返修/office/A3_探头_同机位.png"
B1 = "../04-素材-本片镜头/首帧/noodle-shop/B1_峰哥极近_候选1.png"
B2 = "../04-素材-本片镜头/返修/noodle-shop/B2_两碗面_候选1.png"
B2_TABLE = "参考图/B2_油桌无对面.png"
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

def accepted_without_voice():
    if not PROGRESS.is_file():
        return set()
    names = set()
    for line in PROGRESS.read_text().splitlines():
        if not line.startswith("接受无声线："):
            continue
        rest = line.split("：", 1)[1]
        for part in re.split(r"[、，,]", rest):
            name = part.strip().strip("。")
            if name in VOICE_ORDER:
                names.add(name)
    return names


def voice_filename(name):
    return VOICE_FILE.get(name, f"声线-{name}.wav")


def missing_voice_names(voices):
    accepted = accepted_without_voice()
    missing = []
    for name in voices:
        if name in accepted:
            continue
        if not (AUDIO / voice_filename(name)).is_file():
            missing.append(name)
    return missing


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


def resolve(lines, item):
    kind = item[0]
    if kind == "line":
        speaker, body = split_speaker(joined(lines, item[1]))
        return speaker, body
    raise SystemExit(f"未知台词项：{item}")


def speaker_name(label):
    return re.sub(r"（.*?）", "", label)


def wav_seconds(name):
    path = AUDIO / name
    with wave.open(str(path)) as handle:
        return handle.getnframes() / handle.getframerate()


# 每条：镜号、标题、台词项、动作秒、参考图 (说明, 路径)、出声的人、调度、时长切开说明。
# 第一张参考图是构图。出声的人必须和这条里实际说话的人一致。
# 时长切开说明只用于同一构图放不进 45 秒的续段。
SHOTS = [
    ("A1a", "走廊推进", [], 5,
     [("构图，走廊推进", A1A)],
     [],
     "白天，室内。镜头从走廊推进，经过玻璃隔断，进入跑跑卡丁车游戏工作室的 BUG 检测部门。几名员工坐在电脑前工作。墙上有游戏地图、赛车模型和测试流程图。落到远处部门总的背影就停。不要切到他的正脸，也不要出现会议。",
     ""),
    ("A1b", "会议屏幕", [("line", 17)], 0,
     [("构图，会议屏幕", A1B), ("视频会议老板", BOSS_B)],
     ["视频会议老板"],
     "电脑屏幕特写。屏幕里的公司高层神情严肃，背后是会议室。只有他在讲话。屏幕上的字和曲线不要画，留给剪辑贴。",
     ""),
    ("A1c", "听会到嘀咕", [("line", 20), ("line", 23)], 2,
     [("构图，部门总听会", A1C), ("部门总", DEPT_A), ("部门总低头", DEPT_B)],
     ["视频会议老板", "部门总"],
     "部门总坐在自己的桌前看屏幕，手里转着笔，时不时点头，实际上心不在焉。桌上有几份 BUG 检测报告。老板只出画外音，人留在屏幕里。画外音说完，他低头看自己的电脑，轻轻叹气，再小声嘀咕。低头和叹气不要拖。屏幕上的清单不要生成，留给剪辑贴。",
     ""),
    ("A2a", "进门汇报", [("line", 29), ("line", 31), ("line", 32), ("line", 33)], 2,
     [("构图，进门", A2_IN), ("部门总", DEPT_A), ("技术员", TECH_A)],
     ["部门总", "技术员"],
     "咚咚咚三下敲门要快。部门总说进来。技术员推门进来，手里拿着手机，神情急切。三句接紧。最后一句说完，手机刚递向部门总，不要送到屏幕特写。门用这张图的开放门洞。",
     ""),
    ("A2b", "手机与批评", [("line", 40), ("line", 44), ("line", 50), ("line", 53), ("line", 54), ("line", 55), ("line", 56)], 1,
     [("构图，递手机", A2_HAND), ("部门总", DEPT_A), ("技术员", TECH_A)],
     ["部门总", "技术员"],
     "手机已经递到部门总面前。技术员先说毛笔车。下一句是画外音，部门总看手机，不要出声。不要生成游戏画面，也不要生成终点提示音。然后技术员说直接到终点了，部门总皱眉，接过手机。接手机不要再看第二遍。他看完抬眼，把不满说完。技术员先答对，再问怎么办。屏幕上的标题不要生成，留给剪辑贴。这张图的门是玻璃门，这条不要做出门。",
     ""),
    ("A2c", "出门", [("line", 57), ("line", 58)], 2,
     [("构图，开放门洞", A2_IN), ("部门总", DEPT_A), ("技术员", TECH_A)],
     ["部门总", "技术员"],
     "部门总说完，技术员应声，转身从开放门洞走出。人出画就停。",
     ""),
    ("A3a", "会没散", [("line", 66)], 1,
     [("构图，回到电脑", A1C), ("部门总", DEPT_A)],
     ["视频会议老板"],
     "部门总重新看向电脑。视频会议还没结束，老板仍在讲话，只出画外音。部门总不要动嘴。说完若有所思，不要拖。技术员还不要入画。屏幕不要换成清单。",
     ""),
    ("A3b", "探头到自语", [
        ("line", 70), ("line", 71), ("line", 72), ("line", 73),
        ("line", 74), ("line", 75), ("line", 76), ("line", 77), ("line", 78),
        ("line", 92), ("line", 93), ("line", 97),
    ], 3,
     [("构图，门口探头", A3), ("部门总", DEPT_A), ("技术员", TECH_A)],
     ["部门总", "技术员"],
     "刚出门的技术员从门洞探回头，只露头和肩，不要再进门一次。对白接紧。其实和虽然后面的省略号只顿一下。说到物理引擎之后，技术员把手机翻过来。评论不要念，字不要生成，留给剪辑贴。部门总盯着手机，表情复杂，抬头看向电脑。技术员问完，部门总那一行只有省略号，不读出声。沉默留三秒，不要收成半秒。这三秒里视线在电脑和手机之间换一次，然后再自言自语。",
     ""),
    ("B1", "极近", [("line", 110)], 0,
     [("构图，峰哥极近", B1), ("峰哥正面", FENG_A)],
     ["峰哥"],
     "中午，破旧牛肉面馆。峰哥的脸占满画面，直视前方，神情严肃，语气坚定。第一句说完，按台词里的〈停顿〉停大约三秒，再反问。不要把这三秒收成半秒。〈〉里的字不读。不要露出桌子，也不要露出对面的人。",
     ""),
    ("B2", "油桌", [("line", 115)], 0,
     [("构图，油桌无对面", B2_TABLE)],
     ["峰哥"],
     "硬切到这张油桌，不要从近景再往外拉。峰哥已经坐在油腻小桌旁，脸比后一镜的全店明显更大。桌上有面碗，桌面油光发亮，墙上是褪色菜单，墙皮脱落。他身体微微前倾，看向画右画外，把这一整句说完。对面没有人。不要换机位，不要露出对面的头、肩或手。",
     ""),
    ("B3a", "背影独白", [("line", 125), ("line", 127)], 3,
     [("构图，两人同桌", B3), ("峰哥侧身", FENG_B)],
     ["峰哥"],
     "背对镜头的年轻人坐姿拘谨，面前一碗牛肉面，筷子拿在手里，一直不动，这一条不要出声。峰哥把事业这整段说完，句子之间只换气。然后端起自己的碗喝一口面汤，放下，再把巴峰特这整段说完。不要拉成全店，不要夹面。",
     ""),
    ("B3b", "背影到价值", [("line", 129), ("line", 131), ("line", 133), ("line", 135), ("line", 136)], 0,
     [("构图，两人同桌", B3), ("峰哥侧身", FENG_B)],
     ["峰哥", "SELF"],
     "构图不变。背对镜头的年轻人先轻声嗯一声，然后听峰哥问前女友和天赋，再小声否认。峰哥按台词把后面的问句说完，说到能力、价值就停。不要喝汤，不要夹面，不要拉成全店。",
     "构图仍是 B3 SELF 背影。B3a 和 B3b 加在一起超过 45 秒，不能并成一条。切开的位置放在「嗯。」之前，好让上一条只有峰哥开口。「嗯。」这一字不改变两条的请求秒数。不是新机位。不要把「嗯。」挪回上一条。"),
    ("B3c", "背影到更新", [("line", 140), ("line", 142), ("line", 144)], 2,
     [("构图，两人同桌", B3), ("峰哥侧身", FENG_B)],
     ["峰哥", "SELF"],
     "构图不变。峰哥先夹起一筷子牛肉面吃一口，再把成长这整段说完。背对镜头的年轻人问怎么办。峰哥回答先把面吃了。他还没有低头吃面。不要拉成全店。",
     "构图仍是 B3 SELF 背影。上一条已经到「这是价值！」。吃面和后面的台词再接上去会超过单条 45 秒，所以从这里切开。不是新机位。"),
    ("B4", "中景吃面", [("line", 153)], 2,
     [("构图，面馆中景", B4), ("峰哥侧身", FENG_B)],
     ["峰哥"],
     "中景。几张桌子零散坐着客人，老板在后厨下面，墙上的风扇缓慢转动。峰哥继续说，声音是画外音。背对镜头的年轻人终于低头，开始吃面，默默吃一口。画面保持明亮。不要切黑。",
     ""),
]


def dialogue_block(lines, speech):
    rows = []
    for item in speech:
        speaker, body = resolve(lines, item)
        rows.append(f"{speaker}：{body}")
    return rows


def audio_plan(voices):
    """正式请求只传声线。self / bug 的发音文件不进这里，隔离试听写在给模型.md。"""
    files = []
    for name in VOICE_ORDER:
        filename = voice_filename(name)
        if name in voices and (AUDIO / filename).is_file():
            files.append((name, filename, "声线"))
    return files


HOLD_SEC = 3


def pause_seconds(rows):
    """剧本写了的（停顿），以及整行只有省略号的沉默。不再收成半秒。"""
    extra = 0
    for row in rows:
        body = row.split("：", 1)[1]
        extra += body.count("（停顿）") * HOLD_SEC
        bare = re.sub(r"（.*?）", "", body).strip()
        if bare and not re.search(r"[\w]", bare) and ("…" in bare or "..." in bare):
            extra += HOLD_SEC
    return extra


def seconds_for(rows, action):
    count = sum(units(row.split("：", 1)[1]) for row in rows)
    hold = pause_seconds(rows)
    if not rows:
        sec = action
    else:
        sec = max(2, math.ceil(count / CPS + action + hold))
    if not 2 <= sec <= 45:
        raise SystemExit(f"时长 {sec} 不在 2 到 45 秒")
    return sec


# 可见特征对照的是定妆和选定构图，不是文件名。部门总的衬衫是深蓝色，不是格子。
VISIBLE = {
    "部门总": "坐在桌前、戴细框眼镜、穿深蓝色衬衫的男人",
    "技术员": "穿浅绿色夹克、白上衣、手里拿着黑手机的年轻男人",
    "视频会议老板": "电脑屏幕里、头发花白、深色西装、红领带的人",
    "峰哥": "留着短胡、穿深蓝色西装、白衬衫、红领带的男人",
    "SELF": "背对镜头、穿水洗蓝连帽衫的年轻人",
}
TRAIT = {
    "部门总": "坐着、细框眼镜、深蓝色衬衫",
    "技术员": "浅绿色夹克、白上衣、拿着手机",
    "视频会议老板": "屏幕里、花白头发、深色西装",
    "峰哥": "短胡、深蓝色西装、红领带",
    "SELF": "背对镜头、蓝连帽衫",
}


HINT_MARK = re.compile(r"〈停顿〉|self〈英语整词〉|bug〈英语整词〉")


def quote_spoken(body):
    """台词放进「」。〈停顿〉和〈英语整词〉留在引号外面。"""
    parts = HINT_MARK.split(body)
    hints = HINT_MARK.findall(body)
    out = []
    for index, part in enumerate(parts):
        if part:
            out.append(f"「{part}」")
        if index < len(hints):
            out.append(hints[index])
    return "".join(out)


def spoken_line(row):
    """只改送给模型的台词。剧本原文不经过这里。角色名留在冒号前，可见特征写在括号里，不读出来。"""
    speaker, body = row.split("：", 1)
    base = re.sub(r"（.*?）", "", speaker)
    hint = ""
    found = re.search(r"（(.*?)）", speaker)
    if found:
        hint = found.group(1)
    bits = [bit for bit in (TRAIT.get(base, ""), hint) if bit]
    label = base + (f"（{'，'.join(bits)}）" if bits else "")
    bare = re.sub(r"（.*?）", "", body).strip()
    if bare and not re.search(r"[\w]", bare) and ("…" in bare or "..." in bare):
        return f"{label}：〈沉默三秒〉"
    body = body.replace("（停顿）", "〈停顿〉")
    body = body.replace("“self”", "self〈英语整词〉")
    body = body.replace("SELF", "self〈英语整词〉")
    body = body.replace("BUG", "bug〈英语整词〉")
    return f"{label}：{quote_spoken(body)}"


def prompt_text(shot_id, rows, images, audios, voices, direction):
    # 这一镜要发生的事放在套话前面。
    lines = [direction, ""]
    lines.append("写实电影，16:9。这一条里不要切镜头。")
    lines.append("无字幕，无配乐。不要生成屏幕上的字。")
    if not rows:
        lines.append("这条没有对白。不要加人声。动作做完就停。")
    elif pause_seconds(rows):
        lines.append(
            "语速紧。对白和该做的动作做完就停。不要放慢，不要为了填满时长把字拉开。"
            "剧本写了的〈停顿〉和只有省略号的沉默各留大约三秒，不要收成半秒。除此之外不要在句尾空等。"
        )
    else:
        lines.append("语速紧。对白和该做的动作做完就停。不要放慢，不要在句尾空等。不要为了填满时长把字拉开。")
    if shot_id.startswith("A"):
        lines.append("冷色办公室窗光。不要出现可辨认的 NEXON 标志。")
    else:
        lines.append("破旧面馆，中午暖光。峰哥穿深蓝色西装和领带。")
    if shot_id.startswith("B3") or shot_id == "B4":
        lines.append("背对镜头的年轻人穿水洗蓝连帽衫，不转正脸。")
    for index, (label, _path) in enumerate(images, 1):
        if index == 1:
            if shot_id == "A1a":
                lines.append(
                    "这一条从 @Image1 的走廊机位向前推进，不要切到另一个机位，也不要切镜头。"
                    "不要把画面冻住，员工可以自然动作。推进本身不是换机位。"
                )
            else:
                lines.append(
                    "这一条保持 @Image1 的拍摄角度和机位，不换角度，也不要切镜头。"
                    "不要把这张图的每个像素都冻住。人物照常表演，可以有很轻的跟随，但角度和机位不能变。"
                )
        else:
            lines.append(
                f"@Image{index} 只提供{label}的长相和衣服。"
                "不要用这张图替换 @Image1 的角度、机位或背景。"
            )
    voice_audio = []
    for index, (who, _file, kind) in enumerate(audios, 1):
        if kind != "声线":
            continue
        voice_audio.append((who, index))
        lines.append(
            f"@Audio{index} 只属于{VISIBLE[who]}。"
            "只取他的音色、音高和语速，不要念参考音频里的句子。"
            "别人不要用这条嗓音。"
        )
    for who, index in voice_audio:
        lines.append(f"{VISIBLE[who]}只用 @Audio{index} 的声线。")
    if len(voice_audio) > 1:
        own = "、".join(f"@Audio{index}" for _who, index in voice_audio)
        lines.append(f"每个角色只用自己的声线，也就是 {own}。")
    for label, _path in images:
        for role in ("部门总", "技术员", "峰哥"):
            if role in label and role not in voices:
                lines.append(f"{VISIBLE[role]}在画面里，但这一条不要出声。")
                break
    if "SELF" in voices:
        lines.append(
            "背对镜头、穿水洗蓝连帽衫的年轻人声音要轻、短、慢，音量低于留短胡的西装男人。"
            "他开口时不要用峰哥的声线。"
        )
    if "视频会议老板" in voices:
        lines.append("屏幕里的人要更正式，听着像从笔记本电脑扬声器里出来。房间里的人不要用他的嗓音。")
    if rows:
        lines.append(
            "普通话。按台词顺序说完，不加词，不改词序。"
            "引号里的才是要说的词。引号外面的不读，包括角色名、括号里的特征和〈〉里的提示。"
            "〈停顿〉和〈沉默三秒〉都停大约三秒，不把省略号读出声。"
            "self 和 bug 各是一个英语单词，整词读出，不要把字母分开念。"
            "只有当前说话人动嘴。画外音不带动在场的人动嘴。"
        )
        lines.extend(spoken_line(row) for row in rows)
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
    for path in [A1A, A1B, A1C, A2_IN, A2_HAND, A3, B1, B2, B2_TABLE, B3, B4, DEPT_A, DEPT_B, TECH_A, BOSS_B, FENG_A, FENG_B, SELF_B, EXTRA_OFFICE, EXTRA_DINER, EXTRA_COOK]:
        if not (HERE / path).is_file():
            raise SystemExit(f"找不到参考图：{path}")
    rendered_rows = []
    blocks = []
    holds = []
    total = 0
    table = ["| 镜 | 秒 | 第 1 张参考 | 对白 |", "| --- | ---: | --- | --- |"]
    prev_comp = None
    prev_sec = 0
    for shot_id, title, speech, action, images, voices, direction, limit_note in SHOTS:
        rows = dialogue_block(lines, speech)
        rendered_rows.extend(rows)
        spoken = {speaker_name(row.split("：", 1)[0]) for row in rows}
        if spoken != set(voices):
            raise SystemExit(f"{shot_id} 声线 {sorted(voices)} 和说话人 {sorted(spoken)} 不一致")
        sec = seconds_for(rows, action)
        comp = images[0][1]
        if comp == prev_comp:
            if not limit_note:
                raise SystemExit(f"{shot_id} 与上一条同一构图，没有写明为何切开")
            if prev_sec + sec <= 45:
                raise SystemExit(f"{shot_id} 与上一条同一构图且合计不超过 45 秒，应合并")
        elif limit_note:
            raise SystemExit(f"{shot_id} 构图已经换了，不应写成时长切开")
        prev_comp = comp
        prev_sec = sec
        audios = audio_plan(voices)
        audio_total = sum(wav_seconds(name) for _who, name, _kind in audios)
        if audio_total > 45:
            raise SystemExit(f"{shot_id} 参考音频合计 {audio_total:.1f} 秒，超过 45 秒")
        start, end = total, total + sec
        who = "、".join(voices) if voices else "无对白"
        comp_name = Path(images[0][1]).name
        table_ref = f"`{comp_name}`"
        comp_line = f"构图：`{comp_name}`。"
        table.append(f"| {shot_id} {title} | {sec} | {table_ref} | {who} |")
        image_lines = [f"{i}. {label}：`{path}`" for i, (label, path) in enumerate(images, 1)]
        if audios:
            audio_lines = [f"{i}. `{name}`（{kind}，{who}）" for i, (who, name, kind) in enumerate(audios, 1)]
            audio_note = f"本条参考音频约 {audio_total:.1f} 秒，上限 45 秒。"
        else:
            audio_lines = ["无。"]
            audio_note = "本条不传参考音频。"
        body = prompt_text(shot_id, rows, images, audios, voices, direction)
        limit_block = ["", limit_note] if limit_note else []
        missing = missing_voice_names(voices)
        hold_block = []
        if missing:
            files = "、".join(f"`参考音频/{voice_filename(name)}`" for name in missing)
            who_missing = "、".join(missing)
            hold_block = [
                "",
                f"暂不提交：{who_missing} 有台词，没有 {files}。补上文件后重跑拆段.py。若在进度.md 行首写「接受无声线：{who_missing}」，也要重跑拆段.py，这句才会消失。",
            ]
            holds.append((shot_id, who_missing))
        withheld = ""
        if shot_id == "B2":
            withheld = (
                f"选定静帧不传入：`{Path(B2).name}`。"
                "右缘已有对面的人。这一条只传上面这一张油桌构图，不传灰底定妆。"
            )
        blocks.append("\n".join([
            f"## {shot_id} · {title} · {start}–{end} 秒（请求 {sec} 秒）",
            "",
            comp_line,
            *([withheld] if withheld else []),
            *hold_block,
            *limit_block,
            "",
            f"参数：`reference_task_type=reference`，`ratio=16:9`，`resolution=720P`，`duration={sec}`，`audio=true`。不要传 `first_frame`、`last_frame`，也不要 `duration=-1`。`duration` 是生成窗口，不是要说满的时长。",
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
        "# 参考模式分镜 · 2026-12-18",
        "",
        "这一稿替换 2026-12-16 的 20 段、353 秒首尾帧方案。那一稿停用。没有提交 HappyWan。",
        "",
        "机位或构图变了才切到下一条。同一构图里的连续对白放在一条里。成片在构图变化处硬切，不再提取上一条的末帧去锁下一条。",
        "",
        "第二场是四次硬切，不是一次连续拉远。顺序是 B1 只有脸，B2 油桌且对面没有人，B3 背影，B4 全店。B2 只传 `参考图/B2_油桌无对面.png`。这张图从选定的 B3 静帧左侧裁出，是同一张脸、同一张油桌，没有重画。选定的 `B2_两碗面_候选1.png` 右缘有对面的人，不传入。灰底定妆也不传。",
        "",
        "面馆背影这组对白、喝汤和吃面加在一起超过 45 秒。单条上限是 45 秒，所以拆成三条，构图仍是 `B3_SELF背影_候选1.png`，不是新机位。B3a 与 B3b 的切口放在「嗯。」之前，让 B3a 只有峰哥开口。「嗯。」这一字不改变请求秒数。B3b 从「嗯。」开始，到「这是价值！」为止。剧本原文不改。",
        "",
        "送给模型的代码块里，这一镜要发生的事写在套话前面。第 1 张参考图定拍摄角度和机位，不要求像素冻住。后面的图只给长相和衣服。台词放在引号里。〈停顿〉和〈英语整词〉放在引号外面，不读。正式请求不传 `发音-SELF.wav` 和 `发音-BUG.wav`。隔离试听在 [给模型.md](给模型.md)。",
        "",
        "选定的十张静帧还在，不再是第一帧。图片没有改，也没有删。屏幕上的字仍由剪辑贴，不交给模型画。参考图不锁像素，模型会试着重画字，所以屏幕图不放进参考图。",
        "",
        "计时：去掉括号提示后，汉字和英文字母各算 1，标点不算，每秒 5 字，再加必须看见的动作秒，向上取整，限制在 2 到 45 秒。剧本里的（停顿），以及整行只有省略号的沉默，各另加 3 秒，不再为了每秒 5 字收成半秒。这一稿加上这两处之后，没有一条超过 45 秒，所以没有再拆。这是请求的生成窗口，不是要求说满的时长，也不是成片长度。5 字每秒是估算，不是演员试读。模型仍可能在句尾停住。剪辑剪掉尾部静音和停格，见合成单。",
        "",
        f"{len(SHOTS)} 条，生成合计 {total} 秒。国际站不传参考视频时，一遍 480P ${cost_480:.2f}，一遍 720P ${cost_720:.2f}。参考图不计秒数。官方写明参考视频按秒另计；参考音频的单价这页没有写，下面不把参考音频算进美元。游戏插片是已经交回的 8 秒文件，剪辑后贴，不另计生成秒数。",
        "",
        "声线和发音见 [参考音频/说明.md](参考音频/说明.md)。可提交的试片、切出和暂不提交的条目见 [给模型.md](给模型.md)。后贴、插片和切黑见 [合成单.md](合成单.md)。",
        "",
        *table,
    ]
    text = "\n\n".join(["\n".join(header), *blocks])
    return text.rstrip() + "\n", total, holds


def main():
    text, total, holds = render()
    if "--check" in sys.argv:
        current = OUT.read_text() if OUT.is_file() else ""
        if current != text:
            print("逐段工作稿.md 和拆段.py 不一致。去掉 --check 再运行才会覆盖。")
            return 1
        if holds:
            for shot_id, who in holds:
                print(f"[未齐] {shot_id}：{who} 有台词，没有声线文件")
            return 1
        print(f"分镜与生成器一致，{total} 秒。")
        return 0
    OUT.write_text(text)
    print(f"写入 {OUT.name}，{total} 秒")
    for shot_id, who in holds:
        print(f"[未齐] {shot_id}：{who} 有台词，没有声线文件")
    return 0


if __name__ == "__main__":
    sys.exit(main())
