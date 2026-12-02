# Operación segura y recuperación

## Condiciones previas al scanner

Mantener `ASM_SCAN_ENABLED=false` hasta que cada dominio tenga referencia de autorización, propietario, vigencia, puertos aprobados, coordinación IDS, ventana e IP de origen. El scanner debe usar `ASM_SCANNER_MODE=laboratory`, lista exacta `ASM_LAB_ALLOWLIST`, `ASM_IDS_WINDOW_APPROVED=true` y `ASM_FIXED_SOURCE_IP`. `ASM_LAB_ALLOW_PRIVATE=false` evita redes privadas, loopback, link-local, reservadas y endpoints de metadatos. Las redirecciones se validan de nuevo antes de cualquier conexión.

El sondeo permitido se limita a HTTP/TLS en 80, 443, 8080 y 8443, sin fuerza bruta, crawling, fuzzing, explotación ni barrido de puertos. Un fallo de red no autoriza marcar activos removidos o hallazgos resueltos. Solo una instantánea completa con estado `completed` produce esos cambios.

## Amenazas y controles

| Amenaza | Control implementado |
|---|---|
| SSRF y DNS rebinding | Validación de raíz, resolución inmediata, bloqueo de IP no pública y revalidación de redirección |
| Escaneo accidental | Banderas desactivadas, confirmación explícita, condiciones IDS y scanner separado |
| Ejecuciones solapadas | Clave Redis `asm:scan:lock` y workflow de error con liberación |
| Alucinación LLM | Reglas primero, esquema Pydantic, citas existentes y ajuste máximo de un nivel |
| Escalada de privilegios | JWT y permiso backend por endpoint; navegación React no se considera control |
| Alteración de auditoría | REVOKE y trigger PostgreSQL contra UPDATE, DELETE y TRUNCATE |
| Filtración de secretos | Variables de entorno y almacén de credenciales n8n; logs internos saneados |

## Secretos y rotación

Generar valores aleatorios independientes para `ASM_SECRET_KEY`, `ASM_SERVICE_TOKEN`, `POSTGRES_PASSWORD`, `REDIS_PASSWORD` y `N8N_ENCRYPTION_KEY`. Cambiar la contraseña inicial antes de un entorno compartido. La rotación de JWT invalida sesiones activas; registrar la ventana de cambio y reiniciar API. Rotar credenciales n8n desde su almacén, nunca editando el workflow JSON.

## Backup y restauración

1. PostgreSQL: `pg_dump -Fc -U asm asm > asm.backup`.
2. Guardar por separado archivos de reportes, workflow exportado y `.env` cifrado.
3. Redis contiene locks y estado transitorio; respaldar AOF solo si la política lo exige.
4. Restaurar en una base aislada con `createdb` y `pg_restore --clean --if-exists`.
5. Ejecutar migraciones, health checks y pruebas de lectura antes de cambiar tráfico.
6. No restaurar un lock de escaneo antiguo; eliminar `asm:scan:lock` después de verificar que no existe ejecución activa.

## Recuperación tras interrupción

El workflow `asm-error.json` libera el lock y registra el fallo. Una ejecución incompleta permanece `failed` y sus ausencias no se interpretan como removidos. Tras recuperar PostgreSQL, Redis, API, IA y n8n, comprobar `/health`, `/api/asm/scans` y la bitácora antes de reintentar manualmente con justificación.
