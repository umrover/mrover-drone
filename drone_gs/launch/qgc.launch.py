"""
Launch File for QGroundControl
"""

import os
import shutil

import launch.logging
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, ExecuteProcess, OpaqueFunction
from launch.substitutions import LaunchConfiguration


def _find_qgc() -> str:
    # check macOS .app install locations
    for mac_path in (
        "/Applications/QGroundControl.app/Contents/MacOS/QGroundControl",
        os.path.expanduser("~/Applications/QGroundControl.app/Contents/MacOS/QGroundControl"),
    ):
        if os.path.isfile(mac_path):
            return mac_path

    # check if QGC is on PATH
    for name in ("QGroundControl", "QGroundControl.AppImage"):
        found = shutil.which(name)
        if found:
            return found

    # check common locations
    for rel_path in (
        "Applications/QGroundControl.AppImage",
        "Desktop/QGroundControl.AppImage",
        "QGroundControl.AppImage",
    ):
        full_path = os.path.expanduser(f"~/{rel_path}")
        if os.path.isfile(full_path):
            return full_path

    return ""


def _launch_qgc(context):
    qgc_path = LaunchConfiguration("qgc_path").perform(context)
    if not qgc_path:
        launch.logging.get_logger("qgc").warning("QGroundControl not found; skipping QGC launch.")
        return []
    return [ExecuteProcess(cmd=[qgc_path], output="screen")]


def generate_launch_description() -> LaunchDescription:
    qgc_path_arg = DeclareLaunchArgument(
        "qgc_path",
        default_value=_find_qgc(),
        description="Path to QGroundControl executable or AppImage",
    )

    # opaque delays launching _launch_qgc until launch time so .perform(context) can read resolved string
    return LaunchDescription([qgc_path_arg, OpaqueFunction(function=_launch_qgc)])
