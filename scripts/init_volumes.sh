#!/bin/sh
set -eu

# Keep the large immutable model cache fast to initialize: only chown its root.
chown -R 10001:10001 /data /backups
chown 10001:10001 /model-cache
