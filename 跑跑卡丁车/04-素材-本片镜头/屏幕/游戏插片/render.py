"""python3 render.py — Pillow, ffmpeg, Droid Sans Fallback."""
from PIL import Image, ImageDraw, ImageFont
from math import sin, cos, pi, exp
from pathlib import Path
import subprocess, random, tempfile, wave, struct

root = Path(__file__).parent
def font(n):
    return ImageFont.truetype('/usr/share/fonts/truetype/droid/DroidSansFallbackFull.ttf', n)

def car():
    im = Image.new('RGBA',(240,240))
    d = ImageDraw.Draw(im)
    for x in (66,144):
        for y in (78,152):
            d.rounded_rectangle((x,y,x+30,y+44),8,'#102035','#697388',4)
            for i in range(3):
                d.line((x+6,y+10+i*11,x+24,y+10+i*11),'#394159',4)
    d.rounded_rectangle((85,81,155,198),22,'#ed4139','#301e32',5)
    d.rounded_rectangle((99,66,141,220),12,'#ffad39','#51273a',5)
    d.rectangle((109,90,115,207),'#fff099')
    d.polygon([(120,5),(128,27),(145,46),(148,63),(138,81),(102,81),(92,62),(96,44),(112,27)],'#13152a')
    d.polygon([(120,28),(120,45),(136,57),(135,72),(100,72),(97,57),(110,40),(108,58)],'#fff3db')
    d.rectangle((94,72,146,89),'#2a344b','#ffc946',4)
    d.ellipse((90,107,150,167),'#08b3cb','#192342',5)
    d.rounded_rectangle((96,116,144,136),9,'#15243c','#87fcff',3)
    for x in (90,138):
        d.rectangle((x,178,x+12,190),'white')
    return im

sprite = car()
rng = random.Random(17)
world = Image.new('RGB',(1280,3500),'#131932')
d = ImageDraw.Draw(world)
for i in range(1800):
    x,y = rng.randrange(1280),rng.randrange(3500)
    d.ellipse((x,y,x+3,y+3),'#56669a')
for y in range(900,1960,90):
    d.line((0,y,1280,y),'#223052',2)
for x in range(0,1280,90):
    d.line((x,900,x,1960),'#223052',2)
for i in range(1800):
    x,y = rng.randrange(1280),rng.randrange(3500)
    if 890 < y < 1940: continue
    s = rng.randrange(23,100)
    col = rng.choice(['#754353','#ad6050','#ce7856','#944851'])
    d.polygon([(x-s,y),(x,y-s),(x+s,y),(x,y+s)],'#492941')
    d.polygon([(x-s,y),(x,y-s),(x+s,y),(x,y+s//3)],col)
    d.line((x-s,y,x,y-s,x+s,y),'#ec9661',3)
    if i%12==0:
        d.polygon([(x,y),(x-14,y-37),(x+6,y-73),(x+16,y-25)],'#66f9ed')
        d.polygon([(x,y),(x+6,y-73),(x+16,y-25)],'#268ab5')
for width,c in [(460,'#301e36'),(428,'#ffbb51'),(396,'#434158'),(364,'#65586a')]:
    d.line([(640,3600),(640,2320),(1040,2320),(1440,2760)],c,width,joint='curve')
    d.rectangle((640-width//2,0,640+width//2,875),c)
    d.rectangle((640-width//2,2000,640+width//2,2400),c)
for y in range(20,3500,56):
    if 875<y<2000: continue
    for x in (430,838):
        if x>800 and 2100<y<2540: continue
        d.rectangle((x,y,x+12,y+26),'#402338')
for x in range(730,1120,95):
    d.line((x,2270,x+40,2320,x,2370),'#ffdc67',16)
for y in (600,2850):
    for i in range(12):
        for j in range(2):
            d.rectangle((448+i*32,y+j*32,480+i*32,y+j*32),'#fff4dd' if (i+j)%2 else '#1c1f36')
    for x in (340,940):
        d.rounded_rectangle((x-65,y-8,x+65,y+60),12,'#17253c','#ffd762',4)
        d.text((x,y+24),'终点' if y==600 else '起点','white',font(42),'mm')
for y in (2020,2062):
    d.rectangle((412,y,868,y+27),'#9e5036','#361d29',4)
    d.line((418,y+5,862,y+5),'#ffb35e',5)
for x in range(420,870,72):
    d.rounded_rectangle((x-13,1998,x+13,2110),5,'#d78447','#432336',4)
    d.ellipse((x-5,2028,x+5,2038),'#39263a')

def frame(t):
    p = min(1,max(0,(t-0.6)/1.2))
    travel = max(0,t-1.8)
    y = round(2930-450*travel+135*(1-exp(-travel/.3)))
    x = round(640+65*sin(pi*p))
    im = world.crop((0,y-430,1280,y+290))
    d = ImageDraw.Draw(im)
    if travel:
        for a in (-40,40):
            for i in range(5):
                h = (t*620+i*43)%215
                d.line((x+a,510+h,x+a,536+h),'#6cffff',5)
    d.ellipse((x-82,359,x+82,538),'#19162f')
    s = sprite.rotate(-180*p*p*(3-2*p),Image.Resampling.BICUBIC)
    im.paste(s,(x-120,310),s)
    d.rounded_rectangle((20,16,1260,89),18,'#101931')
    d.text((640,51),'毛笔车竟能直通终点？跑跑卡丁车矿山地图又一BUG！','white',font(42),'mm')
    d.text((42,118),'矿山曲折滑坡','#ffe175',font(32),stroke_width=3,stroke_fill='#16162e')
    if travel:
        d.text((1205,630),'R','#83ffff',font(68),'mm',stroke_width=5,stroke_fill='#13233b')
    if t>=7.2:
        r = random.Random(21)
        for i in range(110):
            a,b = r.randrange(1280),int((r.randrange(720)+550*(t-7.2))%720)
            if b>95:
                d.rectangle((a,b,a+9,b+18),r.choice(['#ffcf35','#ff5c81','#30eada']))
        d.text((640,245),'终点','#ffdb4b',font(112),'mm',stroke_width=10,stroke_fill='#231731')
    return im

with tempfile.TemporaryDirectory() as tmp:
    audio = tmp+'/finish.wav'
    with wave.open(audio,'wb') as w:
        w.setparams((1,2,48000,0,'NONE',''))
        samples = bytearray(48000*8*2)
        for i in range(345600,384000):
            v = 0
            for j,f in enumerate((659,831,988,1318)):
                u = i/48000-7.2-j*.095
                if u>0:
                    v += sin(2*pi*f*u)*exp(-6*u)*min(1,u*250)
            struct.pack_into('<h',samples,2*i,int(9000*v*min(1,(384000-i)/2400)))
        w.writeframes(samples)
    with subprocess.Popen(['ffmpeg','-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s','1280x720','-r','30','-i','-','-i',audio,'-c:v','libx264','-crf','16','-pix_fmt','yuv420p','-c:a','aac','-movflags','+faststart',root/'矿山倒车.mp4'],stdin=subprocess.PIPE) as proc:
        for i in range(240):
            proc.stdin.write(frame(i/30).tobytes())
    if proc.returncode:
        raise SystemExit(proc.returncode)
