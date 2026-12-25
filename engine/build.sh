#!/bin/sh
set -eu
cd "$(dirname "$0")"
mkdir -p ../build
docker run --rm -v "$PWD":/source:ro -v "$PWD/../build":/out -e OWNER="$(id -u):$(id -g)" rust:1.100.1-slim-bookworm sh -eu -c '
  cp -r /source /work
  cd /work
  rm -rf target
  cargo build --release --locked --quiet --lib
  cp target/release/libsiyaq.so /out/libsiyaq.so
  chown "$OWNER" /out/libsiyaq.so
'
