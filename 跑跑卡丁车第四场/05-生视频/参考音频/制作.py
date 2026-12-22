#!/usr/bin/env python3
"""合成第四场 Right 和邻居的声线。不调用 HappyWan。

句子是片外的话，不用剧本台词。Self 的声线是已有的真人录音，这里不生成。
"""

import asyncio
import subprocess
from pathlib import Path

import edge_tts

HERE = Path(__file__).resolve().parent

VOICES = (
    ("声线-Right.wav", "zh-CN-YunxiaNeural", "+4%", "-2Hz",
     "这事先放到一边。我把桌上的东西收一收，等会儿再看。"),
    ("声线-邻居.wav", "zh-CN-XiaoyiNeural", "+6%", "+2Hz",
     "楼道里先安静一点。有话好好说，别一直站在门口。"),
)


async def synth(name, voice, rate, pitch, text):
    mp3 = HERE / (Path(name).stem + ".mp3")
    wav = HERE / name
    await edge_tts.Communicate(text, voice, rate=rate, pitch=pitch).save(str(mp3))
    subprocess.check_call([
        "ffmpeg", "-loglevel", "error", "-y", "-i", str(mp3),
        "-af", "apad=pad_dur=0.15",
        "-ar", "24000", "-ac", "1", "-sample_fmt", "s16",
        str(wav),
    ])
    mp3.unlink()


async def main():
    for item in VOICES:
        await synth(*item)
        print(item[0])


if __name__ == "__main__":
    asyncio.run(main())
