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

# collect ROS2 packages only
base_paths=()
for dir in "${SCRIPT_DIR}"/*; do
    [ -f "${dir}/package.xml" ] && base_paths+=("$dir")
done
for dir in "${SCRIPT_DIR}"/deps/*; do
    [ -d "$dir" ] || continue
    [ "$(basename "$dir")" = "PX4-Autopilot" ] && continue
    base_paths+=("$dir")
done

echo "[2/6] Installing system dependencies..."
if [ "$OS" = "Darwin" ]; then
    if ! command -v brew >/dev/null 2>&1; then
        echo "Error: Homebrew is required on macOS (https://brew.sh)."
        exit 1
    fi
    # older macos versions use bash 3.2 (globstar can't be used in style.sh)
    # installing bash to get 5.x
    brew install bash ninja ccache clang-format shellcheck geographiclib
else
    sudo apt-get update
    sudo apt-get install -y \
        ninja-build \
        ccache \
        clang-format-18 \
        shellcheck \
        geographiclib-tools \
        python3-rosdep \
        python3-pip
fi

echo "Creating Python virtual env..."
if [ ! -d "${SCRIPT_DIR}/.venv" ]; then
    python3 -m venv --system-site-packages "${SCRIPT_DIR}/.venv"
fi
# shellcheck source=/dev/null
source "${SCRIPT_DIR}/.venv/bin/activate"

pip install --upgrade pip
pip install ruff==0.17.5 mypy==1.11.2

echo "[3/6] Installing MAVROS GeographicLib datasets..."
if ! command -v geographiclib-get-geoids >/dev/null 2>&1 && ! command -v geographiclib-datasets-download >/dev/null 2>&1; then
    echo "Error: GeographicLib dataset installer not found."
    exit 1
fi
chmod +x ./scripts/install_geographiclib_datasets.sh
if [ "$OS" = "Darwin" ]; then
    ./scripts/install_geographiclib_datasets.sh
else
    sudo ./scripts/install_geographiclib_datasets.sh
fi

echo "[4/6] Installing rosdep..."
if [ "$OS" = "Darwin" ]; then
    echo "Skipping apt/rosdep on macOS."
else
    if [ ! -f "/etc/ros/rosdep/sources.list.d/20-default.list" ]; then
        sudo rosdep init
    fi
    rosdep update
    # turn off u flag because setup.bash has some unset values
    set +u
    # shellcheck source=/dev/null
    source /opt/ros/jazzy/setup.bash
    set -u
    rosdep install --from-paths "${base_paths[@]}" --ignore-src -r -y
fi

echo "[5/6] Installing PX4 toolchain & building SITL..."
if [ "$OS" = "Darwin" ]; then
    bash ./deps/PX4-Autopilot/Tools/setup/macos.sh
    pip install -r ./deps/PX4-Autopilot/Tools/setup/requirements.txt || true
else
    bash ./deps/PX4-Autopilot/Tools/setup/ubuntu.sh
fi

pushd ./deps/PX4-Autopilot
export CMAKE_POLICY_VERSION_MINIMUM=3.5
make px4_sitl_default
popd

echo "[6/6] Symlinking Gazebo worlds..."
chmod +x ./scripts/symlink_world.sh
./scripts/symlink_world.sh mdrs_terrain

echo "=========================================="
echo "  Setup Complete! "
echo "=========================================="
