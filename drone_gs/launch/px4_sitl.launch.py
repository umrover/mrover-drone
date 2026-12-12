"""
Launch File for the PX4
"""

import os

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, ExecuteProcess
from launch.substitutions import LaunchConfiguration


def _find_px4_dir() -> str:
    if os.environ.get("PX4_HOME"):
        return os.environ["PX4_HOME"]

    # walk up from this file to handle symlink and colcon build
    # __file__ is different when symlinking vs colcon building
    curr = os.path.dirname(os.path.realpath(__file__))
    for _ in range(6):
        for rel in ("deps/PX4-Autopilot", "src/mrover_drone/deps/PX4-Autopilot"):
            candidate = os.path.join(curr, rel)
            if os.path.isdir(candidate):
                return candidate
        curr = os.path.dirname(curr)

    return os.path.expanduser("~/ros2_ws/src/mrover_drone/deps/PX4-Autopilot")


def generate_launch_description() -> LaunchDescription:
    world_arg = DeclareLaunchArgument(
        "world",
        default_value="mdrs_terrain",
        description="Gazebo world name (without .sdf)",
    )
    px4_dir_arg = DeclareLaunchArgument(
        "px4_dir",
        default_value=_find_px4_dir(),
        description="Path to PX4-Autopilot directory",
    )

    px4_sitl = ExecuteProcess(
        cmd=["make", "px4_sitl", "gz_x500"],
        cwd=LaunchConfiguration("px4_dir"),
        additional_env={"PX4_GZ_WORLD": LaunchConfiguration("world")},
        output="screen",
    )

    return LaunchDescription([world_arg, px4_dir_arg, px4_sitl])
