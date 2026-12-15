"""办公室返修合成。只在选定文件还不在时，补写本脚本原本就会生成的当前图。

当前允许写出的只有：
A1a_候选1_补盒.png、A1b_正面_贴好.png、A1c_候选1_补线.png、A2_递手机_候选2_同墙同景.png。

已过期、禁止写回当前目录：
A1b_正面_留空.png、A2_进门_候选1_同墙同景.png、A2_进门_重生.png、
A3_候选2_隔门探头.png、A3_探头_重生.png。
第三轮的 A2_进门_同机位.png 和 A3_探头_同机位.png 不是本脚本的产物，这里不生成。
原办公室首帧候选已因过期删除。缺来源就跳过。已经在目录里的选定图不覆盖。
"""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter

out = Path(__file__).resolve().parent
root = out.parents[1]
size = (1280, 720)
CURRENT = {
    "A1a_候选1_补盒.png",
    "A1b_正面_贴好.png",
    "A1c_候选1_补线.png",
    "A2_递手机_候选2_同墙同景.png",
}


def load(path):
    return Image.open(path).convert("RGB").resize(size, Image.Resampling.LANCZOS)


def shot(name):
    matches = sorted((root / "首帧/office").glob(name + "*.png"))
    if len(matches) != 1:
        return None
    return load(matches[0])


def patch(img, donor, points, blur=1):
    mask = Image.new("L", size)
    ImageDraw.Draw(mask).polygon([(round(1.25 * x), round(1.25 * y)) for x, y in points], 255)
    img.paste(donor, mask=mask.filter(ImageFilter.GaussianBlur(blur)))


def save_current(name, image):
    if name not in CURRENT:
        return
    dest = out / name
    if dest.exists():
        return
    image.save(dest)


blank = load(root.parent / "03-素材-可复用/场景/office/A1b_空屏近景.png")
meeting = load(root / "屏幕/A1-A3_电脑_视频会议.png")
corners = [(84, 56), (881, 78), (870, 487), (100, 528)]
rows = []
for (x, y), (u, v) in zip(corners, [(0, 0), (1280, 0), size, (0, 720)]):
    x, y = x * 1.25, y * 1.25
    rows.extend([[x, y, 1, 0, 0, 0, -x * u, -y * u, u], [0, 0, 0, x, y, 1, -x * v, -y * v, v]])
for i in range(8):
    k = max(range(i, 8), key=lambda j: abs(rows[j][i]))
    rows[i], rows[k] = rows[k], rows[i]
    rows[i] = [a / rows[i][i] for a in rows[i]]
    for j in range(8):
        if j != i:
            rows[j] = [a - rows[j][i] * b for a, b in zip(rows[j], rows[i])]
warp = meeting.transform(
    size, Image.Transform.PERSPECTIVE, [r[-1] for r in rows], Image.Resampling.BICUBIC
)
patch(blank, Image.blend(warp, blank, 0.07), corners, 0.6)
save_current("A1b_正面_贴好.png", blank)

hall = shot("A1a*候选1")
hall_donor = shot("A1a*候选2")
if hall is not None and hall_donor is not None:
    patch(hall, hall_donor, [(86, 227), (114, 227), (116, 273), (87, 271)], 0.65)
    save_current("A1a_候选1_补盒.png", hall)

listen = shot("A1c*候选1")
listen_donor = shot("A1c*候选2")
if listen is not None and listen_donor is not None:
    patch(listen, listen_donor, [(185, 46), (406, 50), (397, 105), (189, 103)], 4)
    save_current("A1c_候选1_补线.png", listen)

ref = shot("A2_技术员*候选2")
handoff = shot("A2_递手机*候选2")
if ref is not None and handoff is not None:
    patch(handoff, ref, [(110, 96), (310, 120), (310, 157), (231, 161), (213, 271), (119, 275)], 2)
    hand_pane = ref.transform(
        size, Image.Transform.AFFINE, (0.70, 0.012, 373, 0, 1, 0), Image.Resampling.BICUBIC
    )
    patch(handoff, hand_pane, [(925, 0), (1024, 0), (1024, 576), (909, 576)], 1)
    save_current("A2_递手机_候选2_同墙同景.png", handoff)
