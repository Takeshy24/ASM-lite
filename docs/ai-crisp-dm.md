> Actualización 2026-11-21: Streamlit es el frontend principal. El clasificador es complementario al ASM; la guía vigente de evaluación está en ai-evaluation-protocol.md. La partición predeterminada ahora es 70/15/15 y la selección utiliza validación independiente del test. Optuna y evaluación temporal no están activados.

# Motor IA y CRISP-DM

El laboratorio `/ai` complementa el evaluador generativo existente en `ai-service/` con aprendizaje supervisado tabular local. No necesita Ollama, APIs externas ni GPU. Las predicciones apoyan decisiones humanas y no modifican hallazgos ni ejecutan escaneos.

## Inicio

Desde la raíz del proyecto:

```powershell
.\backend\.venv\Scripts\python -m pip install -r backend/requirements.txt
cd backend
.\.venv\Scripts\python -m uvicorn app.main:app --host 127.0.0.1 --port 8001
```

Reinicie una API que ya estuviera ejecutándose para registrar los endpoints nuevos. Inicie Streamlit con `scripts/start-local-stack.ps1`, abra http://127.0.0.1:8502 e ingrese a **Evaluación de IA** como Administrador. Administrador importa, entrena, activa y desactiva; Analista consulta datasets, métricas y ejecuta predicciones autenticadas. Gestor y Auditor no acceden a los datos del laboratorio. La API aplica estos permisos.

Los datasets, informes, modelos y contadores se guardan en `system_settings` de la base configurada en `ASM_DATABASE_URL`. No se necesitan tablas nuevas ni volúmenes adicionales en Compose: la configuración PostgreSQL existente conserva el estado. En SQLite, incluya el archivo de base de datos en las copias de seguridad. Los modelos serializados se generan internamente; no se admite cargar archivos pickle/joblib ni descargar el modelo desde la API. Confíe únicamente en bases de datos y copias de seguridad controladas.

## Las seis fases

1. **Comprensión del negocio.** Escriba la decisión que apoyará el experimento, seleccione clasificación o regresión y defina antes de entrenar el criterio de aceptación. El objetivo, umbral y configuración quedan guardados en cada experimento exitoso.
2. **Comprensión de datos y EDA.** Importe CSV UTF-8 separado por comas con cabecera, máximo 2 MB, 5000 filas, 40 columnas y 2000 caracteres por celda. Puede importar hallazgos existentes que tengan `reviewed_by` y `reviewed_at`. Se calculan vacíos, duplicados, tipos inferidos, cardinalidad, estadísticos descriptivos, histogramas, frecuencias, correlaciones Pearson y una vista previa. Las filas completamente vacías se omiten. Los infinitos numéricos se tratan como ausentes.
3. **Preparación.** Seleccione objetivo y entradas. Excluya identificadores, variables posteriores al evento y cualquier campo que revele la etiqueta. La preparación elimina filas sin objetivo/grupo y entradas duplicadas; rechaza entradas idénticas con etiquetas contradictorias y columnas de entrada completamente vacías. Exige 20 filas únicas y al menos 5 filas de prueba. Clasificación exige de 2 a 20 clases, al menos 3 observaciones únicas por clase y representación de todas las clases en ambas particiones. Regresión exige valores numéricos finitos no constantes.
4. **Modelado.** Clasificación compara regresión logística con ponderación de clases y bosque aleatorio. Regresión compara Ridge y bosque aleatorio. Se usa semilla fija configurable y prueba entre 20% y 40%. El ganador se selecciona mediante hasta tres particiones de validación cruzada sobre entrenamiento, con estratificación para clasificación o grupos cuando corresponde. Los transformadores de cada pipeline se ajustan solo en su entrenamiento: mediana y StandardScaler numérico; imputación constante y OneHotEncoder categórico, hasta 30 categorías por variable y tolerancia a categorías desconocidas.
5. **Evaluación.** El ganador se ajusta sobre entrenamiento y se evalúa una vez en prueba. Clasificación entrega exactitud, F1 macro, matriz de confusión y precision/recall/F1 por clase; regresión entrega R², MAE y RMSE. Se compara contra un baseline de clase mayoritaria o media. Solo es elegible un modelo que supere estrictamente el baseline y alcance el umbral mínimo configurado (F1 macro o R²). El informe JSON exportable incluye hash SHA-256 del dataset, entradas, partición, semilla, versiones, métricas, objetivo y limitaciones.
6. **Despliegue y seguimiento.** Active explícitamente un experimento elegible. La activación habilita el endpoint local autenticado de predicción; puede desactivarlo o activar otro experimento elegible para volver a una versión anterior. Se conserva por experimento el número de predicciones, revisiones requeridas, entradas con categorías nuevas y fecha de última predicción. No se almacenan los valores enviados a predicción. Los contadores no estiman deriva estadística ni exactitud futura.

## Datos y etiquetas del dominio ASM

Un CSV puede usar `category,port,protocol,http_status,tls_days_left,technology_count,severity` u otro esquema tabular propio. Debe contener observaciones reales etiquetadas; no se insertan datasets ni modelos de demostración en la aplicación.

La importación de hallazgos usa la severidad operacional de hallazgos con revisión registrada. La revisión de estado no prueba por sí sola que la severidad sea una etiqueta independiente y correcta: confirme su calidad con los analistas antes de entrenar. No se usan como entradas la severidad previa, confianza LLM, estado de remediación, revisor ni identidad del activo. La categoría sigue siendo una entrada que puede reflejar reglas previas; las métricas pueden medir la reproducción de esas reglas, no detección de vulnerabilidades nuevas.

La importación agrupa obligatoriamente por activo (`asset_group`) y excluye ese campo como entrada. Se necesitan al menos cinco activos distintos y todas las clases en ambas particiones. Para CSV con observaciones repetidas, seleccione una columna de agrupación. Si los grupos están demasiado concentrados por clase, la partición se rechaza; añada más observaciones independientes. La eliminación de entradas idénticas reduce contaminación por duplicados, pero no resuelve fuga semántica, temporal o por entidad si omite la agrupación.

## API

Todos los endpoints requieren JWT de la API existente:

| Endpoint | Uso |
|---|---|
| `GET /api/ml/overview` | Datasets, experimentos, fases y modelo activo; excluye filas completas y bytes del modelo |
| `POST /api/ml/datasets/csv` | `{ "name": "Hallazgos etiquetados", "content": "CSV con cabecera..." }` |
| `POST /api/ml/datasets/findings` | Snapshot de hallazgos con revisión registrada |
| `GET /api/ml/datasets/{id}` | EDA y vista previa |
| `POST /api/ml/train` | Entrenamiento local síncrono y acotado |
| `POST /api/ml/runs/{id}/activate` | Activación explícita con criterio de aceptación |
| `POST /api/ml/deactivate` | Desactivación |
| `POST /api/ml/predict` | `{ "records": [{ "entrada": "valor" }] }`; exactamente las entradas del modelo activo |
| `GET /api/ml/monitor` | Contadores por experimento |

Ejemplo de configuración para entrenamiento (reemplace el ID por un dataset importado):

```json
{
  "dataset_id": "ID hexadecimal devuelto al importar",
  "objective": "Priorizar revisión de hallazgos con etiquetas validadas",
  "target": "severity",
  "features": ["category", "port", "protocol", "http_status", "tls_days_left"],
  "task": "classification",
  "test_size": 0.25,
  "seed": 42,
  "minimum_score": 0.6,
  "group_column": null
}
```

Predicción admite hasta 100 registros y 100 KB. Valores numéricos inválidos se rechazan; `null` se imputa. Las probabilidades de clasificación no están calibradas. Confianza inferior a 0.85, categorías desconocidas y todas las regresiones requieren revisión humana. Una versión distinta de scikit-learn obliga a reentrenar antes de predecir.

## Límites de esta implementación

Es un laboratorio local con entrenamiento síncrono, un entrenamiento a la vez por proceso y conjuntos acotados. No incorpora una cola distribuida, calibración, búsqueda extensa de hiperparámetros, entrenamiento de LLM, evaluación temporal, validación externa, detección estadística de deriva ni reentrenamiento automático. Los intentos HTTP fallidos aparecen en la bitácora; solo los experimentos completados se guardan en el registro de modelos. Los contadores son operacionales y pueden requerir agregación transaccional dedicada al escalar a varios procesos.

No utilice repetidamente el mismo conjunto de prueba para ajustar decisiones sin una validación externa adicional. El tamaño mínimo técnico no demuestra suficiencia estadística. Establezca representatividad, calidad de etiquetas y criterios operativos antes de usar predicciones para decisiones reales.

La separación de particiones y los pipelines siguen las recomendaciones oficiales sobre [prevención de fuga de datos de scikit-learn](https://scikit-learn.org/stable/common_pitfalls.html).

## Verificación

```powershell
cd backend
.\.venv\Scripts\python -m unittest discover -s tests -v
cd ../frontend
npm run build
```

Las pruebas usan datos sintéticos exclusivamente en memoria y SQLite temporal; cubren clasificación, regresión, reproducibilidad, CSV inválido, duplicados, fuga del objetivo, entradas contradictorias, agrupación, inferencia, persistencia, permisos y auditoría.
