#!/usr/bin/env bash
set -euo pipefail

script_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
repo_root="$(cd -- "$script_dir/.." && pwd)"
engine="${CONTAINER_ENGINE:-podman}"
image="${LINUX_IMAGE:-tarif-electricite-fr-ha-test}"

case "$engine" in
    podman|docker) ;;
    *)
        echo "CONTAINER_ENGINE must be either 'podman' or 'docker'." >&2
        exit 1
        ;;
esac

if ! command -v "$engine" >/dev/null 2>&1; then
    echo "Container engine '$engine' was not found. Install Podman or set CONTAINER_ENGINE=docker." >&2
    exit 1
fi

echo "Building the shared Home Assistant/pytest image as $image..."
build_context="$(mktemp -d)"
trap 'rm -rf "$build_context"' EXIT
cp "$script_dir/Dockerfile" "$script_dir/requirements_dev.txt" "$repo_root/requirements_test.txt" "$build_context/"

"$engine" build \
    --file "$build_context/Dockerfile" \
    --tag "$image" \
    "$build_context"
