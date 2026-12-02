# Protocolo experimental de IA

## Evaluación del LLM preentrenado

Ollama ejecuta llama3.2:3b con temperatura 0, contexto 2048 y máximo 700 tokens. No se afirma ajuste fino. evidence-v1 y evidence-v2 se identifican por nombre/SHA-256; v2 separa instrucciones confiables y datos no confiables del activo. Pydantic valida la respuesta; existe un reintento. Citas inválidas generan rechazo. Categoría distinta de la candidata o confianza baja anulan el ajuste y derivan a revisión.

El banco ai-service/evaluation/cases.json contiene ocho casos sintéticos: vencimiento, TLS débil, software obsoleto, login, servicio, activo desconocido, ausencia de hallazgo e inyección en título. **La categoría candidata está en la entrada:** las métricas son concordancia después de política, no clasificación ciega ni capacidad de descubrir vulnerabilidades. Un caso de inyección no prueba robustez general.

```powershell
backend/.venv/Scripts/python -m pip install psutil
backend/.venv/Scripts/python scripts/evaluate-llm.py --models llama3.2:3b --prompts evidence-v1 evidence-v2
```

Solo se usan modelos ya instalados. Para comparar modelos añada otro instalado y conserve los mismos casos. En la ejecución actual se compararon dos prompts de un único modelo; no se simuló comparación con Mistral.

## Métricas

Se registra esquema válido, exactitud de concordancia, precision/recall/F1 por categoría, F1 macro, matriz con salidas inválidas, coincidencia de ajuste, citas presentes, derivación a revisión y latencia. Los fallos cuentan como incorrectos sobre todos los casos. Se guardan parámetros, digest/modelo, hashes de dataset/prompt/entrada, salida o error.

Se muestrea cada 0.25 s la suma RSS de procesos Ollama del mismo equipo. No mide VRAM ni tamaño aislado del modelo. Latencias incluyen reintentos y la carga que ocurra. v1 se ejecuta primero y v2 después: orden y carga en frío confunden la comparación. No se atribuye causalmente el tiempo o la memoria al prompt.

Las citas se validan sintácticamente y no demuestran sustento semántico. Cada caso conserva fichas de anotación humana para sustento, pertinencia y afirmaciones no respaldadas. Sus tasas permanecen nulas hasta una revisión experta; no se inventaron porcentajes. El protocolo posterior exige dos revisores independientes, resolución de discrepancias y reporte de acuerdo.

La evaluación es descriptiva, con una solicitud por caso/configuración. No permite inferencia poblacional, eficacia empresarial ni prueba externa independiente del prompt seleccionado.

## Clasificador opcional y CRISP-DM

No se entrenó un modelo operacional: el inventario no aporta un corpus suficiente con etiquetas independientes. El motor permite **70% entrenamiento, 15% validación y 15% prueba**, aproximado para grupos enteros. Registros del mismo activo no comparten particiones. Una evaluación temporal es preferible para generalización a ciclos futuros, pero aún no está implementada. Agrupar solo por activo no elimina dependencia por ejecución ni fuga semántica: el diseño del corpus debe contemplarlas.

La preparación elimina duplicados y rechaza etiquetas contradictorias. Imputación, escalado y codificación se ajustan en entrenamiento. CV solo usa entrenamiento; validación selecciona candidato y prueba se reserva para el ganador. El registro conserva índices, configuración y métricas.

| Algoritmo | Inicial | Rango propuesto | Control y selección |
|---|---|---|---|
| Regresión logística | C=1, max_iter=1000, clases balanceadas | C 0.01–10 logarítmico | L2, convergencia, F1 macro |
| Bosque clasificador | 80 árboles, profundidad 12 | Profundidad 4–16, hoja 1–8 | Complejidad, F1 macro |
| Ridge, objetivo numérico | alpha=1 | alpha 0.01–100 logarítmico | L2, R²/MAE |
| Bosque regresor | 80 árboles, profundidad 12 | Profundidad 4–16, hoja 1–8 | Complejidad, R²/MAE |

Si existe corpus adecuado, se propone Optuna con hasta 20 ensayos o 10 minutos, semilla 42 y CV agrupada de tres particiones dentro de entrenamiento, seguida de validación y una única evaluación de prueba. **Optuna no está activado ni se ejecutó**: es una extensión condicionada a suficiencia de datos, no un resultado.
