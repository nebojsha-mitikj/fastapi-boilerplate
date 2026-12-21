#!/usr/bin/env bash
set -euo pipefail

image="${1:-fastapi-boilerplate:local}"
container=""

cleanup() {
    local status=$?
    trap - EXIT
    if [[ -n "$container" ]]; then
        if (( status != 0 )); then
            docker logs "$container" >&2 || true
        fi
        docker rm -f "$container" >/dev/null || status=1
    fi
    exit "$status"
}

trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

# Use only disposable settings, never the host .env or a real database.
container=$(docker run --detach --network none --read-only \
    --tmpfs /tmp:rw,nosuid,nodev,noexec \
    --cap-drop ALL --security-opt no-new-privileges \
    -e NO_PROXY=127.0.0.1,localhost \
    -e APP_ENV=production -e APP_DEBUG=true \
    -e APP_URL=http://127.0.0.1:8000 \
    -e DB_HOST=127.0.0.1 -e DB_DATABASE=smoke_test \
    -e DB_USERNAME=smoke_test -e DB_PASSWORD=smoke-test-only \
    "$image")

for (( attempt=0; attempt<30; attempt++ )); do
    status=$(docker inspect --format '{{.State.Status}} {{.State.Health.Status}}' "$container")
    case "$status" in
        "running healthy")
            break
            ;;
        "running starting")
            sleep 2
            ;;
        *)
            echo "Unexpected container status: $status" >&2
            exit 1
            ;;
    esac
done

if [[ "$status" != "running healthy" ]]; then
    echo "Container did not become healthy in time." >&2
    exit 1
fi

docker exec -i "$container" python - <<'PY'
import importlib.util
import json
import os
import shutil
from urllib.error import HTTPError
from urllib.request import urlopen

assert os.getuid() != 0, "The application must not run as root."
assert importlib.util.find_spec("pytest") is None, "Development dependencies installed."
assert shutil.which("uv") is None, "uv must not be present in the runtime image."

with urlopen("http://127.0.0.1:8000/health", timeout=2) as response:
    assert response.status == 200
    assert json.load(response) == {"status": "ok"}
    assert response.headers.get("X-Request-ID")

for path in ("/docs", "/redoc", "/openapi.json"):
    try:
        with urlopen(f"http://127.0.0.1:8000{path}", timeout=2):
            raise AssertionError(f"{path} must be disabled in production.")
    except HTTPError as exc:
        assert exc.code == 404, f"{path} returned {exc.code}."

print("Production image smoke checks passed.")
PY

# Confirm the migration entry point works without connecting to any database.
docker exec "$container" alembic upgrade head --sql >/dev/null
