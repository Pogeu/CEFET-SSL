#!/bin/sh
set -eu

Xvfb :99 -screen 0 1280x1024x24 -nolisten tcp -ac >/tmp/cefet-webots-xvfb.log 2>&1 &
xvfb_pid=$!
attempt=0
while [ ! -S /tmp/.X11-unix/X99 ]; do
  attempt=$((attempt + 1))
  if [ "$attempt" -ge 50 ]; then
    cat /tmp/cefet-webots-xvfb.log >&2
    kill "$xvfb_pid" 2>/dev/null || true
    exit 1
  fi
  sleep 0.1
done

export DISPLAY=:99
exec webots --stdout --stderr --batch --mode=fast /workspace/simulador/webots/worlds/cefet_ssl.wbt
