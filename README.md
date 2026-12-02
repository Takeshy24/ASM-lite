# ASM Lite

Sistema de seguimiento de dominios con motor central de IA para predecir reingresos al top 100 000 de Tranco en 14 días.

- [Artículo actualizado con metodología CRISP-DM, resultados y citas APA](articulos/Articulo_Tranco_Motor_IA_APA.docx)
- [Dataset real, manifiestos y reproducción](datasets/tranco/README.md)
- [Despliegue en Render y operación](deployment/HANDOFF.md)
- [Materiales históricos del estudio](reproducibilidad/README.md)

React es la interfaz principal; FastAPI sirve la inferencia; PostgreSQL conserva usuarios y auditoría; Streamlit presenta el motor Python. El repositorio incluye el modelo entrenado, su SHA-256, las diez listas de Tranco, el EDA, las particiones temporales y las predicciones de prueba. Publicar el código no despliega servicios: los workflows de GitHub solo validan.

## Motor de IA central y artículo actualizado

La pantalla principal de React y el motor Streamlit usan el modelo entrenado de reingreso al top 100 000 de Tranco en 14 días. Incluye CRISP-DM, EDA, preparación, entrenamiento, selección en validación, prueba temporal e inferencia auditada. El análisis de doce reglas permanece como referencia empírica.

Datos reales: datasets/tranco/, diez listas verificadas (2 millones de registros), 21 194 episodios. Reproducción: `python scripts/align_tranco.py` y `python scripts/train_tranco_ai.py`. Instalar dependencias con `pip install -r backend/requirements.txt -c backend/constraints-ai.txt`.

Resultados nuevos: backend/app/data/tranco/ai_report.json y datasets/tranco/ai_report.json. El artículo actualizado describe el experimento ejecutado; la versión original permanece intacta. El 2 de diciembre de 2026 se desplegaron React, FastAPI, PostgreSQL y Streamlit en Render. Las notas y los reportes históricos pueden describir estados anteriores del proyecto.

## Aplicación publicada

- React: https://asm-lite-takeshy-web.onrender.com
- Motor Python en Streamlit: https://asm-lite-takeshy-engine.onrender.com
- API: https://asm-lite-takeshy-api.onrender.com/health

Usuario inicial: `admin`. La contraseña de producción se consulta en Render, servicio `asm-lite-takeshy-api`, Environment, `ASM_ADMIN_PASSWORD`; no es la contraseña local. Se verificaron inicio de sesión, predicción en ambas interfaces y registro de auditoría en PostgreSQL. Todos los recursos usan planes gratuitos. La base gratuita vence el **1 de enero de 2027** y requiere migración antes de esa fecha para conservar el servicio. Los servicios gratuitos pueden suspenderse por inactividad y tardar en arrancar. El chatbot Ollama requiere un servidor de inferencia accesible adicional; el modelo predictivo Tranco ya funciona en la API.

## Inicio local en Windows

```powershell
python -m venv backend/.venv
backend/.venv/Scripts/python -m pip install -r backend/requirements.txt -r streamlit_app/requirements.txt
python -m venv ai-service/.venv
ai-service/.venv/Scripts/python -m pip install -r ai-service/requirements.txt
ollama pull llama3.2:3b
./scripts/start-local-stack.ps1
```

Requiere Ollama, Node.js y n8n instalados. Servicios locales: Streamlit http://127.0.0.1:8502; FastAPI http://127.0.0.1:8001/docs; IA http://127.0.0.1:8002/health; scanner http://127.0.0.1:8003/health; n8n http://127.0.0.1:5680; Ollama http://127.0.0.1:11434. Se eligieron 8502 y 5680 para coexistir con otros proyectos del equipo.

La cuenta inicial de desarrollo es `admin / ChangeMe!2026`; configure credenciales y ASM_SECRET_KEY antes de operación real. El launcher reutiliza procesos que escuchan y mantiene el scanner deshabilitado. Reinicie solo los procesos de este proyecto después de cambiar código del backend.

## Funciones

- Streamlit en español: panorama, mapa dominio/activo/servicio, inventario filtrable, hallazgos, revisión humana, comparación de dos ejecuciones, historial, reportes, administración y auditoría.
- Presentación conectada solo por HTTP; JWT revocable, cuatro roles, asignaciones y comentarios; la interfaz no abre bases ni ejecuta scanners.
- Descubrimiento crt.sh/DNS y adaptadores reales de ProjectDiscovery httpx y testssl.sh. No confundir el ejecutable ProjectDiscovery con la biblioteca Python httpx para comunicación HTTP.
- Cada sondeo requiere raíz y FQDN explícitos, autorización vigente, token de servicio, coordinación IDS y ventana UTC; CT no amplía permisos. IP fijada en los ejecutables, Host/SNI conservados, sin seguir redirecciones ni enumerar sitios compartidos por IP.
- Demo explícita con datos SIMULADOS de *.demo.asm.test y dos ciclos. No hace CT/DNS, sondeos ni inferencia LLM simulada; no se carga al iniciar.
- Ciclos parciales no remueven activos ni resuelven automáticamente hallazgos ausentes.
- LangChain/Ollama con dos prompts versionados, esquema Pydantic, reintento y revisión humana. La confianza declarada no está calibrada.
- Protocolo de evaluación LLM y clasificador complementario opcional con EDA y partición inicial 70/15/15. No se entrenó un modelo operacional sin corpus adecuado.
- Auditoría con triggers en SQLite y PostgreSQL; este último protege también TRUNCATE y cambios críticos con actor.
- Workflow semanal n8n de 11 nodos, exportado inactivo, más manejo de errores; alertas y tickets internos y reportes PDF/XLSX/DOCX. Una alerta en outbox no implica entrega de correo o mensajería.

## Contenedores

Copie .env.example a .env, configure secretos privados y ejecute `docker compose config --quiet` y `docker compose up --build`. Compose publica Streamlit en 8502, API en 8000 y n8n en 5678. La comunicación interna usa nombres de servicio. Descargue explícitamente el modelo en Ollama del contenedor. El perfil legacy permite iniciar React si se necesita compatibilidad.

## Pruebas y documentación

```powershell
cd backend
.venv/Scripts/python -m unittest discover -s tests -v
cd ../scanner
../backend/.venv/Scripts/python -m unittest discover -s tests -v
cd ../ai-service
.venv/Scripts/python -m unittest discover -s tests -v
cd ../streamlit_app
../backend/.venv/Scripts/python -m unittest discover -s tests -v
```

Consulte [arquitectura y modelo](docs/architecture.md), [trazabilidad](docs/requirements-traceability.md), [manual](docs/user-manual.md), [evaluación de IA](docs/ai-evaluation-protocol.md) y [cumplimiento](docs/acceptance-status.md). La evidencia ejecutada está en output/validation. No se realizaron sondeos sobre terceros ni se declaró aceptación empresarial o coordinación con un IDS real.
