# Arquitectura ejecutable de ASM Lite

## Adaptación del Caso 09

La interfaz principal es React y el motor Python también se presenta en Streamlit. FastAPI sirve el modelo central de predicción de reingreso de dominios de Tranco en 14 días. El flujo incorpora CRISP-DM, EDA, entrenamiento, evaluación temporal e inferencia auditada. PostgreSQL conserva usuarios, permisos y auditoría; SQLite es una alternativa de desarrollo. Los rankings no acreditan vulnerabilidades ni atribución de activos.

```mermaid
flowchart LR
 U[Cuatro roles] --> RE[React principal]
 U --> ST[Python Streamlit]
 RE -->|JWT HTTP| API
 ST -->|JWT HTTP| API[FastAPI Pydantic RBAC]
 API -->|SQLAlchemy| PG[(PostgreSQL 16)]
 API --> MODEL[Motor central de reingreso Tranco]
 MODEL --> ART[Modelo entrenado y SHA-256]
 API --> DEV[(SQLite desarrollo)]
 API --> RD[(Redis mutex TTL)]
 N[n8n once nodos] -->|Token de servicio| API
 API -->|HTTP autenticado| SC[Scanner aislado]
 SC --> CT[crt.sh autorizado]
 SC --> DNS[DNS validado]
 SC --> HX[ProjectDiscovery httpx]
 SC --> TLS[testssl.sh]
 HX --> LAB[FQDN explícito autorizado]
 TLS --> LAB
 API --> AI[LangChain FastAPI]
 AI --> O[Ollama local]
 API --> REP[PDF XLSX DOCX]
 API --> AUD[Auditoría protegida]
```

Streamlit usa solo client.py. No importa modelos del backend ni ejecutables del scanner. FastAPI aplica RBAC en cada llamada. El Gestor recibe agregados/reportes y el Auditor bitácora. n8n orquesta por HTTP y LangChain interpreta por HTTP; permanecen separados.

El monitor guarda modo, pasos, errores, execution_id y vínculo con scan_history. Los pasos completados son idempotentes en reintentos secuenciales. Redis usa SET NX con TTL y liberación por propietario; una caída bloquea el monitoreo. El mutex en memoria es exclusivo del desarrollo SQLite de un proceso. Las operaciones sobre pasos concurrentes entre varios workers requieren control adicional de entrega; no se afirma semántica exactly-once distribuida.

El workflow semanal utiliza HTTP autenticado en lugar de escrituras PostgreSQL directas desde n8n. Esta adaptación concentra validación, transacciones, persistencia y auditoría en FastAPI y evita duplicar reglas. PostgreSQL sigue siendo la persistencia de producción. El workflow de errores registra fallo por execution_id y libera el bloqueo.

## Modelo relacional

El SQL inicial coincide con las 16 tablas ORM. El rol efectivo está en users.role. Los estados de monitoreo, configuración y experimentos se guardan en system_settings.

```mermaid
erDiagram
 USERS ||--o| USER_PROFILES : perfil
 USERS ||--o{ REVOKED_TOKENS : revoca
 USERS ||--o{ FINDING_COMMENTS : comenta
 USERS ||--o{ FINDING_ASSIGNMENTS : asigna
 USERS ||--o{ FINDING_HISTORY : modifica
 EXTERNAL_ASSETS ||--o{ FINDINGS : evidencia
 SCAN_HISTORY ||--o{ FINDINGS : observa
 SCAN_HISTORY ||--o{ SCAN_ASSET_SNAPSHOTS : activos
 SCAN_HISTORY ||--o{ SCAN_FINDING_SNAPSHOTS : hallazgos
 EXTERNAL_ASSETS ||--o{ SCAN_ASSET_SNAPSHOTS : identidad
 FINDINGS ||--o{ FINDING_COMMENTS : comentarios
 FINDINGS ||--o| FINDING_ASSIGNMENTS : responsable
 FINDINGS ||--o{ FINDING_HISTORY : historial
 FINDINGS ||--o{ NOTIFICATIONS : alertas
 FINDINGS ||--o{ TICKETS : seguimiento
 AUTHORIZED_DOMAINS {
  int id PK
  string domain UK
  string authorization_ref
  datetime authorization_expires_at
  json approved_ports
 }
 SYSTEM_SETTINGS {
  string key PK
  json value
 }
 AUDIT_LOG {
  int id PK
  datetime ts
  int user_id
  string username
  string role
  string action
  json details
 }
```

Las raíces delimitan los activos mediante validación en API. La identidad FQDN/puerto y snapshots evitan ruido por IP rotativa. Los ciclos parciales conservan activos y hallazgos no observados. La comparación entre dos ciclos exige el mismo alcance y orden temporal.

## Seguridad e integridad

La habilitación exige referencia escrita, vencimiento futuro, coordinación IDS, puertos, IP declarada coincidente, intervalo UTC y FQDN explícitos. Se revalida antes de acciones activas. La dirección resuelta se fija en ambos ejecutables y se conservan Host/SNI. Las redirecciones se registran, no se siguen. No se enumeran otros sitios en IP compartida. El operador debe configurar y verificar el enrutamiento real de la IP de salida; una variable no garantiza la ruta.

Se limitan 20 servicios por ciclo y 20 nombres CT por defecto, máximo 50. Las salidas CT y TLS se acotan a 2 MB y los procesos tienen timeout. No hay explotación, fuzzing ni fuerza bruta.

001_schema.sql crea el esquema ORM y 002_audit.sql instala triggers. Alembic 20261121_02 y startup actualizan la protección. SQLite rechaza UPDATE/DELETE en audit_log; PostgreSQL rechaza además TRUNCATE y registra cambios críticos con contexto del actor. Esto no protege frente a quien pueda administrar el motor y alterar sus propios triggers.

La evidencia se separa en pruebas aisladas, inferencias reales sobre banco sintético, laboratorio propio y registros históricos importados. No se confunden con observaciones de una empresa ni con evaluación experta ciega.
