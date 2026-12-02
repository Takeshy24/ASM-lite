# Informe de validación reproducible

Fecha de ejecución: 11 de noviembre de 2026. Entorno: Windows local, escaneo externo deshabilitado.

| Criterio del Caso 09 | Estado | Evidencia reproducible |
|---|---|---|
| Subdominios sembrados | Bloqueado | Requiere laboratorio propio y coordinación IDS. No se efectuó descubrimiento de red. |
| Certificado, tecnología, login y servicio inesperado | Parcial | Casos públicos se importan offline; scanner implementado pero no activado contra red. |
| Activo nuevo y removido entre ciclos | Aprobado offline | `test_authorized_lab_import_calculates_asset_and_finding_diff` prueba altas, cambios y remoción. |
| Salida LLM estructurada y citada | Aprobado local | `llama3.2:3b` evaluó un login de laboratorio con esquema válido, cita de `title`, `path` y `http_status`, ajuste 0 y confianza 0.5; la política eliminó afirmaciones de explotación. |
| RBAC de cuatro roles | Aprobado | Suite backend comprueba acceso de Analista y denegación de bitácora; matriz completa documentada. |
| Bitácora inmutable | Implementado en PostgreSQL | Trigger y REVOKE están en `database/init/001_schema.sql`; la prueba destructiva requiere PostgreSQL. |
| Rechazo fuera de alcance y redirecciones | Aprobado sin red | Seis pruebas del scanner cubren gate, dominio, IP de metadata y redirección. |
| Tres reportes | Aprobado | Suite backend descarga PDF, XLSX y DOCX y comprueba tipo y contenido. |
| Coordinación IDS previa | Bloqueado externo | Debe aportar la organización; el sistema mantiene el scanner inactivo mientras falte. |

## Comandos de comprobación

```powershell
cd backend
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
cd ..\scanner
..\backend\.venv\Scripts\python.exe -m unittest discover -s tests -v
cd ..\frontend
npm audit --audit-level=high
npm run build
```

Los datos de Google Firing Range y badssl.com almacenados en la base son casos públicos importados, no activos descubiertos por ASM Lite. La confianza LLM es un indicador de revisión y no una probabilidad calibrada.
