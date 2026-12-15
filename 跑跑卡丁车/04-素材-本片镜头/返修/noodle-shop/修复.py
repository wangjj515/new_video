from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter

out = Path(__file__).resolve().parent
src = out.parents[1] / "首帧/noodle-shop"


def load(shot, group):
    path = next(src.glob(f"B{shot}_*候选{group}.png"))
    return path.name, Image.open(path).convert("RGB")


def mask(size, points, radius):
    layer = Image.new("L", size)
    ImageDraw.Draw(layer).polygon(points, 255)
    return layer.filter(ImageFilter.GaussianBlur(radius))


for group in (1, 2):
    name, wide = load(4, group)
    # 同组菜单取下三行，保留原墙纸透视和钉子。
    menu = wide.crop((306, 158, 481, 238) if group == 1 else (318, 145, 482, 220))
    if group == 2:
        kitchen = load(4, 1)[1].crop((640, 90, 870, 332)).resize((197, 207))
        edge = mask(kitchen.size, [(9,6),(188,6),(190,124),(168,152),
                                   (174,201),(34,201),(27,160),(9,140)], 3)
        wide.paste(kitchen, (665, 104), edge)
        wide.save(out / name)
    for shot in (2, 3):
        name, frame = load(shot, group)
        width, bottom = (228, 119) if shot == 2 else (209, 129)
        h = round(menu.height * width / menu.width)
        ink = menu.convert("L").resize((width, h)).point(
            lambda p: min(225, max(0, (179-p)*2))).filter(ImageFilter.GaussianBlur(1))
        ink = ink.transform(ink.size, Image.Transform.AFFINE,
                            (1,-.07,4,.015,1,-2), Image.Resampling.BICUBIC)
        frame.paste((58, 29, 14), (42,bottom-h,42+width,bottom), ink)
        if shot == 3:
            # 在碗口上方收短两根筷尖，沿桌面和碗沿横向取样。
            area = (744, 529, 795, 567)
            patch = frame.crop((722, 529, 773, 567))
            edge = mask(patch.size, [(29,2),(46,7),(23,33),(9,28)], 1)
            frame.paste(patch, area, edge)
        frame.save(out / name)
