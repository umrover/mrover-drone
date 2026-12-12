#!/usr/bin/env bash
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

# ensure tree is installed
if ! command -v tree >/dev/null 2>&1; then
    echo "Error: 'tree' command not found. Install with: sudo apt install tree (or brew install tree)"
    exit 1
fi

# output header
cat "$REPO_ROOT/docs/README_header.md" > "$REPO_ROOT/README.md"

# append annotated tree block
echo -e "\n## Repository Structure\n\`\`\`text" >> "$REPO_ROOT/README.md"

# generate tree, replace abs path on line 1 with 'mrover_drone/', and delete summary count on last line
python3 - "$REPO_ROOT" <<'EOF' >> "$REPO_ROOT/README.md"
import subprocess
import sys
import re
import os

# ensure same locale sorting on laptop/github actions
env = os.environ.copy()
env["LC_ALL"] = "C.UTF-8"

repo_root = sys.argv[1]

desc = {
    "deps": "Git submodules",
    "drone": "Offboard / setpoint tracking demos",
    "drone_fc": "Flight controller interface & RTK receiver",
    "drone_gs": "Ground station & MAVROS/SITL launch files",
    "drone_sim": "Gazebo Harmonic simulation worlds & launch files",
    "scripts": "Setup and operational utility scripts",
    "drone_gs.launch.py": "Field ground station launch (MAVROS + RTK receiver)",
    "mavros.launch.py": "MAVROS node (field & SITL)",
    "px4_sitl.launch.py": "PX4 SITL + Gazebo launcher",
    "qgc.launch.py": "Portable QGroundControl launcher",
    "sitl.launch.py": "Combined SITL stack (uXRCE + MAVROS + PX4 + QGC)",
    "uXRCE.launch.py": "Micro-XRCE-DDS Agent launcher",
    "px4_sitl_gz_ros2.launch.py": "PX4 SITL + Gazebo Harmonic + ROS 2 launch",
    "mdrs_terrain.sdf": "1:1 USGS MDRS terrain with 2K PBR textures",
    "terrain": "Visual (.glb), decimated collision (.glb), and PBR textures",
    "rtk_gs_replay.py": "Base-station UDP relay for RTCM corrections",
    "symlink_world.sh": "Symlinks Gazebo worlds & terrain into PX4-Autopilot",
    "install_geographiclib_datasets.sh": "Downloads required MAVROS geoid datasets",
    "build.sh": "Build ROS 2 workspace packages",
    "setup.sh": "Environment & dependency setup",
    "style.sh": "Code formatting / linting",
    "Drone System Architecture.png": "System architecture diagram",
    "Electrical Wiring Diagram.png": "Electrical wiring diagram",
}

cmd = ["tree", "-L", "3", "-I", "build|install|log|.venv|.git|.cache|.vscode|compile_commands.json|deps|~", "--dirsfirst", repo_root]
raw_lines = subprocess.check_output(cmd, text=True, env=env).splitlines()

# replace line 1 with mrover_drone/ and strip the summary line at the end
lines = ["mrover_drone/"] + [l for l in raw_lines[1:-1] if l.strip()]
target_col = 50

for line in lines:
    # Strip any leading tree characters, pipes, dashes, regular spaces, and non-breaking spaces
    clean_item = re.sub(r'^[\s│├└─\xa0]+', '', line).strip()

    comment = desc.get(clean_item, "")
    
    if comment:
        pad = max(1, target_col - len(line))
        print(f"{line}{' ' * pad}# {comment}")
    else:
        print(line)
EOF

echo -e "\`\`\`\n" >> "$REPO_ROOT/README.md"

# append footer
cat "$REPO_ROOT/docs/README_footer.md" >> "$REPO_ROOT/README.md"

echo "README.md refreshed!"
