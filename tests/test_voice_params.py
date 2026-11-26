#!/usr/bin/env python
"""每条音色自己的语速/音高（text_input.tts.voice_params）。

背景：`speech_rate` / `pitch` 是全局的 —— 用户把某条音色调到 0.85 后切回另一条，
会连带把那条的档位也改掉（#实测：clear_autoTT 定稿 1.0，clear_autoTT2 定稿 0.85）。

本功能的判据：
  1. 解析：只认 rate/pitch 两个键；越界夹取；坏条目留痕不炸；
  2. 取值：命中的音色用**自己的**档位，没登记的沿用全局（老配置零改动）；
  3. 接线：引擎的 `_speak_kwargs()`（打字腿与 B 模式共用的唯一出口）必须真的被覆盖。
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from vlt.config import _voice_params, voice_tts_overrides      # noqa: E402

PASS = 0
FAIL = 0


def check(name: str, cond: bool, extra: str = "") -> None:
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"  ✓ {name}")
    else:
        FAIL += 1
        print(f"  ✗ {name} {extra}")


print("[1] 解析 text_input.tts.voice_params")
raw = {
    "qwen-audio-3.0-tts-flash-sandv14-aaaa": {"rate": 1.0, "pitch": 1.0},
    "qwen-audio-3.0-tts-flash-sandv18-bbbb": {"rate": 0.85},
    "越界": {"rate": 5.0, "pitch": 0.1},
    "坏值": {"rate": "慢一点", "pitch": None},
    "只有未知键": {"speed": 2},
    "不是带": "x",
}
got = _voice_params(raw)
check("正常的 rate/pitch 全保留", got.get("qwen-audio-3.0-tts-flash-sandv14-aaaa") == {"rate": 1.0, "pitch": 1.0}, str(got))
check("只写 rate 的条目只留 rate", got.get("qwen-audio-3.0-tts-flash-sandv18-bbbb") == {"rate": 0.85}, str(got))
check("越界值被夹到 2.0 / 0.5", got.get("越界") == {"rate": 2.0, "pitch": 0.5}, str(got.get("越界")))
check("非数字的字段被丢掉（条目消失）", "坏值" not in got, str(got))
check("只含未知键的条目被丢掉", "只有未知键" not in got)
check("非映射的条目被丢掉", "不是带" not in got)
check("整段不是映射 → 空表", _voice_params(["nope"]) == {})
check("空配置 → 空表（老配置零改动）", _voice_params(None) == {} and _voice_params("") == {})

print("[2] 按当前音色取覆盖")
cfg = {"voice": "sandv18", "voice_params": {"sandv18": {"rate": 0.85, "pitch": 1.0},
                                            "sandv14": {"rate": 1.0}}}
check("命中 → 返回自己的档位", voice_tts_overrides(cfg) == {"rate": 0.85, "pitch": 1.0}, str(voice_tts_overrides(cfg)))
check("换成另一条 → 拿到另一条", voice_tts_overrides({**cfg, "voice": "sandv14"}) == {"rate": 1.0})
check("没登记的音色 → 空 dict（沿用全局）", voice_tts_overrides({**cfg, "voice": "Tina"}) == {})
check("没有 voice_params 键 → 空 dict", voice_tts_overrides({"voice": "x"}) == {})
check("voice 为空 → 空 dict", voice_tts_overrides({"voice": "", "voice_params": {"a": {"rate": 0.9}}}) == {})

print("[3] 接线：_speak_kwargs() 真的被覆盖")
from vlt.engine import Engine                                     # noqa: E402


class _FakeCfg:
    """只给 _speak_kwargs 需要的那几块，避免真去连服务。"""

    def __init__(self, voice: str) -> None:
        self.session_base = {"api_key": "sk-test", "base_url": "", "workspace_id": ""}
        self.directions = {}
        self.text_input = {"tts": {
            "model": "qwen-audio-3.0-tts-flash",
            "voice": voice,
            "speech_rate": 1.0,
            "pitch": 1.0,
            "voice_params": {
                "voiceA": {"rate": 0.85, "pitch": 0.95},
            },
        }}


def speak_kwargs(voice: str) -> dict:
    eng = Engine.__new__(Engine)                 # 不走 __init__（那要音频设备/线程）
    eng._cfg = _FakeCfg(voice)
    eng._direction = "mine"
    eng._tts_endpoint = None
    return Engine._speak_kwargs(eng)


a = speak_kwargs("voiceA")
check("登记过的音色 → rate/pitch 用自己那份", a.get("speech_rate") == 0.85 and a.get("pitch") == 0.95, str(a))
b = speak_kwargs("Tina")
check("没登记的音色 → 仍是全局 1.0/1.0", b.get("speech_rate") == 1.0 and b.get("pitch") == 1.0, str(b))

print(f"\nPASS={PASS} FAIL={FAIL}")
sys.exit(1 if FAIL else 0)
