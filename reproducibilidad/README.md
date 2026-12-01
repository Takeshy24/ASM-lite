# Reproducción del estudio de dominios y umbrales de revisión

Este paquete reproduce el análisis de diez listas semanales de Tranco entre el 29 de septiembre y el 1 de diciembre de 2025. Contiene únicamente materiales de investigación. Los archivos primarios se recuperan de sus proveedores en las URL indicadas en los manifiestos.

## Ejecutar la reproducción

Instala **Python 3.12.16**. El comando instala las versiones declaradas, verifica los archivos de origen por SHA-256, ejecuta los cálculos y genera todas las figuras.

```shell
python -m pip install -r requirements.txt && python reproduce.py
```

PowerShell 7 y shells POSIX admiten esa línea. La descarga inicial requiere conexión a Tranco, al repositorio de la Public Suffix List y al archivo público de Cisco Umbrella. Después de recuperar todos los archivos, `python reproduce.py --offline` comprueba la caché y reproduce el análisis sin red. El cálculo de cohortes y cuantiles usa la biblioteca estándar. Matplotlib y NumPy generan los gráficos. La versión de pandas se registra para reproducir el entorno aunque el cálculo principal no depende de esa biblioteca.

## Entradas y resultados

| Archivo | Contenido |
|---|---|
| `sources.csv` y `sources.json` | Fechas, identificadores, enlaces y huellas SHA-256 de los diez CSV Tranco de 200 000 filas. |
| `forensic_sources.json` | Enlaces permanentes y huellas de cuatro instantáneas PSL y cuatro archivos de Cisco Umbrella. |
| `tranco200/*.json` y `forensics/psl-*.json` | Metadatos archivados de Tranco y referencias de las versiones públicas de la PSL. |
| `analyze.py`, `extensions.py` | Ecuaciones (1)–(7), políticas temporales, bandas de guarda, regla híbrida y resumen de sensibilidad. |
| `weekly_metrics.csv`, `cutoff_metrics.csv`, `results.json` | Conteos y tasas por semana, corte y horizonte. |
| `policies.csv`, `sensitivity.csv`, `forensics.csv` | Comparación de avisos, demoras, cobertura, cuantiles y comprobaciones de octubre. |
| `figures/` | Las cuatro figuras en PDF vectorial y PNG a 320 ppp. |

La banda pura se comprueba en la primera ausencia. El híbrido avisa en esa fecha al superar el límite de 110 000 o siete días después si el dominio sigue fuera del top 100 000. La demora se mide entre los episodios que generaron aviso. Las ausencias sin aviso se informan aparte. Las filas de Cisco corresponden al límite de sus listas públicas y los archivos PSL representan el repositorio público, sin acreditar la configuración interna de Tranco.

## Fuente de los datos

Las listas fuente conservan las condiciones de sus respectivos proveedores. El paquete distribuye los manifiestos, los metadatos, los resultados agregados y el código para recuperar las entradas desde su origen. [Tranco](https://tranco-list.eu/methodology) · [Cisco Umbrella](https://umbrella-static.s3-us-west-1.amazonaws.com/index.html) · [Public Suffix List](https://publicsuffix.org/list/)
