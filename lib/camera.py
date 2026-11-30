"""Камера: создание, ключи, Track To, шум «ручной камеры», DOF."""
import math

import bpy
from mathutils import Vector


def _set_interp(obj, interp="BEZIER", handle="AUTO_CLAMPED"):
    ad = obj.animation_data
    if not ad or not ad.action:
        return
    for fc in ad.action.fcurves:
        for kp in fc.keyframe_points:
            kp.interpolation = interp
            kp.handle_left_type = kp.handle_right_type = handle


def add(name, lens=50.0, location=(0, -5, 1.5), target=None, clip=(0.01, 1000.0),
        sensor=36.0, ortho_scale=None):
    """Камера CAM_SNNN. target — объект или точка (создаётся Empty TGT_<name>)."""
    cd = bpy.data.cameras.new(name)
    cd.lens = lens
    cd.sensor_width = sensor
    cd.clip_start, cd.clip_end = clip
    if ortho_scale:
        cd.type = "ORTHO"
        cd.ortho_scale = ortho_scale
    cam = bpy.data.objects.new(name, cd)
    bpy.context.scene.collection.objects.link(cam)
    cam.location = location
    bpy.context.scene.camera = cam
    if target is not None:
        track(cam, target)
    return cam


def target_empty(name, location=(0, 0, 0)):
    e = bpy.data.objects.new(name, None)
    e.empty_display_size = 0.2
    e.location = location
    bpy.context.scene.collection.objects.link(e)
    return e


def track(cam, target):
    if not isinstance(target, bpy.types.Object):
        target = target_empty(f"TGT_{cam.name}", target)
    c = cam.constraints.new("TRACK_TO")
    c.target = target
    c.track_axis = "TRACK_NEGATIVE_Z"
    c.up_axis = "UP_Y"
    return target


def look_at(obj, point):
    d = Vector(point) - obj.location
    obj.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()


def keys(obj, frames_locs, target=None, interp="BEZIER", handle="AUTO_CLAMPED"):
    """[(кадр, (x,y,z)), ...] — ключи позиции. target — Track To (объект или точка)."""
    for f, loc in frames_locs:
        obj.location = loc
        obj.keyframe_insert("location", frame=f)
    if target is not None:
        track(obj, target)
    _set_interp(obj, interp, handle)


def key_prop(idblock, path, frames_vals, index=-1, interp="BEZIER", handle="AUTO_CLAMPED"):
    """Ключи любого свойства: key_prop(cam.data, 'lens', [(1,35),(100,50)])."""
    for f, v in frames_vals:
        if index >= 0:
            getattr(idblock, path)[index] = v
            idblock.keyframe_insert(path, index=index, frame=f)
        else:
            if isinstance(v, (tuple, list)):
                setattr(idblock, path, v)
            else:
                # поддержка custom property: path вида '["mood"]'
                if path.startswith('["'):
                    idblock[path[2:-2]] = v
                else:
                    setattr(idblock, path, v)
            idblock.keyframe_insert(path, frame=f)
    ad = idblock.animation_data
    if ad and ad.action:
        for fc in ad.action.fcurves:
            if fc.data_path == path:
                for kp in fc.keyframe_points:
                    kp.interpolation = interp
                    kp.handle_left_type = kp.handle_right_type = handle


def _noise_on(obj, path, n, strength, scale, phase_seed=0):
    """Noise-модификатор на F-кривых delta-канала (основные ключи не трогаем)."""
    for i in range(n):
        obj.keyframe_insert(path, index=i, frame=1)
    for fc in obj.animation_data.action.fcurves:
        if fc.data_path == path:
            m = fc.modifiers.new("NOISE")
            m.strength = strength
            m.scale = scale
            m.phase = 13.7 * (fc.array_index + 1) + phase_seed


def handheld(cam, loc=0.005, rot_deg=0.3, scale=40.0, seed=0):
    """Шум «ручной камеры»: на delta_location / delta_rotation_euler."""
    if loc > 0:
        _noise_on(cam, "delta_location", 3, loc * 2, scale, seed)
    if rot_deg > 0:
        _noise_on(cam, "delta_rotation_euler", 3, math.radians(rot_deg) * 2, scale, seed + 5)


def shake(cam, frame, length=6, amp_deg=1.5, amp_loc=0.02):
    """Короткий рывок (удар) по ключам на delta-каналах."""
    import random
    rnd = random.Random(frame)
    for k in range(length + 1):
        f = frame + k
        fall = 1 - k / length
        cam.delta_rotation_euler = [math.radians(rnd.uniform(-amp_deg, amp_deg) * fall) for _ in range(3)]
        cam.delta_location = [rnd.uniform(-amp_loc, amp_loc) * fall for _ in range(3)]
        cam.keyframe_insert("delta_rotation_euler", frame=f)
        cam.keyframe_insert("delta_location", frame=f)
    cam.delta_rotation_euler = (0, 0, 0)
    cam.delta_location = (0, 0, 0)
    cam.keyframe_insert("delta_rotation_euler", frame=frame - 1)
    cam.keyframe_insert("delta_location", frame=frame - 1)


def dof(cam, focus=None, fstop=2.0, distance=None):
    """DOF: focus — объект (фокус следует за ним) или None + distance."""
    d = cam.data.dof
    d.use_dof = True
    d.aperture_fstop = fstop
    if isinstance(focus, bpy.types.Object):
        d.focus_object = focus
    elif distance is not None:
        d.focus_distance = distance
    return d
