from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter

out = Path(__file__).resolve().parent
root = out.parents[1]
size = (1280, 720)


def load(path):
    return Image.open(path).convert("RGB").resize(size, Image.Resampling.LANCZOS)


def shot(name):
    return load(next((root / "首帧/office").glob(name + "*.png")))


def patch(img, donor, points, blur=1):
    mask = Image.new("L", size)
    ImageDraw.Draw(mask).polygon([(round(1.25*x), round(1.25*y)) for x, y in points], 255)
    img.paste(donor, mask=mask.filter(ImageFilter.GaussianBlur(blur)))


blank = load(root.parent / "03-素材-可复用/场景/office/A1b_空屏近景.png")
blank.save(out / "A1b_正面_留空.png")
meeting = load(root / "屏幕/A1-A3_电脑_视频会议.png")
corners = [(84, 56), (881, 78), (870, 487), (100, 528)]
# Solve output-to-source perspective coefficients for Pillow.
rows = []
for (x, y), (u, v) in zip(corners, [(0, 0), (1280, 0), size, (0, 720)]):
    x, y = x*1.25, y*1.25
    rows.extend([[x,y,1,0,0,0,-x*u,-y*u,u], [0,0,0,x,y,1,-x*v,-y*v,v]])
for i in range(8):
    k = max(range(i, 8), key=lambda j: abs(rows[j][i]))
    rows[i], rows[k] = rows[k], rows[i]
    rows[i] = [a/rows[i][i] for a in rows[i]]
    for j in range(8):
        if j != i:
            rows[j] = [a-rows[j][i]*b for a, b in zip(rows[j], rows[i])]
warp = meeting.transform(size, Image.Transform.PERSPECTIVE, [r[-1] for r in rows],
                         Image.Resampling.BICUBIC)
patch(blank, Image.blend(warp, blank, .07), corners, .6)
blank.save(out / "A1b_正面_贴好.png")

hall = shot("A1a*候选1")
patch(hall, shot("A1a*候选2"), [(86,227),(114,227),(116,273),(87,271)], .65)
hall.save(out / "A1a_候选1_补盒.png")
listen = shot("A1c*候选1")
patch(listen, shot("A1c*候选2"), [(185,46),(406,50),(397,105),(189,103)], 4)
listen.save(out / "A1c_候选1_补线.png")

entry = shot("A2_技术员*候选1")
ref = shot("A2_技术员*候选2")
patch(entry, ref, [(0,65),(95,65),(95,302),(0,302)], 5)
patch(entry, ref, [(900,60),(1024,60),(1024,576),(900,576)], 3)
board = [(110,96),(310,120),(310,174),(247,178),(220,271),(119,275)]
patch(entry, ref, board, 2)
entry.save(out / "A2_进门_候选1_同墙同景.png")
handoff = shot("A2_递手机*候选2")
patch(handoff, ref, [(110,96),(310,120),(310,157),(231,161),(213,271),(119,275)], 2)
hand_pane = ref.transform(size, Image.Transform.AFFINE, (.70,.012,373,0,1,0),
                          Image.Resampling.BICUBIC)
patch(handoff, hand_pane, [(925,0),(1024,0),(1024,576),(909,576)], 1)
handoff.save(out / "A2_递手机_候选2_同墙同景.png")
peek = shot("A3*候选2")
patch(peek, ref, [(636,190),(754,190),(754,343),(636,343)], 3)
pane = ref.transform(size, Image.Transform.AFFINE, (.70,.012,373,0,1,0),
                     Image.Resampling.BICUBIC)
patch(peek, pane, [(925,0),(1024,0),(1024,576),(909,576)], 1)
peek.save(out / "A3_候选2_隔门探头.png")
