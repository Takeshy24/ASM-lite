# Validación actualizada del PROMPT MAESTRO

Actualización 21 de noviembre de 2026. Streamlit es la interfaz principal en http://127.0.0.1:8502. API en 8001 y n8n local en 5680.

Resultados ejecutados: 50 pruebas automatizadas aprobadas (backend 27, scanner 12, IA 8 y Streamlit 3); ocho comprobaciones PostgreSQL 16/Redis aprobadas; migración SQLite correcta; once vistas Streamlit comprobadas con llamadas HTTP autenticadas reales. Workflow semanal de once nodos y workflow de error importados en n8n, sin activar el sondeo semanal. Herramientas ProjectDiscovery httpx/testssl.sh compiladas y verificadas en contenedores propios: HTTP 200 y certificado autofirmado vencido.

LLM: 16 solicitudes reales sobre ocho casos sintéticos por prompt. v1 obtuvo cinco salidas válidas y cuatro categorías concordantes; v2 ocho salidas válidas y concordantes. La categoría candidata ya estaba en la entrada. No es clasificación ciega, validación externa ni una medida de eficacia empresarial. La evaluación semántica experta permanece pendiente.

No se entrenó un modelo operacional: solo existe una revisión histórica. El clasificador opcional utiliza particiones 70/15/15; Optuna y evaluación temporal siguen como extensiones condicionadas a datos suficientes.

Pendientes externos: autorización/ventana e IDS real, cobertura CT externa, canales de correo/mensajería y validación empresarial. No se hicieron sondeos de terceros. La revisión visual por navegador quedó bloqueada por permisos del escritorio; se comprobaron las vistas mediante AppTest y HTTP real. El manuscrito se renderizó y revisó por páginas.

El artículo conserva autores y estructura editorial, tiene 30 referencias verificadas, 26 de ellas artículos de revista de 2022–2026, y diferencia resultados y limitaciones. Antes del envío, los autores deben confirmar conflictos, CRediT y financiación y establecer depósito público/licencia.
