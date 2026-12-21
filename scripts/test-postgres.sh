#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

run_id=$(openssl rand -hex 16)
password=$(openssl rand -hex 32)
admin_password=$(openssl rand -hex 32)
work="/tmp/fastapi-pg-$run_id"
mkdir -m 700 "$work"

compose_tests() {
    env -i PATH="$PATH" HOME="$HOME" TEST_RUN_ID="$run_id" \
        TEST_DB_PASSWORD="$password" TEST_ADMIN_PASSWORD="$admin_password" \
        docker --context default compose --env-file "$work/empty.env" \
        -p "fastapi-test-$run_id" -f "$PWD/compose.test.yaml" --profile isolated "$@"
}

cleanup() {
    local status=$?
    trap - EXIT
    if [[ -f "$work/empty.env" ]]; then
        compose_tests down --rmi local || status=1
    fi
    rm -rf -- "$work"
    exit "$status"
}

trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

# Only these files enter the build context. Exclude .env, .git and credentials.
mkdir "$work/socket" "$work/project"
cp pyproject.toml uv.lock alembic.ini .env.example "$work/project/"
find app tests alembic -type f \( -name '*.py' -o -name '*.mako' -o -name '.gitkeep' \) \
    -exec cp --parents -t "$work/project/" {} +
mkdir -p "$work/project/alembic/versions"
touch "$work/empty.env"

compose_tests build tests
compose_tests up -d --wait postgres_test
compose_tests run --rm --no-deps -T tests "$@"
