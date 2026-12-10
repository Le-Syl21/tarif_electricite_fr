#!/usr/bin/env bash
set -euo pipefail

script_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
repo_root="$(cd -- "$script_dir/.." && pwd)"
engine="${CONTAINER_ENGINE:-podman}"
variant="${1:-dev}"

case "$variant" in
    dev)
        requirements_file=requirements_dev.txt
        image="${LINUX_IMAGE:-tarif-electricite-fr-ha-test}"
        ;;
    tests)
        requirements_file=requirements_test.txt
        image="${LINUX_TEST_IMAGE:-tarif-electricite-fr-pytest}"
        ;;
    *)
        echo "Usage: bash linux-test/build.sh [dev|tests]" >&2
        exit 1
        ;;
esac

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

echo "Building the $variant image as $image..."
build_context="$(mktemp -d)"
trap 'rm -rf "$build_context"' EXIT
cp "$script_dir/Dockerfile" "$repo_root/requirements_dev.txt" "$repo_root/requirements_test.txt" "$build_context/"

"$engine" build \
    --file "$build_context/Dockerfile" \
    --build-arg "REQUIREMENTS_FILE=$requirements_file" \
    --tag "$image" \
    "$build_context"
