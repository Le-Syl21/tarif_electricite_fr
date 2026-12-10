#!/usr/bin/env bash
set -euo pipefail

script_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
repo_root="$(cd -- "$script_dir/.." && pwd)"
engine="${CONTAINER_ENGINE:-podman}"
image="${LINUX_TEST_IMAGE:-tarif-electricite-fr-pytest}"

bash "$script_dir/build.sh" tests

volume_suffix=""
if [[ -e /sys/fs/selinux ]]; then
    volume_suffix=":z"
fi

pytest_args=(tests)
if (($# > 0)); then
    pytest_args=("$@")
fi

run_args=(
    run --rm
    --volume "${repo_root}:/workspace${volume_suffix}"
    --workdir /workspace
)

if [[ "$engine" == podman ]]; then
    run_args+=(--userns=keep-id:uid=1000,gid=1000)
fi

echo "Running pytest in a temporary container from $image..."
"$engine" "${run_args[@]}" "$image" \
    python -m pytest -v "${pytest_args[@]}"
