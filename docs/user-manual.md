# Manual básico de ASM Lite

## Acceso

Inicie scripts/start-local-stack.ps1 y abra http://127.0.0.1:8502. Ingrese con una cuenta de FastAPI. La contraseña no se guarda en el navegador; el JWT permanece en la sesión Streamlit. Cerrar sesión revoca el token. Administrador configura y gestiona usuarios; Analista gestiona evidencia y monitoreos; Gestor ve agregados/reportes; Auditor consulta/exporta bitácora.

## Demostración

En Historial y monitoreo elija Demostración simulada sin red, ciclo 1, justificación y confirmación. Se crearán activos *.demo.asm.test, evidencia SIMULADA y reportes. No se consulta Internet/DNS/Ollama ni se finge inferencia. Ejecute ciclo 2 y compare ambos identificadores: aparece un activo nuevo y uno removido. No confunda esos registros con mediciones reales.

## Operación

Panorama muestra indicadores y límites; Mapa muestra dominio, FQDN y servicio, con nuevo/modificado/removido. Inventario filtra por dominio, tecnología, estado, puerto y fecha, y consulta detalles.

Hallazgos y Revisión humana muestran evidencia, interpretación y recomendación. Puede evaluar con Ollama, comentar, asignar y cambiar estado. Los casos inciertos quedan para revisión; una confianza declarada no sustituye criterio técnico. Si falla Ollama el hallazgo se conserva y su confianza se reduce para incluirlo en revisión.

Comparar monitoreos exige dos ciclos del mismo alcance en orden cronológico. Si el último es parcial, los ausentes solo son no observados. Reportes permite preparar y descargar PDF, XLSX o DOCX desde la API autenticada. Administración permite reconocer alertas internas y actualizar tickets; guardar outbox no demuestra entrega a terceros.

## Monitoreo autorizado

Registre raíz, propietario, referencia escrita, vigencia, puertos, coordinación IDS, ventana e IP fija. Configure además raíces/FQDN explícitos, token, herramientas e inicio/fin UTC en el scanner. Solo entonces use Laboratorio autorizado. El launcher inicia bloqueado.

CT no autoriza por sí solo un sondeo. Revise los nombres descubiertos antes de añadirlos al alcance explícito. No siga redirecciones para ampliar alcance ni explore servicios de otros clientes en IP compartida.

## Evaluación y respaldo

La pantalla inicial Motor de IA estima el reingreso al top 100 000 en 14 días. Administradores y analistas ingresan la posición anterior y la de primera ausencia; 200 001 indica ausencia entre las 200 000 posiciones observadas. El resultado muestra la estimación, el umbral validado y la necesidad de revisión humana. Se consultan CRISP-DM, EDA, entrenamiento y métricas de prueba. Streamlit ofrece el mismo motor como primera vista. Gestores y auditores consultan sus resultados; la inferencia exige Administrador o Analista. Cada uso queda en la bitácora. La pestaña de Tranco conserva las doce reglas y las fuentes. Los experimentos históricos del LLM permanecen diferenciados del modelo predictivo central.

Respalde SQLite y reportes en desarrollo. Para PostgreSQL use pg_dump y pruebe restauración. Configure secretos, TLS, permisos y rutas de salida antes de operación empresarial; documente coordinación IDS. Las variables de entorno no sustituyen esa documentación.
