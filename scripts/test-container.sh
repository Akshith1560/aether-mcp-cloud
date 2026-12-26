#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
docker build "$@" -t aether-mcp:local apps/mcp-server-py
export AETHER_KEY_HASH
AETHER_KEY_HASH=$(openssl rand -hex 32 | sha256sum | cut -d' ' -f1)
container=$(docker run --detach --read-only --cap-drop ALL --security-opt no-new-privileges \
  --env AETHER_KEY_HASH --env AETHER_ORIGIN=https://test.example.org \
  --env AETHER_CALLBACKS=http://127.0.0.1:8421/callback aether-mcp:local)
trap 'docker rm -f "$container" >/dev/null' EXIT
docker exec -i "$container" python - <<'PY'
import os
import time
from http.client import HTTPConnection

assert os.getuid() != 0
for attempt in range(30):
    try:
        client = HTTPConnection("127.0.0.1", 8000, timeout=3)
        client.request("GET", "/readyz")
        assert client.getresponse().status == 204
        break
    except ConnectionRefusedError:
        time.sleep(1)
else:
    raise RuntimeError("Container did not become ready")
client.close()
client.request("POST", "/mcp", body=b"{}", headers={"Host": "test.example.org"})
assert client.getresponse().status == 401
print("Container ready. Unauthenticated MCP request rejected.")
PY
