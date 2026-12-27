"""Reusable camera framing and tracking helpers for toi_engine."""

import bpy
from mathutils import Euler


def make_camera(scene, loc=(0.32, -3.95, 1.12), target=(0.0, 0.0, 0.92), lens=44.0, name="MainCamera"):
    tgt = bpy.data.objects.new(f"{name}_Target", None)
    tgt.location = target
    scene.collection.objects.link(tgt)

    cam_data = bpy.data.cameras.new(name)
    cam_data.lens = lens
    cam_data.clip_start = 0.05
    cam_data.clip_end = 150.0
    cam_obj = bpy.data.objects.new(name, cam_data)
    cam_obj.location = loc
    scene.collection.objects.link(cam_obj)
    scene.camera = cam_obj

    track = cam_obj.constraints.new(type="TRACK_TO")
    track.target = tgt
    track.track_axis = "TRACK_NEGATIVE_Z"
    track.up_axis = "UP_Y"
    return cam_obj, tgt


def set_camera_shot(cam_obj, tgt, loc, target, lens=44.0, roll_deg=0.0):
    cam_obj.location = loc
    tgt.location = target
    cam_obj.data.lens = lens
    if roll_deg != 0.0:
        cam_obj.rotation_euler = Euler((0.0, roll_deg * 0.017453292519943295, 0.0), "XYZ")
