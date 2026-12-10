#!/bin/bash
# Automates static Ethernet IP setup for RTK testing betwen drone laptop and base station laptop.
# Usage: ./scripts/setup_rtk_net.sh <drone|base> [interface]

set -e

ROLE="$1"
IFACE="$2"

# validate role argument
if [ "$ROLE" != "drone" ] && [ "$ROLE" != "base" ]; then
    echo "Usage: $0 <drone|base> [interface]"
    echo "Available interfaces:"
    ip -br a
    exit 1
fi

# auto-detect first wired ethernet interface if not provided
if [ -z "$IFACE" ]; then
    IFACE=$(ip -o link show | awk -F': ' '/^[0-9]+: (en|th)/{print $2; exit}')

    if [ -z "$IFACE" ]; then
        echo "Error: could not auto-detect ethernet interface. pass it explicity:"
        ip -br a
        exit 1
    fi
    echo "Auto-detected ethernet interface: $IFACE"
fi

# verify chosen interface actually exists on this machine
if ! ip link show "$IFACE" >/dev/null 2>&1; then
    echo "Error: interface '$IFACE' not found."
    ip -br a
    exit 1
fi

# assign static IPs
if [ "$ROLE" = "drone" ]; then
    LOCAL_IP="192.168.1.20/24"
    PEER_IP="192.168.1.10"
else
    LOCAL_IP="192.168.1.10/24"
    PEER_IP="192.168.1.20"
fi

echo "Configuring $ROLE laptop ($LOCAL_IP) on $IFACE..."
# remove old IP addresses on this interface
sudo ip addr flush dev "$IFACE"
# assign static address with /24 subnet mask
sudo ip addr add "$LOCAL_IP" dev "$IFACE"
# ensure network interface is enabled/up
sudo ip link set dev "$IFACE" up

# send 2 pings with 1s timeout each
echo "Testing connection to peer ($PEER_IP)..."
if ping -c 2 -W 1 "$PEER_IP" >/dev/null 2>&1; then
    echo "Connected! Peer $PEER_IP is reachable."
else
    echo "Interface configured, but peer $PEER_IP is not reachable yet."
fi
