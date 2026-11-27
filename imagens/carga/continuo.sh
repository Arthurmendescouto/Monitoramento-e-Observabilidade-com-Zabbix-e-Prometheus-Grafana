#!/bin/sh

encerrar() {
    kill -TERM "$pid" 2>/dev/null || true
    wait "$pid" || true
    exit 0
}

trap encerrar TERM INT

while true; do
    k6 run --quiet --no-color /carga/loja.js &
    pid=$!
    if ! wait "$pid"; then
        sleep 2 &
        pid=$!
        wait "$pid" || true
    fi
done
