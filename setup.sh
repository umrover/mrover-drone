#!/usr/bin/env bash

set -Eueo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "${SCRIPT_DIR}"

OS="$(uname -s)"

echo "=========================================="
echo "  MROVER Drone Setup ($OS)"
echo "=========================================="

echo "[1/6] Updating Git submodules..."
git submodule update --init --recursive

echo "[2/6] Setting up Pixi environment..."
if ! command -v pixi >/dev/null 2>&1; then
    echo "Pixi not found, installing..."
    curl -fsSlL https://pixi.sh/install.sh | bash
    export PATH="$HOME/.pixi/bin:$PATH"
fi
pixi install --locked

echo "[3/6] Installing MAVROS GeographicLib datasets..."
pixi run ./scripts/install_geographiclib_datasets.sh

echo "[4/6] Installing PX4 system dependencies..."
if [ "$OS" = "Darwin" ]; then
    bash ./deps/PX4-Autopilot/Tools/setup/macos.sh
else
    bash ./deps/PX4-Autopilot/Tools/setup/ubuntu.sh --no-nuttx
fi

echo "[5/6] Building PX4 SITL..."
pushd ./deps/PX4-Autopilot
export CMAKE_POLICY_VERSION_MINIMUM=3.5
pixi run make px4_sitl_default
popd

echo "[6/6] Symlinking Gazebo worlds..."
if [ -f "./scripts/symlink_world.sh" ] && [ -f "./drone_sim/worlds/mdrs_terrain.sdf" ]; then
    ./scripts/symlink_world.sh mdrs_terrain
fi

echo "========================================================="
echo "  Setup Complete! "
echo "  Run 'pixi shell' or prefix commands with 'pixi run'."
echo "========================================================="
