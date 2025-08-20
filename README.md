
# 💪 Fitness Chatbot — Ollama (Local LLM)

A **local, private** Streamlit chatbot that uses **Ollama** (e.g., `llama3.1`) to understand your question and answer using a built-in JSON knowledge base (exercises, diets, workouts).

## Prerequisites
1) Install Python 3.9+
2) Install Streamlit and deps:
```bash
pip install -r requirements.txt
```
3) Install Ollama and pull a model:
```bash
# install from https://ollama.com/download
ollama pull llama3.1
# (or try: mistral, qwen2, etc.)
```
4) Ensure Ollama is running (it usually starts as a background service).

## Run
```bash
streamlit run streamlit_app.py
```
- Optional: change model/host in the left sidebar (defaults to `http://localhost:11434` and `llama3.1`).

## How it works
- The app loads local JSON from `data/`.
- It extracts relevant snippets (exercise/diet/workout) based on your query.
- It asks the local LLM to compose a clear, safe answer grounded in that context.
- If the LLM is unavailable, a deterministic fallback answers from the JSON directly.

## Replace / Expand the Knowledge Base
- Drop your own `exercises.json`, `diets.json`, `workouts.json` into the `data/` folder with similar structure and restart the app.

## Notes
- Everything runs locally; no cloud calls.
- For voice control, we can add a mic + TTS in a follow-up (Vosk + pyttsx3).
