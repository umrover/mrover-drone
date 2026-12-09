#!/bin/bash
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DRONE_SIM_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
REPO_ROOT="$(cd "$DRONE_SIM_ROOT/.." && pwd)"

# default to mdrs_terrain if no args passed
WORLD_NAME="${1:-mdrs_terrain}"

# use $PX4_HOME if set
PX4_DIR="${PX4_HOME:-$REPO_ROOT/deps/PX4-Autopilot}"

if [ ! -d "$PX4_DIR/Tools/simulation/gz/worlds" ]; then
    echo "Error: Could not find PX4 worlds directory at: $PX4_DIR/Tools/simulation/gz/worlds"
    echo "Make sure submodules are initialized or export PX4_HOME."
    exit 1
fi

WORLDS_SRC="$DRONE_SIM_DIR/worlds"
WORLDS_DST="$PX4_DIR/Tools/simulation/gz/worlds"

# symlink world SDF file
if [ -f "$WORLDS_SRC/$WORLD_NAME.sdf" ]; then
    ln -sfn "$WORLDS_SRC/$WORLD_NAME.sdf" "$WORLDS_DST/$WORLD_NAME.sdf"
    echo "Symlinked $WORLD_NAME.sdf -> $WORLDS_DST/$WORLD_NAME.sdf"
else
    echo "Error: $WORLDS_SRC/$WORLD_NAME.sdf not found."
    exit 1
fi

if [ -d "$WORLDS_SRC/terrain" ]; then
    if [ -d "$WORLDS_DST/terrain" ] && [ ! -L "$WORLDS_DST/terrain" ]; then
        echo "Warning: $WORLDS_DST/terrain is a real directory, skipping symlink..."
    else
        ln -sfn "$WORLDS_SRC/terrain" "$WORLDS_DST/terrain"
        echo "Symlinked terrain/ -> $WORLDS_DST/terrain"
    fi
fi

echo "Done"
