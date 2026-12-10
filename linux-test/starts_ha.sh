#!/usr/bin/env bash
set -euo pipefail

repo_root=/workspace
config_dir="$repo_root/linux-test/config"

mkdir -p "$config_dir"
if [[ ! -f "$config_dir/configuration.yaml" ]]; then
    cat >"$config_dir/configuration.yaml" <<'YAML'
default_config:
YAML
fi

# Expose this checkout as a custom integration without copying it into the
# Home Assistant config directory. Changes to Python files take effect after
# restarting Home Assistant.
export PYTHONPATH="$repo_root/custom_components${PYTHONPATH:+:$PYTHONPATH}"

exec hass --config "$config_dir" --debug
