"""
Top Level Launch File for SITL Simulation

Runs mavros, px4_sitl, uXRCE, and QGroundControl
"""

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution
from launch_ros.substitutions import FindPackageShare


def generate_launch_description() -> LaunchDescription:
    world_arg = DeclareLaunchArgument(
        "world",
        default_value="mdrs_terrain",
        description="Gazebo world name",
    )

    mavros = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            [PathJoinSubstitution([FindPackageShare("drone_gs"), "launch", "mavros.launch.py"])]
        ),
        launch_arguments={"fcu_url": "udp://:14550@127.0.0.1:14551"}.items(),
    )

    px4_sitl = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            [PathJoinSubstitution([FindPackageShare("drone_gs"), "launch", "px4_sitl.launch.py"])]
        ),
        launch_arguments={"world": LaunchConfiguration("world")}.items(),
    )

    qgc = IncludeLaunchDescription(
        PythonLaunchDescriptionSource([PathJoinSubstitution([FindPackageShare("drone_gs"), "launch", "qgc.launch.py"])])
    )

    uXRCE = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            [PathJoinSubstitution([FindPackageShare("drone_gs"), "launch", "uXRCE.launch.py"])]
        )
    )

    return LaunchDescription([world_arg, uXRCE, mavros, px4_sitl, qgc])
