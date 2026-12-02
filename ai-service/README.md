# Servicio IA local

El evaluador se inicia sin Docker y solo interpreta la evidencia que recibe; no descubre activos ni abre conexiones contra objetivos.

1. Instale Ollama para Windows desde su instalador oficial y abra una terminal nueva.
2. Descargue un modelo local: `ollama pull llama3.2:3b`.
3. En `ai-service/`, cree un entorno virtual e instale dependencias: `python -m venv .venv` y `.\.venv\Scripts\python -m pip install -r requirements.txt`.
4. Configure `OLLAMA_MODEL=llama3.2:3b` y ejecute `.\.venv\Scripts\python -m uvicorn app.main:app --host 127.0.0.1 --port 8002`.
5. Consulte `http://127.0.0.1:8002/health`. El estado debe ser `ok` y `model_available` debe ser `true` antes de usar `POST /asm/evaluate`.

Si Ollama o el modelo no están disponibles, el endpoint de evaluación devuelve 503 y el hallazgo debe pasar a revisión humana.
