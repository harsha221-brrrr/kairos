# Model status

Kairos uses Ollama locally. `gemma3:4b` is the configured default and has passed
a live academic quiz smoke test through the Kairos prompt. `qwen3:4b` is an
optional model; its thinking-only response behavior made it unsuitable as the
default for this study interface.

| Model tag | Setup command | Status |
| --- | --- | --- |
| `gemma3:4b` | `ollama pull gemma3:4b` | Default; academic quiz smoke-tested on 2026-12-22 |
| `qwen3:4b` | `sh scripts/setup_qwen3.sh` | Optional; pulled only when the script is run |

Ollama downloads model weights to its local store. This repository does not
include model weights or download them automatically.
