# Resultados de JMeter en ASM Lite

Fecha de prueba 18 de noviembre de 2026. API Uvicorn y SQLite local; cliente JMeter 5.6.3 en el mismo equipo. Las mediciones incluyen login y consultas, y las pausas no se cuentan como tiempo de respuesta.

| Perfil | Usuarios configurados | Pico de hilos | Peticiones | Errores | Media ms | p95 ms | Máximo ms | Peticiones/s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| smoke | 1 | 1 | 17 | 0 | 36.41 | 224 | 224 | 3.13 |
| baseline | 5 | 5 | 205 | 0 | 27.68 | 63 | 222 | 15.45 |
| moderate | 10 | 10 | 410 | 0 | 29.15 | 59 | 230 | 22.47 |
| reports | 2 | 2 | 24 | 0 | 224.42 | 933 | 946 | 4.18 |

Percentiles calculados por rango más próximo sobre el JTL. El dashboard de JMeter puede aplicar una estimación distinta en muestras pequeñas. El perfil reports incluye dos descargas de cada formato.

Cada usuario autentica una vez y repite ocho consultas. El perfil smoke repite dos veces; baseline y moderate cinco veces; reports una vez y añade tres descargas por usuario. Pausa de 200 ms entre peticiones y rampas de 1, 5, 10 y 2 segundos. Las rampas distribuyen el inicio de usuarios; usuarios configurados no equivalen siempre al pico simultáneo.

No se fijó un acuerdo de nivel de servicio. Passed significa todas las respuestas y aserciones correctas y número esperado de muestras; no significa capacidad máxima, seguridad integral ni rendimiento en producción.

La base contiene pocos activos y hallazgos. No se cargaron IA, n8n ni escaneos. El login actualiza último acceso y bitácora. Los resultados son observaciones descriptivas de ejecuciones cortas sin repetición estadística.

## Archivos por ejecución

- smoke: `C:\Users\TAKESHY\SOFTWAREII\Deepseek Harness Proyectos\Deepseek Harness Proyectos\output\jmeter\20261118-002348-smoke-df55e7`
- baseline: `C:\Users\TAKESHY\SOFTWAREII\Deepseek Harness Proyectos\Deepseek Harness Proyectos\output\jmeter\20261118-002418-baseline-3a96ce`
- moderate: `C:\Users\TAKESHY\SOFTWAREII\Deepseek Harness Proyectos\Deepseek Harness Proyectos\output\jmeter\20261118-002438-moderate-5d1089`
- reports: `C:\Users\TAKESHY\SOFTWAREII\Deepseek Harness Proyectos\Deepseek Harness Proyectos\output\jmeter\20261118-002503-reports-595ee3`
