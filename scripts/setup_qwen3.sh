#!/bin/sh
set -eu

MODEL="qwen3:4b"
OLLAMA_HOST="${OLLAMA_HOST:-http://127.0.0.1:11434}"
export OLLAMA_HOST

if [ -n "${OLLAMA_BIN:-}" ]; then
    if [ ! -x "$OLLAMA_BIN" ]; then
        echo "OLLAMA_BIN is not executable: $OLLAMA_BIN" >&2
        exit 1
    fi
elif command -v ollama >/dev/null 2>&1; then
    OLLAMA_BIN=$(command -v ollama)
elif [ -x "${HOME:-}/Applications/Ollama.app/Contents/Resources/ollama" ]; then
    OLLAMA_BIN="${HOME}/Applications/Ollama.app/Contents/Resources/ollama"
elif [ -x "/Applications/Ollama.app/Contents/Resources/ollama" ]; then
    OLLAMA_BIN="/Applications/Ollama.app/Contents/Resources/ollama"
else
    echo "Ollama CLI not found. Install Ollama before running this script." >&2
    exit 1
fi

if ! command -v curl >/dev/null 2>&1; then
    echo "curl is required to check the local Ollama service." >&2
    exit 1
fi

if ! curl --fail --silent --show-error --max-time 3 "${OLLAMA_HOST%/}/api/tags" >/dev/null; then
    echo "Ollama is not responding at ${OLLAMA_HOST}. Start Ollama, then run this script again." >&2
    exit 1
fi

echo "Pulling ${MODEL} into Ollama's local model store..."
exec "$OLLAMA_BIN" pull "$MODEL"
