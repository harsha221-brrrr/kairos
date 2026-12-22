# Kairos

Kairos is a local AI study assistant for students. It uses Ollama on your
computer; prompts and replies are sent only to the local Ollama service.
Choose a study mode to get explanations, one-question-at-a-time quizzes,
progressive problem hints, study plans, or active-recall flashcards.

## Requirements

- Python 3.10 or newer
- [Ollama](https://ollama.com/download) installed locally

## Run

1. Start Ollama and download the configured study model:

   ```sh
   ollama serve
   ollama pull gemma3:4b
   ```

   If Ollama is already running as a background service, only run
   `ollama pull gemma3:4b`.

2. In the repository, start Kairos:

   ```sh
   python3 app.py
   ```

3. Open [http://127.0.0.1:8000](http://127.0.0.1:8000).

The app listens on loopback only and calls Ollama at
`http://127.0.0.1:11434`. Set `PORT` to use a different local web port.
`gemma3:4b` is the configured default. Its local Kairos chat smoke test is
recorded in [models/MODEL_STATUS.md](models/MODEL_STATUS.md).

To pull the optional `qwen3:4b` model into Ollama, run
`sh scripts/setup_qwen3.sh` while Ollama is running. The script checks the local
Ollama API before pulling; model weights stay in Ollama's local store and are
never downloaded during app startup or added to Git.

## Run tests

```sh
python3 -m unittest discover -s tests
```
