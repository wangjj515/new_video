"""面馆返修。只在选定文件还不在时，补写当前三张。

当前允许写出的只有：
B2_两碗面_候选1.png、B3_SELF背影_候选1.png、B4_面馆中景_候选2.png。

已过期、禁止写回当前目录：B2_两碗面_候选2.png、B3_SELF背影_候选2.png。
原面馆首帧候选里，除仍在使用的 B1 候选 1 以外都已删除。缺来源就跳过。
已经在目录里的选定图不覆盖。
"""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter

out = Path(__file__).resolve().parent
src = out.parents[1] / "首帧/noodle-shop"
CURRENT = {
    "B2_两碗面_候选1.png",
    "B3_SELF背影_候选1.png",
    "B4_面馆中景_候选2.png",
}


def load(shot, group):
    matches = sorted(src.glob(f"B{shot}_*候选{group}.png"))
    if len(matches) != 1:
        return None, None
    path = matches[0]
    return path.name, Image.open(path).convert("RGB")


def mask(size, points, radius):
    layer = Image.new("L", size)
    ImageDraw.Draw(layer).polygon(points, 255)
    return layer.filter(ImageFilter.GaussianBlur(radius))


def save_current(name, image):
    if name not in CURRENT:
        return
    dest = out / name
    if dest.exists():
        return
    image.save(dest)


for group in (1, 2):
    wide_name, wide = load(4, group)
    if wide is None:
        continue
    menu = wide.crop((306, 158, 481, 238) if group == 1 else (318, 145, 482, 220))
    if group == 2:
        _, donor = load(4, 1)
        if donor is not None:
            kitchen = donor.crop((640, 90, 870, 332)).resize((197, 207))
            edge = mask(
                kitchen.size,
                [(9, 6), (188, 6), (190, 124), (168, 152), (174, 201), (34, 201), (27, 160), (9, 140)],
                3,
            )
            wide.paste(kitchen, (665, 104), edge)
            save_current(wide_name, wide)
    for shot in (2, 3):
        frame_name, frame = load(shot, group)
        if frame is None:
            continue
        width, bottom = (228, 119) if shot == 2 else (209, 129)
        height = round(menu.height * width / menu.width)
        ink = menu.convert("L").resize((width, height)).point(
            lambda p: min(225, max(0, (179 - p) * 2))
        ).filter(ImageFilter.GaussianBlur(1))
        ink = ink.transform(
            ink.size, Image.Transform.AFFINE, (1, -0.07, 4, 0.015, 1, -2), Image.Resampling.BICUBIC
        )
        frame.paste((58, 29, 14), (42, bottom - height, 42 + width, bottom), ink)
        if shot == 3:
            area = (744, 529, 795, 567)
            patch = frame.crop((722, 529, 773, 567))
            edge = mask(patch.size, [(29, 2), (46, 7), (23, 33), (9, 28)], 1)
            frame.paste(patch, area, edge)
        save_current(frame_name, frame)
