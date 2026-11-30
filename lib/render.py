"""Сброс сцены, настройки рендера, вывод. Режимы: blocking | preview | final.

Скрипт сцены:
    S = render.begin(12)          # разбор аргументов, сброс, кадры из timing.py
    ...строим сцену...
    render.finish(S)              # рендер по режиму

Аргументы после `--`:
    --mode preview|final|blocking   (синоним: --render)
    --stills            только 3 контрольных кадра (начало, середина, конец)
    --frames A-B        диапазон кадров
    --step N            рендерить каждый N-й кадр (preview по умолчанию 2)
    --no-render         только собрать сцену (и сохранить .blend в shots/)
    --save              сохранить shots/sNNN.blend
"""
import argparse
import sys
from pathlib import Path

import bpy

ROOT = Path(__file__).resolve().parent.parent
FPS = 24

PRESETS = {
    "blocking": dict(res=(960, 540), engine="BLENDER_WORKBENCH", samples=1, step=2),
    "preview": dict(res=(960, 540), engine="BLENDER_EEVEE_NEXT", samples=16, step=2),
    "final": dict(res=(1920, 1080), engine="BLENDER_EEVEE_NEXT", samples=64, step=1),
}
CYCLES_SAMPLES = {"preview": 32, "final": 512}


class Shot:
    """Состояние текущей сцены."""

    def __init__(self, num, args, frames, engine_doc):
        self.num = num
        self.args = args
        self.mode = args.mode
        self.frames = frames
        self.engine_doc = engine_doc  # EEVEE | CYCLES (из документа)
        self.name = f"s{num:03d}" if isinstance(num, int) else str(num)

    @property
    def final(self):
        return self.mode == "final"


def parse_args(argv=None):
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--mode", "--render", dest="mode", default="preview",
                   choices=list(PRESETS))
    p.add_argument("--stills", action="store_true")
    p.add_argument("--frames", default=None)
    p.add_argument("--step", type=int, default=None)
    p.add_argument("--no-render", action="store_true")
    p.add_argument("--save", action="store_true")
    p.add_argument("--out", default=None, help="своя папка вывода")
    a, _ = p.parse_known_args(argv)
    return a


def reset_scene(frames=1):
    """Пустая сцена с базовыми настройками проекта."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.name = "SHOT"
    sc.render.fps = FPS
    sc.frame_start = 1
    sc.frame_end = max(1, int(frames))
    sc.unit_settings.system = "METRIC"
    vs = sc.view_settings
    vs.view_transform = "AgX"
    vs.look = "AgX - Medium High Contrast"
    vs.exposure = 0.0
    sc.render.use_motion_blur = True
    sc.render.motion_blur_shutter = 0.5
    if sc.world is None:
        sc.world = bpy.data.worlds.new("WORLD")
    return sc


def configure(mode, engine_doc="EEVEE", res=None):
    sc = bpy.context.scene
    pr = PRESETS[mode]
    w, h = res or pr["res"]
    r = sc.render
    r.resolution_x, r.resolution_y, r.resolution_percentage = w, h, 100
    use_cycles = engine_doc == "CYCLES" and mode == "final"
    r.engine = "CYCLES" if use_cycles else pr["engine"]
    if r.engine == "BLENDER_EEVEE_NEXT":
        e = sc.eevee
        e.taa_render_samples = pr["samples"]
        e.use_shadows = True
        e.use_volumetric_shadows = True
        e.volumetric_tile_size = "8" if mode == "preview" else "4"
        e.volumetric_samples = 32 if mode == "preview" else 96
        e.use_raytracing = mode == "final"
        e.use_gtao = True
        e.motion_blur_steps = 1 if mode == "preview" else 2
        e.clamp_surface_indirect = 10.0
    elif r.engine == "CYCLES":
        c = sc.cycles
        c.device = "CPU"
        c.samples = CYCLES_SAMPLES[mode]
        c.use_denoising = True
        c.use_adaptive_sampling = True
        c.max_bounces = 8
        c.volume_bounces = 1
    elif r.engine == "BLENDER_WORKBENCH":
        sh = sc.display.shading
        sh.light = "STUDIO"
        sh.color_type = "MATERIAL"
        r.use_motion_blur = False
    img = r.image_settings
    img.file_format = "PNG"
    img.color_mode = "RGB"
    img.color_depth = "16" if mode == "final" else "8"
    img.compression = 15


def begin(num, frames=None):
    """Начало скрипта сцены. num — номер сцены (int) или строка для служебных сцен."""
    args = parse_args()
    engine_doc = "EEVEE"
    if isinstance(num, int):
        from lib import timing
        s = timing.scene(num)
        frames = frames or s["frames"]
        engine_doc = s["engine"]
    reset_scene(frames or 1)
    configure(args.mode, engine_doc)
    return Shot(num, args, frames or 1, engine_doc)


def out_dir(S):
    if S.args.out:
        return Path(S.args.out)
    sub = "final" if S.final else "preview"
    return ROOT / "render" / sub / S.name


def control_frames(S):
    sc = bpy.context.scene
    a, b = sc.frame_start, sc.frame_end
    return sorted({a, (a + b) // 2, b})


def render_still(path, frame=None):
    sc = bpy.context.scene
    if frame is not None:
        sc.frame_set(frame)
    sc.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)


def finish(S):
    sc = bpy.context.scene
    if S.args.save or S.args.no_render:
        (ROOT / "shots").mkdir(exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=str(ROOT / "shots" / f"{S.name}.blend"))
    if S.args.no_render:
        return
    od = out_dir(S)
    if S.args.stills:
        d = od / "stills"
        d.mkdir(parents=True, exist_ok=True)
        for f in control_frames(S):
            render_still(d / f"{f:04d}.png", f)
            print(f"[render] still {d}/{f:04d}.png")
        return
    od.mkdir(parents=True, exist_ok=True)
    if S.args.frames:
        a, b = (int(x) for x in S.args.frames.split("-"))
        sc.frame_start, sc.frame_end = a, b
    sc.frame_step = S.args.step or PRESETS[S.mode]["step"]
    sc.render.filepath = str(od) + "/"
    sc.render.use_overwrite = False      # продолжение с места остановки
    sc.render.use_placeholder = True     # несколько процессов не дублируют кадры
    bpy.ops.render.render(animation=True)
