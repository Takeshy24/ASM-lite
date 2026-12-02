# Matriz del Caso 09 y del PROMPT MAESTRO

Fuente: Caso 09, secciones 3 a 15; adaptación a Streamlit exigida por el prompt posterior. Los resultados ejecutados se consolidan en acceptance-status.md y output/validation.

| Requisito | Implementación | Verificación | Límite |
|---|---|---|---|
| Frontend Streamlit | streamlit_app/app.py y client.py | AppTest ingreso, 11 vistas y roles | Solo HTTP |
| CT/DNS | tooling.discovery y ct_names | Normalización, deduplicación y exclusión de raíces | Cobertura CT externa pendiente |
| httpx ProjectDiscovery | cli_observe y Dockerfile | Fixture propio HTTP/TLS | IP fijada y Host/SNI |
| testssl.sh | normalize_tls y cli_observe | Certificado de laboratorio propio | Sin IDS real |
| Reglas | backend/app/detection.py | Demo y ciclos de prueba | Banner EOL requiere verificar soporte |
| LangChain/Ollama | ai-service/app/main.py | Esquema/política y benchmark real | Sin entrenamiento del LLM |
| Inyección y citas | Prompts versionados y JSON delimitado | Caso injection y reintento/rechazo | No demuestra inmunidad general |
| Evaluación IA | evaluate-llm.py, cases.json | 8 casos por prompt, 16 solicitudes | Banco sintético condicionado |
| Motor central CRISP-DM | train_tranco_ai.py, tranco.py, ReentryAI.tsx y Streamlit | Diez SHA-256, separación temporal y exclusión de dominios | Modelo entrenado; inferencia auditada; 3 243 episodios de prueba |
| n8n 11 nodos | asm-weekly.json | Importación en n8n | HTTP media PostgreSQL; inactivo |
| Errores/idempotencia | Estado monitor, retries y error workflow | Tokens, pasos y ciclos | No exactly-once entre workers |
| PostgreSQL 16 | SQL alineado con ORM y Alembic | Bootstrap y ciclo real PostgreSQL/Redis | Base aislada de validación |
| Redis | SET NX TTL y compare-and-delete | Propietario único en Redis real | Falla cerrada |
| Diff | Snapshots y complete | Dos ciclos y pérdida de observación | Parcial no confirma remoción |
| Informes | Endpoint reports y Streamlit | PDF/XLSX/DOCX en ciclo completo | Correo no configurado |
| Revisión | Hallazgos, comentarios y responsables | API y AppTest | Confianza no calibrada |
| Roles y sesiones | Argon2, JWT y revocación | Usuarios, RBAC y navegación | Configurar secretos reales |
| Auditoría | Triggers SQLite/PostgreSQL | UPDATE/DELETE/TRUNCATE rechazados | No resiste al administrador del motor |
| Alertas/tickets | Outbox y ticket local | Alta, reconocimiento y estados | Entrega externa pendiente |
| Demo | demo_observations | Red no invocada y dos ciclos | SIMULADO, acción explícita |
| Artículo/manuales | Documentación y manuscrito APA | Render visual y metadatos DOI | Declaraciones de autores pendientes |

## Organización por fases

Fase 1: infraestructura, autenticación, persistencia y auditoría. Fase 2: descubrimiento, adaptadores, reglas y alcance. Fase 3: IA, diff, alertas y orquestación. Fase 4: Streamlit, pruebas y documentación. Esta organización corresponde al plan de cuatro semanas del caso; no significa que se observara la operación durante cuatro semanas. El acuerdo con IDS real sigue siendo un requisito externo.
