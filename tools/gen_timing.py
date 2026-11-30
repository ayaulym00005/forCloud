"""Генерирует lib/timing.py из docs/production.md.

Запуск: python3 tools/gen_timing.py
Проверяет: 104 сцены, непрерывность таймкодов, сумму 1230 с, суммы по актам.
Ассеты по сценам (ASSETS) заданы вручную ниже: документ называет их кодами не везде.
"""
import re, sys, pprint
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOC = ROOT / "docs" / "production.md"
OUT = ROOT / "lib" / "timing.py"
FPS = 24

ACTS = [  # (номер, название, первая, последняя, ожидаемая длительность, с)
    (0, "Хук", 1, 6, 40),
    (1, "Странная луна", 7, 20, 180),
    (2, "Миссия", 21, 34, 180),
    (3, "Посадка", 35, 46, 160),
    (4, "Сквозь лёд", 47, 62, 200),
    (5, "Океан", 63, 76, 160),
    (6, "Дно", 77, 88, 140),
    (7, "Последний сигнал", 89, 96, 90),
    (8, "79 минут спустя", 97, 104, 80),
]

# Коды из библиотеки документа + доп. коды (помечены * в STATUS.md), которых в библиотеке нет.
ASSETS = {
    1: "A-FLY L-OCEAN FX-DUST FX-GODRAY",
    2: "A-FLY",
    3: "L-MCC A-HUM UI-SCREEN IMG-4471",
    4: "L-MCC IMG-4471",
    5: "L-SURF FX-PLUME L-ENC L-SAT L-SPACE",
    6: "FX-PLUME",
    7: "L-SAT L-SPACE A-MOONS",
    8: "L-ENC L-SAT L-SPACE",
    9: "L-ENC L-SPACE",
    10: "A-CAS L-SAT L-SPACE",
    11: "L-ENC FX-PLUME L-SPACE",
    12: "L-ENC FX-PLUME L-SPACE",
    13: "L-ENC",
    14: "L-ENC L-SAT FX-PLUME FX-ERING L-SPACE",
    15: "A-CAS FX-PLUME L-ENC L-SPACE",
    16: "A-GRAIN",
    17: "L-ENC-CUT",
    18: "L-ENC-CUT L-SAT L-SPACE",
    19: "L-ENC FX-PLUME L-SAT L-SPACE",
    20: "A-CAS L-SATCLOUDS FX-REENTRY FX-FRACTURE",
    21: "L-LAB A-FLY A-HUM A-TABLET",
    22: "L-WHITE A-ECHO A-POR A-NEE A-FLY",
    23: "A-FLY A-DRAW A-HAND",
    24: "A-FLY A-DRAW",
    25: "L-PAD A-ROCKET FX-STEAM",
    26: "L-PAD A-ROCKET FX-ENGINE FX-STEAM",
    27: "A-STAGE A-ECHO A-POR L-EARTH L-SPACE",
    28: "L-VENUS A-ECHO A-POR L-SPACE",
    29: "A-ECHO A-POR A-NEE A-FLY L-SPACE",
    30: "A-ECHO A-POR L-SAT L-SPACE",
    31: "A-ECHO A-POR FX-ENGINE L-SAT L-SPACE",
    32: "L-MCC A-HUM UI-SCREEN",
    33: "A-ECHO A-POR L-ENC L-SAT L-SPACE",
    34: "L-ENC L-SURF FX-PLUME L-SPACE",
    35: "A-POR FX-ENGINE L-SURF L-SAT",
    36: "L-SURF",
    37: "L-SURF FX-PLUME",
    38: "L-SURF A-POR FX-PLUME",
    39: "A-POR FX-PLUME",
    40: "A-POR L-SURF L-SAT FX-ICEDUST",
    41: "A-POR L-SURF FX-ICEDUST",
    42: "L-SURF L-SAT L-SPACE",
    43: "L-MCC A-HUM UI-SCREEN",
    44: "A-POR",
    45: "A-POR A-NEE L-SURF FX-HEAT FX-STEAM",
    46: "A-POR A-NEE L-SURF FX-HEAT",
    47: "L-SCHEMA",
    48: "L-SHAFT A-NEE FX-HEAT FX-BUBBLES",
    49: "L-SHAFT A-NEE A-PUCK",
    50: "L-SHAFT",
    51: "L-MCC A-HUM UI-SCREEN",
    52: "L-SHAFT A-NEE",
    53: "L-BRINE A-NEE",
    54: "L-BRINE A-NEE",
    55: "L-SCHEMA FX-CRACK",
    56: "L-SHAFT FX-FRACTURE",
    57: "L-MCC A-HUM UI-SCREEN",
    58: "L-MCC A-HUM",
    59: "L-SHAFT A-NEE A-PUCK",
    60: "L-SCHEMA A-PUCK A-POR A-ECHO FX-SIGNAL",
    61: "L-MCC A-HUM UI-SCREEN",
    62: "L-SHAFT A-NEE",
    63: "L-ICEBASE A-NEE L-OCEAN FX-BUBBLES FX-GODRAY",
    64: "L-MCC A-HUM UI-SCREEN",
    65: "A-NEE A-FLY L-OCEAN FX-BUBBLES",
    66: "A-NEE A-FLY",
    67: "A-FLY A-NEE L-OCEAN FX-BUBBLES",
    68: "A-FLY L-ICEBASE L-OCEAN FX-GODRAY FX-DUST",
    69: "A-FLY L-ICEBASE L-OCEAN FX-GODRAY",
    70: "A-FLY L-OCEAN FX-GODRAY",
    71: "A-FLY L-OCEAN FX-DUST FX-GODRAY",
    72: "A-FLY L-OCEAN",
    73: "A-FLY L-OCEAN L-FLOOR FX-SONAR",
    74: "A-FLY L-OCEAN",
    75: "A-FLY L-OCEAN FX-SHIMMER FX-DUST FX-GODRAY",
    76: "L-FLOOR L-OCEAN FX-GODRAY",
    77: "L-FLOOR A-FLY L-OCEAN FX-DUST FX-SHIMMER FX-GODRAY",
    78: "L-FLOOR A-FLY L-OCEAN FX-GODRAY",
    79: "L-FLOOR FX-SHIMMER",
    80: "L-FLOOR A-FLY",
    81: "A-MICRO",
    82: "A-FLY L-OCEAN",
    83: "A-FLY L-FLOOR L-OCEAN",
    84: "A-FLY L-FLOOR L-OCEAN",
    85: "A-FLY L-FLOOR L-OCEAN",
    86: "L-FLOOR A-FLY L-OCEAN",
    87: "A-FLY L-FLOOR",
    88: "A-FLY L-FLOOR",
    89: "L-FLOOR L-ICEBASE FX-DUST FX-CRACK",
    90: "L-FLOOR A-FLY FX-SHIMMER FX-DUST",
    91: "A-FLY L-FLOOR FX-FRACTURE FX-SPARK",
    92: "A-FLY L-OCEAN",
    93: "A-FLY L-OCEAN FX-RING FX-SIGNAL",
    94: "FX-RING A-NEE A-PUCK L-SCHEMA A-POR L-SURF A-ECHO L-EARTH L-SPACE FX-SIGNAL",
    95: "A-FLY",
    96: "A-FLY L-FLOOR L-OCEAN",
    97: "",
    98: "L-MCC A-HUM IMG-4471",
    99: "L-MCC IMG-4471",
    100: "L-MCC A-HUM A-DRAW",
    101: "REUSE:12",
    102: "L-ENC L-SAT L-SPACE",
    103: "L-ENC FX-PLUME L-SPACE",
    104: "L-OCEAN L-FLOOR A-FLY",
}


def parse():
    t = DOC.read_text(encoding="utf-8")
    hdr = re.compile(r"\*\*С-(\d{3}) · (\d+):(\d\d) · (\d+) с — (.+?)\*\*( \(Cycles\))?")
    body = t[t.index("### Хук (0:00"):t.index("## Полный текст озвучки")]
    blocks = re.split(r"(?=\*\*С-\d{3} ·)", body)[1:]
    vo_sec = t[t.index("## Полный текст озвучки"):t.index("## Музыка и звук")]
    vo = {int(n): s.strip() for n, s in re.findall(
        r"(?:&#91;|\\\[)(\d{3})\\\] (.+?)(?= \\\[\d{3}|\n)", vo_sec)}
    scenes = []
    for b in blocks:
        m = hdr.match(b)
        n = int(m.group(1))
        tr = re.search(r"- Переход: (.+)", b)
        titr = re.search(r"- Титр: (.+)", b)
        act = next(a[0] for a in ACTS if a[2] <= n <= a[3])
        scenes.append(dict(
            num=n, start=int(m.group(2)) * 60 + int(m.group(3)), dur=int(m.group(4)),
            frames=int(m.group(4)) * FPS, title=m.group(5), act=act,
            engine="CYCLES" if m.group(6) else "EEVEE",
            transition=tr.group(1).strip() if tr else "",
            caption=titr.group(1).strip() if titr else "",
            vo=vo.get(n, ""), assets=ASSETS[n].split(),
        ))
    return scenes


def check(scenes):
    errs = []
    if len(scenes) != 104:
        errs.append(f"сцен {len(scenes)}, ожидалось 104")
    cur = 0
    for s in scenes:
        if s["start"] != cur:
            errs.append(f"С-{s['num']:03d}: таймкод {s['start']} с, по сумме {cur} с")
        cur += s["dur"]
    if cur != 1230:
        errs.append(f"сумма {cur} с, ожидалось 1230")
    for a, name, lo, hi, exp in ACTS:
        got = sum(s["dur"] for s in scenes if lo <= s["num"] <= hi)
        if got != exp:
            errs.append(f"акт {a}: {got} с, ожидалось {exp}")
    return errs


def main():
    scenes = parse()
    errs = check(scenes)
    for e in errs:
        print("ОШИБКА:", e)
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(
        '"""Таблица сцен. СГЕНЕРИРОВАНО tools/gen_timing.py из docs/production.md — не править руками."""\n'
        f"FPS = {FPS}\nTOTAL_SEC = 1230\n"
        f"ACTS = {pprint.pformat(ACTS, width=100)}\n\n"
        f"SCENES = {pprint.pformat(scenes, width=110, sort_dicts=False)}\n\n"
        "BY_NUM = {s['num']: s for s in SCENES}\n\n\n"
        "def scene(n):\n    return BY_NUM[n]\n\n\n"
        "def timecode(sec):\n    return f\"{sec // 60}:{sec % 60:02d}\"\n",
        encoding="utf-8")
    print(f"OK: {len(scenes)} сцен, {sum(s['dur'] for s in scenes)} с, "
          f"{sum(s['frames'] for s in scenes)} кадров → {OUT.relative_to(ROOT)}")
    sys.exit(1 if errs else 0)


if __name__ == "__main__":
    main()
