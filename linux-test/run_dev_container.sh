#!/usr/bin/env bash
set -euo pipefail

script_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
repo_root="$(cd -- "$script_dir/.." && pwd)"
engine="${CONTAINER_ENGINE:-podman}"
image="${LINUX_IMAGE:-tarif-electricite-fr-ha-test}"
port="${LINUX_DEV_PORT:-9124}"

if [[ ! "$port" =~ ^[0-9]+$ ]] || ((port < 1 || port > 65535)); then
    echo "LINUX_DEV_PORT must be a port number between 1 and 65535." >&2
    exit 1
fi

bash "$script_dir/build.sh"

volume_suffix=""
if [[ -e /sys/fs/selinux ]]; then
    volume_suffix=":z"
fi

run_args=(
    run --rm -it
    --publish "127.0.0.1:${port}:8123"
    --volume "${repo_root}:/workspace${volume_suffix}"
    --workdir /workspace
)

if [[ "$engine" == podman ]]; then
    run_args+=(--userns=keep-id:uid=1000,gid=1000)
fi

echo "Starting Home Assistant at http://localhost:${port} (Ctrl+C to stop)."
"$engine" "${run_args[@]}" "$image" \
    bash /workspace/linux-test/starts_ha.sh
