#!/usr/bin/env python3
import os
import shutil

import launch.logging
from launch import LaunchDescription
from launch.actions import (
    DeclareLaunchArgument,
    ExecuteProcess,
    RegisterEventHandler,
    SetEnvironmentVariable,
    TimerAction,
)
from launch.event_handlers import OnProcessExit
from launch.substitutions import LaunchConfiguration


def _find_repo_root() -> str:
    curr = os.path.dirname(os.path.realpath(__file__))
    for _ in range(6):
        if os.path.isdir(os.path.join(curr, "drone_sim")) and os.path.isdir(os.path.join(curr, "deps")):
            return curr

        candidate = os.path.join(curr, "src", "mrover_drone")
        if os.path.isdir(os.path.join(candidate, "drone_sim")):
            return candidate

        curr = os.path.dirname(curr)
    return os.path.expanduser("~/ros2_ws/src/mrover_drone")


def _find_qgc_appimage():
    # check macOS .app install locations
    for mac_path in (
        "/Applications/QGroundControl.app/Contents/MacOS/QGroundControl",
        os.path.expanduser("~/Applications/QGroundControl.app/Contents/MacOS/QGroundControl"),
    ):
        if os.path.isfile(mac_path):
            return mac_path

    for name in ("QGroundControl", "QGroundControl.AppImage"):
        found = shutil.which(name)
        if found:
            return found

    for rel_path in (
        "Applications/QGroundControl.AppImage",
        "Desktop/QGroundControl.AppImage",
        "Downloads/QGroundControl.AppImage",
        "QGroundControl.AppImage",
    ):
        full_path = os.path.expanduser(f"~/{rel_path}")
        if os.path.isfile(full_path):
            return full_path

    return None


def generate_launch_description():
    # Launch configurations
    sim_model = LaunchConfiguration("sim_model")
    world = LaunchConfiguration("world")
    verbose_sim = LaunchConfiguration("verbose")

    repo_root = _find_repo_root()
    px4_dir = os.getenv("PX4_HOME", os.path.join(repo_root, "deps", "PX4-Autopilot"))

    existing_gz_path = os.environ.get("GZ_SIM_RESOURCE_PATH", "")
    resource_paths = os.pathsep.join(
        p
        for p in [
            existing_gz_path,
            os.path.join(px4_dir, "Tools/simulation/gz/models"),
            os.path.join(px4_dir, "Tools/simulation/gz/worlds"),
            os.path.join(repo_root, "drone_sim/worlds"),
            os.path.join(repo_root, "drone_sim/models"),
        ]
    )

    # Environment variables
    env_actions = [
        SetEnvironmentVariable("PX4_SYS_AUTOSTART", "4001"),
        SetEnvironmentVariable("PX4_SIM_MODEL", sim_model),
        SetEnvironmentVariable("PX4_GZ_MODEL", sim_model),
        SetEnvironmentVariable("PX4_GZ_WORLD", world),
        SetEnvironmentVariable("PX4_SITL_WORLD", world),
        SetEnvironmentVariable("PX4_HOME", px4_dir),
        SetEnvironmentVariable("VERBOSE_SIM", verbose_sim),
        SetEnvironmentVariable("GZ_SIM_RESOURCE_PATH", resource_paths),
    ]

    symlink_world = ExecuteProcess(
        cmd=[os.path.join(repo_root, "scripts", "symlink_world.sh"), world],
        output="screen",
    )

    # PX4 SITL process
    px4_process = ExecuteProcess(
        cmd=["make", "px4_sitl", sim_model],
        cwd=px4_dir,
        output="screen",
    )

    # Start ROS 2 <-> PX4 bridge (MicroXRCE Agent)
    rtps_agent = TimerAction(
        period=5.0,
        actions=[ExecuteProcess(cmd=["MicroXRCEAgent", "udp4", "-p", "8888"], cwd=px4_dir, output="screen")],
    )

    def _on_symlink_exit(event, context):
        if event.returncode != 0:
            launch.logging.get_logger("px4_sitl_gz_ros2").error(
                f"symlink_world.sh failed with exit code {event.returncode}; skipping PX4 launch."
            )
            return []
        return [px4_process, rtps_agent]

    start_after_symlink = RegisterEventHandler(
        OnProcessExit(
            target_action=symlink_world,
            on_exit=_on_symlink_exit,
        )
    )

    # Launch arguments
    actions = [
        DeclareLaunchArgument("sim_model", default_value="gz_x500"),
        DeclareLaunchArgument("world", default_value="mdrs_terrain"),
        DeclareLaunchArgument("verbose", default_value="1"),
        *env_actions,
        symlink_world,
        start_after_symlink,
    ]

    qgc_path = _find_qgc_appimage()
    if qgc_path:
        actions.append(ExecuteProcess(cmd=[qgc_path], output="screen"))

    return LaunchDescription(actions)
