#!/usr/bin/env python3
"""生成本片的参考音频。不调用 HappyWan，不生成镜头视频。

发音两条用英语神经语音把 self、bug 各说三遍。
声线用不同的中文神经语音各说一句片外的话，只给音色，不给剧情。
SELF 没有合适的成年男声，这里不生成。见同目录说明.md。
"""

import asyncio
import subprocess
from pathlib import Path

import edge_tts

HERE = Path(__file__).resolve().parent

# 片外的句子。不要换成剧本台词，避免生成时把参考句念进成片。
VOICES = (
    ("声线-部门总.wav", "zh-CN-YunyangNeural", "-12%", "-4Hz",
     "这份单子先放着。我看完再答复，现在不用展开。"),
    ("声线-技术员.wav", "zh-CN-YunxiNeural", "+8%", "+3Hz",
     "我把刚收到的情况带来了。你看一眼，我在旁边等。"),
    ("声线-视频会议老板.wav", "zh-TW-YunJheNeural", "-10%", "-4Hz",
     "各位先听我说完。这件事要有个明确的安排。"),
    ("声线-峰哥.wav", "zh-CN-YunjianNeural", "+8%", "+0Hz",
     "你听好了。这件事没有那么复杂。看清楚，就按这个走。"),
)

PRON = (
    ("发音-SELF.wav", "en-US-EricNeural", "-5%", "+0Hz", "self. self. self."),
    ("发音-BUG.wav", "en-US-EricNeural", "-5%", "+0Hz", "bug. bug. bug."),
)


async def synth(name, voice, rate, pitch, text):
    mp3 = HERE / (Path(name).stem + ".mp3")
    wav = HERE / name
    await edge_tts.Communicate(text, voice, rate=rate, pitch=pitch).save(str(mp3))
    # 16-bit PCM WAV。末尾留 0.15 秒，避免最后一个辅音被切掉。
    subprocess.check_call([
        "ffmpeg", "-y", "-v", "error", "-i", str(mp3),
        "-af", "apad=pad_dur=0.15",
        "-ac", "1", "-ar", "24000", "-c:a", "pcm_s16le", str(wav),
    ])
    mp3.unlink()
    return wav


async def main():
    jobs = []
    for item in VOICES + PRON:
        jobs.append(synth(*item))
    made = await asyncio.gather(*jobs)
    for wav in made:
        print(wav.name)


if __name__ == "__main__":
    asyncio.run(main())
