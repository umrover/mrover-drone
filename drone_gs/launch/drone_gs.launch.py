"""
Top Level Launch File for the Ground Station
"""

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare


def generate_launch_description() -> LaunchDescription:
    fcu_url_arg = DeclareLaunchArgument("fcu_url", default_value="/dev/ttyUSB0:57600")
    gcs_url_arg = DeclareLaunchArgument("gcs_url", default_value="udp://@127.0.0.1:14550")

    mavros = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            [PathJoinSubstitution([FindPackageShare("drone_gs"), "launch", "mavros.launch.py"])]
        ),
        launch_arguments={
            "fcu_url": LaunchConfiguration("fcu_url"),
            "gcs_url": LaunchConfiguration("gcs_url"),
        }.items(),
    )

    rtk_receiver = Node(
        package="drone_fc",
        executable="rtk_receiver_node",
        name="rtk_receiver_node",
        parameters=[{"rtcm_topic": "/mavros/mavros/gps_rtk/send_rtcm"}],
        output="screen",
    )

    return LaunchDescription([fcu_url_arg, gcs_url_arg, mavros, rtk_receiver])
