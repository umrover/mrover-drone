# MRover Drone (`mrover_drone`)

ROS 2 Jazzy + PX4 + Gazebo Harmonic software stack for the MRover drone.

This repository contains ground station telemetry (MAVROS), RTK GPS corrections, waypoint mission launch files, and simulation environments for testing.

## Repository Structure
```text
mrover_drone/
├── docs
│   ├── README_footer.md
│   └── README_header.md
├── drone                                         # Offboard / setpoint tracking demos
│   ├── src
│   │   └── setpoint_tracking_demo.cpp
│   ├── CMakeLists.txt
│   └── package.xml
├── drone_fc                                      # Flight controller interface & RTK receiver
│   ├── include
│   │   └── drone_fc                              # Flight controller interface & RTK receiver
│   ├── src
│   │   └── HeartbeatNode.cpp
│   ├── CMakeLists.txt
│   ├── README.md
│   └── package.xml
├── drone_gs                                      # Ground station & MAVROS/SITL launch files
│   ├── launch
│   │   ├── drone_gs.launch.py                    # Field ground station launch (MAVROS + RTK receiver)
│   │   ├── mavros.launch.py                      # MAVROS node (field & SITL)
│   │   ├── px4_sitl.launch.py                    # PX4 SITL + Gazebo launcher
│   │   ├── qgc.launch.py                         # Portable QGroundControl launcher
│   │   ├── sitl.launch.py                        # Combined SITL stack (uXRCE + MAVROS + PX4 + QGC)
│   │   └── uXRCE.launch.py                       # Micro-XRCE-DDS Agent launcher
│   ├── CMakeLists.txt
│   ├── README.md
│   └── package.xml
├── drone_sim                                     # Gazebo Harmonic simulation worlds & launch files
│   ├── launch
│   │   └── px4_sitl_gz_ros2.launch.py            # PX4 SITL + Gazebo Harmonic + ROS 2 launch
│   ├── resource
│   │   └── drone_sim                             # Gazebo Harmonic simulation worlds & launch files
│   ├── worlds
│   │   ├── terrain                               # Visual (.glb), decimated collision (.glb), and PBR textures
│   │   ├── baylands2.sdf
│   │   └── mdrs_terrain.sdf                      # 1:1 USGS MDRS terrain with 2K PBR textures
│   ├── package.xml
│   ├── setup.cfg
│   └── setup.py
├── scripts                                       # Setup and operational utility scripts
│   ├── gnss_converter.py
│   ├── install_geographiclib_datasets.sh         # Downloads required MAVROS geoid datasets
│   ├── save_video.py
│   ├── symlink_world.sh                          # Symlinks Gazebo worlds & terrain into PX4-Autopilot
│   └── update_readme.sh
├── Drone System Architecture.png                 # System architecture diagram
├── Electrical Wiring Diagram.png                 # Electrical wiring diagram
├── README.md
├── build.sh                                      # Build ROS 2 workspace packages
├── pyproject.toml
├── setup.sh                                      # Environment & dependency setup
└── style.sh                                      # Code formatting / linting
```

## Documentation

Detailed installation guides, simulation setup, and field operations guides are documented in the Mrover Astro Starlight docs.

## Quick start

```bash
./setup.sh
./build.sh
./scripts/symlink_world.sh mdrs_terrain
```

## Contributing

1. Branch off `main` and make your changes.
2. Run `./build.sh` and `./style.sh --fix` before pushing
3. If you add a new package or key scripts, add a short description for them in `scripts/update_readme.sh` (github actions will automatically update the `README.md`)
