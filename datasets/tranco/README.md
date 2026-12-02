# Dataset principal: Tranco, revisión por rúbrica

Referencia: G12_VelasquezDiaz_Verastegui_Revision_Rubrica.docx, «Reversibilidad de salidas y anticipación de avisos en Tranco: evaluación emparejada de doce reglas».

Se incluyen los diez CSV reales archivados en tranco200/, 200 000 posiciones por fecha, del 29/09 al 01/12/2025: 2 000 000 de registros. sources.csv conserva los identificadores permanentes, URLs y SHA-256. Desde datasets/ usar el subdirectorio tranco/.

La reproducción usa siete cohortes con seguimiento de 14 días: 21 194 salidas, 4 317 reingresos y 16 877 ausencias sostenidas. Incluye tres reglas temporales, tres bandas puras y seis híbridos. El motor central usa etiquetas de reingreso observadas en las listas posteriores, sin etiquetas de vulnerabilidad. episodes.csv conserva las 21 194 filas y su asignación a los conjuntos. Las observaciones tienen dependencia temporal. No se recomienda un ganador sin costos y objetivo de decisión.

Ejecutar desde la raíz: `python scripts/align_tranco.py`. Verifica las diez huellas, posiciones y unicidad, reproduce las doce reglas y coteja las seis configuraciones factoriales. Solo requiere la biblioteca estándar. Los scripts originales analyze.py, extensions.py, factorial.py y paired_audit.py se conservan; factorial.py requiere Matplotlib. study.json contiene los resultados consumidos por FastAPI.

Los datos conservan los términos y atribución de Tranco; no se les asigna CC0. Revisar las condiciones originales antes de publicar. Las listas de popularidad no autorizan escanear sus dominios.

El archivo asm-evidence-v1.json es únicamente una prueba sintética histórica del LLM. article-corpus/ contiene pruebas de laboratorio anteriores de Firing Range/badssl, ajenas al dataset de este artículo. Ninguno sustituye a Tranco ni sustenta sus resultados.

## Experimento de IA integrado

Ejecutar `python scripts/train_tranco_ai.py` con las restricciones backend/constraints-ai.txt. Entrenamiento: 10 369 episodios; validación: 1 625; prueba: 3 243. Se excluyen semanas de separación y dominios repetidos entre conjuntos. Solo se usan variables disponibles en la primera ausencia. ai_report.json documenta CRISP-DM, EDA, selección, métricas y versiones; test_predictions.csv contiene la reproducción histórica de prueba. El modelo serializado confiable reside en backend/app/data/tranco/. No cargar modelos proporcionados por usuarios.
