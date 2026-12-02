# Pruebas SQL directas de ASM Lite

Ejecución del 18 de noviembre de 2026 con Apache JMeter 5.6.3 y Xerial sqlite-jdbc 3.54.1.0. Ruta medida: JMeter → JDBC → archivo SQLite. No se utilizó HTTP, FastAPI, JWT ni SQLAlchemy.

| Perfil | Conexiones configuradas | Sentencias | Errores | Media ms | p95 ms | Máximo ms | SQL/s |
|---|---:|---:|---:|---:|---:|---:|---:|
| smoke | 1 | 35 | 0 | 8.371 | 5 | 251 | 11.88 |
| read5 | 5 | 700 | 0 | 1.081 | 1 | 226 | 114.1 |
| read10 | 10 | 1400 | 0 | 0.859 | 1 | 246 | 206.4 |
| write5 | 5 | 650 | 0 | 5.534 | 27 | 235 | 100.26 |

## Base y alcance

Los perfiles de lectura accedieron directamente a backend/asm_lite.db mediante mode=ro. El perfil write5 usó una copia consistente del archivo creada con SQLite backup; su ruta exacta está en database.json de esa ejecución. La copia conservó el esquema y los datos del proyecto, sin agregar un dataset masivo.

Cada ciclo leyó conteos de dominios, activos y hallazgos, un JOIN de inventario y riesgo, una agregación por severidad y estado, integridad referencial y las últimas 20 filas de auditoría. Se comprobaron conteos esperados y resultados no vacíos. La integridad referencial exigió cero violaciones.

En write5 cada ciclo añadió INSERT, verificación SELECT, UPDATE, verificación SELECT, DELETE y verificación SELECT sobre filas identificadas por UUID en audit_log de la copia. Autocommit activado, una conexión por hilo, busy_timeout de 10 s. Las operaciones del ciclo fueron independientes; no constituyeron una única transacción atómica. Se conservaron tablas y datos de negocio originales.

Datos iniciales por perfil: 2 dominios, 6 activos, 9 hallazgos históricos y 1437 filas de auditoría. Pausa de 20 ms por sentencia. Smoke: 1 hilo y 5 ciclos; read5/read10: 5/10 hilos y 20 ciclos; write5: 5 hilos y 10 ciclos. Ver manifest.json para las rampas.

## Interpretación y límites

Los tiempos incluyen adquisición de conexión y ejecución/fetch JDBC. Los primeros accesos incluyen inicialización y apertura de conexión. No son tiempos puros de CPU del motor. Los valores de 0 ms reflejan resolución temporal en milisegundos y no costo cero.

La biblioteca SQLite ejecutada por el controlador JDBC fue 3.54.1. La biblioteca de Python usada para preparar/verificar la copia fue 3.38.4. Por eso no se debe atribuir el rendimiento del motor JDBC exactamente a la biblioteca embebida del backend, aunque el archivo, esquema y datos sean los del proyecto. Journal mode: delete, sin activar WAL para estas mediciones.

Los resultados no miden PostgreSQL, capacidad máxima, recuperación ante caída ni comportamiento con grandes volúmenes. Son ejecuciones cortas con base pequeña. SQL/s depende de pausas y concurrencia. No se fijó SLA. Las escrituras no se ejecutaron sobre la base original.

## Verificación posterior

- smoke: integridad ok, violaciones FK 0, filas de prueba residuales 0. Carpeta: `C:\Users\TAKESHY\SOFTWAREII\Deepseek Harness Proyectos\Deepseek Harness Proyectos\output\jmeter-jdbc\20261118-004512-smoke-08936e`.
- read5: integridad ok, violaciones FK 0, filas de prueba residuales 0. Carpeta: `C:\Users\TAKESHY\SOFTWAREII\Deepseek Harness Proyectos\Deepseek Harness Proyectos\output\jmeter-jdbc\20261118-004551-read5-42f952`.
- read10: integridad ok, violaciones FK 0, filas de prueba residuales 0. Carpeta: `C:\Users\TAKESHY\SOFTWAREII\Deepseek Harness Proyectos\Deepseek Harness Proyectos\output\jmeter-jdbc\20261118-004604-read10-b019d5`.
- write5: integridad ok, violaciones FK 0, filas de prueba residuales 0. Carpeta: `C:\Users\TAKESHY\SOFTWAREII\Deepseek Harness Proyectos\Deepseek Harness Proyectos\output\jmeter-jdbc\20261118-004723-write5-fada5f`.
