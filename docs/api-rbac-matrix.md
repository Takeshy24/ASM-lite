# Matriz de autorización de API

La interfaz oculta opciones según el rol, pero FastAPI aplica el permiso en cada endpoint. `401` significa sesión ausente o inválida; `403`, identidad válida sin permiso.

| Endpoint o acción | Administrador | Analista | Gestor | Auditor |
|---|:---:|:---:|:---:|:---:|
| Dashboard y agregados | Sí | Sí | Sí | No |
| Activos y hallazgos detallados | Sí | Sí | No | No |
| Cambiar estado, asignar, comentar y evaluar con IA | Sí | Sí | No | No |
| Ejecución manual justificada | Sí | Sí | No | No |
| Historial y diff | Sí | Sí | Sí | No |
| PDF, XLSX y DOCX | Sí | Sí | Sí | No |
| Alcance autorizado | Sí | No | No | No |
| Usuarios y perfiles globales | Sí | No | No | No |
| Alertas, tickets y configuración de automatización | Sí | Sí | No | No |
| Bitácora y exportación | Sí | No | No | Sí |
| Registro interno n8n | Token de servicio | Token de servicio | Token de servicio | Token de servicio |

La cuenta Auditor no recibe acceso al dashboard ni a evidencia técnica. El Gestor recibe únicamente agregados y reportes. El token de servicio no equivale a un rol humano y solo se acepta en `/api/internal/log`.
