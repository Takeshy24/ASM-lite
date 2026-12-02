# Automatización local ejecutable

El workflow `ASM Lite | Automatización local completa` está publicado en n8n. Tiene 11 nodos: webhook, alcance, evidencia, reglas, IA, persistencia, resumen de cambios, alertas, tickets, reportes y auditoría. Trabaja sobre observaciones previamente importadas. El paso de IA verifica Ollama y reevalúa un hallazgo compatible mediante inferencia real cuando el modelo está disponible; conserva las demás evaluaciones. Registra revisión humana cuando el evaluador rechaza la respuesta. No realiza un nuevo escaneo.

## Demostración

1. Abrir http://127.0.0.1:5173/automation como administrador.
2. Pulsar **Ejecutar flujo local**.
3. Expandir la ejecución completada y comprobar los diez pasos procesados por n8n.
4. Reconocer una alerta en la bandeja interna.
5. Cambiar un ticket a `in_progress` o `closed`.
6. Abrir http://127.0.0.1:5678 y revisar el workflow local y su historial de ejecuciones.
7. Los archivos PDF, XLSX y DOCX de cada ejecución se conservan en `output/automation/<run_id>/`.

Las alertas son mensajes internos persistentes, y los tickets son tareas locales reales. Los tickets altos/críticos se deduplican mientras permanezcan abiertos. Cada ejecución genera su propia bandeja de alertas. No se necesita SMTP, Slack, Redis, PostgreSQL ni Docker para este recorrido.

## Inicio

Ejecutar `./scripts/start-local-stack.ps1`. El script inicia API, IA, n8n y frontend en segundo plano y conserva el token de servicio en `n8n/local-data/service-token.txt`. Este archivo es privado y no debe compartirse. Ollama debe estar iniciado para que la comprobación de IA indique modelo disponible.

Para instalar los workflows en otra copia: ejecutar `python scripts/configure-local-automation.py`, establecer `N8N_USER_FOLDER` al directorio absoluto `n8n/local-data`, importar `asm-local-error.json` y `asm-local.json` con `n8n import:workflow --input=<ruta>`, publicar `n8n publish:workflow --id=asmLocalEvidence001` y reiniciar n8n. El workflow de errores se ejecuta automáticamente cuando falla el principal, y registra el error en la bitácora. No necesita un trigger programado activo.

## Resultado comprobado

La ejecución `6dfe8221c4ee5109ddac5582` terminó correctamente: 2 dominios, 6 activos, 8 hallazgos, 8 alertas locales, 5 tickets nuevos y 3 reportes. Los workflows de escaneo externo originales conservan su configuración independiente.
