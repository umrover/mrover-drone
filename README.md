# MRover Drone (`mrover_drone`)

ROS 2 Jazzy + PX4 + Gazebo Harmonic software stack for the MRover drone. Check out the wiki for setup and deployment.

## Repository Structure

```text
mrover_drone/
├── deps/                        # Git submodules (PX4-Autopilot, px4_msgs, Micro-XRCE-DDS-Agent, px4-ros2-interface-lib)
├── drone/                       # Offboard / setpoint tracking demos (C++)
├── drone_fc/                    # Flight controller interface & RTK receiver (`HeartbeatNode`, `rtk_receiver_node`)
├── drone_gs/                    # Ground station & MAVROS/SITL launch files
│   └── launch/
│       ├── drone_gs.launch.py   # Field ground station launch (MAVROS + RTK receiver)
│       ├── mavros.launch.py     # MAVROS node (field & SITL)
│       ├── px4_sitl.launch.py   # PX4 SITL + Gazebo launcher
│       ├── qgc.launch.py        # Portable QGroundControl launcher
│       ├── sitl.launch.py       # Combined SITL stack (uXRCE + MAVROS + PX4 + QGC)
│       └── uXRCE.launch.py      # Micro-XRCE-DDS Agent launcher
├── drone_sim/                   # Gazebo Harmonic simulation worlds & launch files
│   ├── launch/
│   │   └── px4_sitl_gz_ros2.launch.py
│   └── worlds/
│       ├── mdrs_terrain.sdf     # 1:1 USGS MDRS terrain with 2K PBR textures
│       └── terrain/             # Visual (.glb), decimated collision (.glb), and PBR textures
├── scripts/
│   ├── build_deps.sh
│   ├── gnss_converter.py
│   ├── install_geographiclib_datasets.sh
│   ├── rtk_gs_replay.py         # Base-station UDP relay for RTCM corrections
│   ├── save_video.py
│   ├── setup_rtk_net.sh         # Static Ethernet IP helper for drone & base laptops
│   └── symlink_world.sh         # Symlinks Gazebo worlds & terrain assets into PX4-Autopilot
├── build.sh                     # Build ROS 2 workspace packages
├── setup.sh                     # Environment & dependency setup
├── style.sh                     # Code formatting / linting
├── Drone System Architecture.png
└── Electrical Wiring Diagram.png
```
