"""Revise the supplied manuscript in place on a copy, with executed AI evidence."""
import hashlib
import json
import re
from copy import deepcopy
from pathlib import Path
from docx import Document
from docx.shared import Inches, Pt
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from PIL import Image, ImageDraw

ROOT=Path(__file__).resolve().parents[1]
REF=Path(r'C:\Users\USER\Downloads\G12_VelasquezDiaz_Verastegui_Revision_Rubrica.docx')
OUT=ROOT/'output/article/Articulo_Tranco_Motor_IA_APA.docx'
WORK=ROOT/'doc_work/ai_article'
R=json.loads((ROOT/'datasets/tranco/ai_report.json').read_text(encoding='utf-8'))

def sheets(folder,prefix):
    ps=sorted(folder.glob('page-*.png'),key=lambda p:int(p.stem.split('-')[-1]))
    for start in range(0,len(ps),4):
        canvas=Image.new('RGB',(1600,2260),'#ccc');draw=ImageDraw.Draw(canvas)
        for j,p in enumerate(ps[start:start+4]):
            im=Image.open(p);im.thumbnail((790,1090));x=(j%2)*800;y=(j//2)*1130
            canvas.paste(im,(x,y+28));draw.text((x+10,y+5),p.stem,fill='black')
        canvas.save(WORK/f'{prefix}_{start//4+1}.jpg')

def replace(p,text):
    # Retain paragraph and first run formatting, including reference typography.
    if p.runs:
        p.runs[0].text=text
        for run in p.runs[1:]:run.text=''
    else:p.add_run(text)
    for hyperlink in list(p._p.findall(qn('w:hyperlink'))):p._p.remove(hyperlink)

def insert(anchor,text,style='Normal'):
    p=anchor.insert_paragraph_before(text,style=style)
    if style.startswith('Heading'):
        p.paragraph_format.keep_with_next=True
        for run in p.runs:run.font.name='Times New Roman';run.font.size=Pt(11);run.bold=True
    return p

def table_before(doc,anchor,headers,rows,caption):
    cap=insert(anchor,caption)
    cap.paragraph_format.keep_with_next=True
    table=doc.add_table(rows=1,cols=len(headers))
    table.autofit=False
    width=6.7/len(headers)
    for c,h in zip(table.rows[0].cells,headers):c.text=h;c.width=Inches(width)
    repeat=OxmlElement('w:tblHeader');table.rows[0]._tr.get_or_add_trPr().append(repeat)
    for row in rows:
        for c,value in zip(table.add_row().cells,row):c.text=str(value);c.width=Inches(width)
    for row in table.rows:
        no_split=OxmlElement('w:cantSplit');row._tr.get_or_add_trPr().append(no_split)
        for c in row.cells:
            for p in c.paragraphs:
                p.paragraph_format.space_after=Pt(3)
                for run in p.runs:run.font.name='Times New Roman';run.font.size=Pt(9)
    for c in table.rows[0].cells:
        for run in c.paragraphs[0].runs:run.bold=True
    anchor._p.addprevious(table._tbl)

CITES={1:'Gelernter et al., 2024',2:'Harry et al., 2025',3:'Theisen et al., 2018',4:'Le Pochat et al., 2019a',5:'Le Pochat et al., 2019b',6:'Tranco, s. f.',7:'Dempsey et al., 2011',8:'CISA, 2022',9:'NIST, 2024',10:'Yang et al., 2024',11:'Tariq et al., 2025',12:'Scheitle et al., 2018',13:'Ruth et al., 2022',14:'Moreau & Missier, 2013',15:'Buneman et al., 2001',16:'Moreau et al., 2015',17:'Prometheus Authors, s. f.',18:'Nagios Enterprises, s. f.',19:'Cisco Umbrella, s. f.',20:'Public Suffix List, s. f.',21:'Sandve et al., 2013'}

REFERENCES=[
'Gelernter, N., Schulmann, H., & Waidner, M. (2024). External attack-surface of modern organizations. En Proceedings of the 19th ACM Asia Conference on Computer and Communications Security (pp. 589–604). https://doi.org/10.1145/3634737.3656295',
'Harry, C., Sivan-Sevilla, I., & McDermott, M. (2025). Measuring the size and severity of the integrated cyber attack surface across US county governments. Journal of Cybersecurity, 11(1), tyae032. https://doi.org/10.1093/cybsec/tyae032',
'Theisen, C., Munaiah, N., Al-Zyoud, M., Carver, J. C., Meneely, A., & Williams, L. (2018). Attack surface definitions: A systematic literature review. Information and Software Technology, 104, 94–103. https://doi.org/10.1016/j.infsof.2018.07.008',
'Le Pochat, V., Van Goethem, T., Tajalizadehkhoob, S., Korczyński, M., & Joosen, W. (2019a). Tranco: A research-oriented top sites ranking hardened against manipulation. En Proceedings of the Network and Distributed System Security Symposium. https://doi.org/10.14722/ndss.2019.23386',
'Le Pochat, V., Van Goethem, T., & Joosen, W. (2019b). Evaluating the long-term effects of parameters on the characteristics of the Tranco top sites ranking. En 12th USENIX Workshop on Cyber Security Experimentation and Test. https://www.usenix.org/conference/cset19/presentation/lepochat',
'Tranco. (s. f.). List methodology. Recuperado el 1 de diciembre de 2026, de https://tranco-list.eu/methodology',
'Dempsey, K., Chawla, N. S., Johnson, A., Johnston, R., Jones, A. C., Orebaugh, A., Scholl, M., & Stine, K. (2011). Information security continuous monitoring (ISCM) for federal information systems and organizations (NIST SP 800-137). National Institute of Standards and Technology. https://doi.org/10.6028/NIST.SP.800-137',
'CISA. (2022). CISA issues Binding Operational Directive 23-01: Improving asset visibility and vulnerability detection on federal networks. https://content.govdelivery.com/accounts/USDHSCISA/bulletins/33044cd',
'NIST. (2024). The NIST Cybersecurity Framework (CSF) 2.0 (NIST CSWP 29). https://doi.org/10.6028/NIST.CSWP.29',
'Yang, L., Chen, Z., Wang, C., Zhang, Z., Booma, S., Cao, P., Adam, C., Withers, A., Kalbarczyk, Z., Iyer, R. K., & Wang, G. (2024). True attacks, attack attempts, or benign triggers? An empirical measurement of network alerts in a security operations center. En 33rd USENIX Security Symposium. https://www.usenix.org/conference/usenixsecurity24/presentation/yang-limin',
'Tariq, S., Chhetri, M. B., Nepal, S., & Paris, C. (2025). Alert fatigue in security operations centres: Research challenges and opportunities. ACM Computing Surveys, 57(9). https://doi.org/10.1145/3723158',
'Scheitle, Q., Hohlfeld, O., Gamba, J., Jelten, J., Zimmermann, T., Strowes, S. D., & Vallina-Rodriguez, N. (2018). A long way to the top: Significance, structure, and stability of Internet top lists. En Proceedings of the Internet Measurement Conference (pp. 478–493). https://doi.org/10.1145/3278532.3278574',
'Ruth, K., Kumar, D., Wang, B., Valenta, L., & Durumeric, Z. (2022). Toppling top lists: Evaluating the accuracy of popular website lists. En Proceedings of the Internet Measurement Conference. https://doi.org/10.1145/3517745.3561444',
'Moreau, L., & Missier, P. (Eds.). (2013). PROV-DM: The PROV data model. World Wide Web Consortium. https://www.w3.org/TR/prov-dm/',
'Buneman, P., Khanna, S., & Tan, W.-C. (2001). Why and where: A characterization of data provenance. En Database theory—ICDT 2001. https://doi.org/10.1007/3-540-44503-X_20',
'Moreau, L., Groth, P., Cheney, J., Lebo, T., & Miles, S. (2015). The rationale of PROV. Journal of Web Semantics. https://doi.org/10.1016/j.websem.2015.04.001',
'Prometheus Authors. (s. f.). Alerting rules. Recuperado el 1 de diciembre de 2026, de https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/',
'Nagios Enterprises. (s. f.). Detection and handling of state flapping. Recuperado el 1 de diciembre de 2026, de https://assets.nagios.com/downloads/nagioscore/docs/nagioscore/4/en/flapping.html',
'Cisco Umbrella. (s. f.). Cisco popularity list [Conjunto de datos]. Recuperado el 1 de diciembre de 2026, de https://umbrella-static.s3-us-west-1.amazonaws.com/index.html',
'Public Suffix List. (s. f.). Public suffix list and change history. Recuperado el 1 de diciembre de 2026, de https://publicsuffix.org/list/',
'Sandve, G. K., Nekrutenko, A., Taylor, J., & Hovig, E. (2013). Ten simple rules for reproducible computational research. PLOS Computational Biology, 9(10), e1003285. https://doi.org/10.1371/journal.pcbi.1003285',
'IBM. (s. f.). CRISP-DM help overview. Recuperado el 1 de diciembre de 2026, de https://www.ibm.com/docs/en/spss-modeler/saas?topic=dm-crisp-help-overview',
'scikit-learn developers. (s. f.-a). average_precision_score. Recuperado el 1 de diciembre de 2026, de https://scikit-learn.org/stable/modules/generated/sklearn.metrics.average_precision_score.html',
'scikit-learn developers. (s. f.-b). HistGradientBoostingClassifier. Recuperado el 1 de diciembre de 2026, de https://scikit-learn.org/stable/modules/generated/sklearn.ensemble.HistGradientBoostingClassifier.html',
]

def main():
    WORK.mkdir(parents=True,exist_ok=True);OUT.parent.mkdir(parents=True,exist_ok=True)
    doc=Document(REF);original=list(doc.paragraphs)
    artifact=f'''# Contrato de edición del artículo
Referencia: {REF}\nSHA-256: {hashlib.sha256(REF.read_bytes()).hexdigest()}\n12 páginas renderizadas, 2 secciones A4, márgenes 0,5 pulgadas en portada y 0,75 en cuerpo; conservar geometría y columnas, encabezados, pies, imágenes y ecuaciones. Título ARTICLE TITLE; cuerpo Normal; encabezados Heading 1/2; 8 tablas.\nEdiciones: título, resumen y abstract de tablas 1/2; objetivo y pregunta P4; añadir método CRISP-DM, resultados de IA y discusión; corregir conclusiones y disponibilidad; convertir citas numéricas a autor-fecha y referencias alfabéticas con sangría francesa. Mantener la plantilla editorial, no imponer márgenes genéricos APA.\nPartes a preservar: styles, numbering, headers, footers, theme y media; document.xml es editable. Original intacto; salida {OUT}.\nValidación: datos y métricas de ai_report.json, render de todas las páginas y comparación de estilos.\n'''
    (WORK/'artifact.md').write_text(artifact,encoding='utf-8')
    replace(original[1],'ASM Lite: predicción de reingreso de dominios con inteligencia artificial y doce reglas de seguimiento en Tranco')
    replace(original[3],'ASM Lite: AI-Based Domain Reentry Prediction and Twelve Monitoring Policies in Tranco')
    for title in (original[1],original[3]):
        title.paragraph_format.left_indent=Inches(.55)
        title.paragraph_format.right_indent=Inches(.1)
        title.paragraph_format.first_line_indent=Inches(0)
    # The supplied header extends below the original body start; reserve its height.
    for section in doc.sections:section.top_margin=Inches(1.25)
    replace(original[9],'Las listas públicas de popularidad delimitan poblaciones de sitios para mediciones reproducibles. Cuando un dominio abandona un corte fijo, el seguimiento requiere estimar si regresará y registrar el criterio de aviso. Este trabajo estudia la reversibilidad de esas salidas y desarrolla un motor de inteligencia artificial integrado en ASM Lite para apoyar su revisión.')
    replace(original[10],'Tranco permite recuperar versiones de rankings para mediciones reproducibles [4]–[6]. El objetivo general es desarrollar y evaluar ASM Lite como sistema de seguimiento cuyo motor central predice reingresos al corte y conserva doce reglas de aviso como referencia. El estudio combina reproducción longitudinal, aprendizaje supervisado con validación temporal y trazabilidad de las decisiones.')
    for p in original:
        if re.search(r'(?:Tabla|TABLA|CUADRO)\s+[1-4]',p.text):
            def renumber(match):
                kind,number=match.group(1),int(match.group(2))
                return 'Tabla '+str(1 if kind=='CUADRO' else {1:2,2:4,3:5,4:8}[number])
            replace(p,re.sub(r'(Tabla|TABLA|CUADRO)\s+([1-4])',renumber,p.text))
        if p.text.startswith('Tabla 8.'):
            p.paragraph_format.page_break_before=False
        if 'El análisis no entrena modelos ni estima hiperparámetros.' in p.text:
            replace(p,p.text.replace('El análisis no entrena modelos ni estima hiperparámetros.','La comparación descriptiva de reglas no ajusta parámetros; el motor predictivo se entrena y evalúa mediante el protocolo temporal descrito a continuación.'))
        if 'ASM Lite queda como posible trabajo futuro' in p.text:
            replace(p,'ASM Lite integra el motor de reingreso en el flujo principal de React y Streamlit, servido por FastAPI y con auditoría persistida mediante SQLAlchemy en PostgreSQL. El experimento aporta discriminación temporal inicial, aunque la sensibilidad observada y una sola semana de prueba limitan su generalización. La atribución de activos organizacionales y la evaluación prospectiva quedan pendientes.')
        if p.text.startswith('Los identificadores de la Tabla'):
            replace(p,'Los identificadores de la Tabla 2 y las huellas SHA-256 del manifiesto permiten recuperar las listas originales. El paquete actualizado conserva datasets/tranco/ con diez CSV, episodes.csv, test_predictions.csv y ai_report.json. scripts/align_tranco.py reproduce las doce reglas y scripts/train_tranco_ai.py ejecuta la preparación, entrenamiento y evaluación. backend/constraints-ai.txt fija las versiones numéricas del modelo; el artefacto y su huella se incluyen en backend/app/data/tranco/. La revisión actual se entrega localmente para publicación por el desarrollador responsable.')
        if p.text.startswith('Código y resultados en GitHub'):
            replace(p,'Repositorio histórico: https://github.com/Takeshy24/ASM-lite (commit referido en la versión anterior: 34f1627). Esta actualización no se ha publicado en ese repositorio ni se ha desplegado en hosting.')
        if p.text.startswith('Archivo de la versión 1.0.0 en Zenodo.'):
            replace(p,'El manuscrito de referencia identifica un archivo histórico de la versión 1.0.0 con DOI 10.5281/zenodo.24718712. Ese registro previo no constituye publicación de los nuevos resultados de IA; la revisión actual requiere su propio depósito y metadatos de versión.')
    question=next(p for p in original if p.text.startswith('P3.'))
    p=doc.add_paragraph('P4. ¿Qué capacidad predictiva alcanza un motor de IA para estimar el reingreso a 14 días usando solo la información disponible en la primera ausencia, con separación temporal y exclusión de dominios entre conjuntos?')
    question._p.addnext(p._p)
    method=next(p for p in original if p.text=='RESULTADOS')
    insert(method,'Motor central de IA y proceso CRISP-DM','Heading 2')
    for text in [
        'El desarrollo siguió las seis fases de CRISP-DM: comprensión del negocio, comprensión de los datos, preparación, modelado, evaluación y uso del modelo (IBM, s. f.). El objetivo de negocio fue apoyar la revisión de salidas mediante la probabilidad de reingreso al top 100 000 en 14 días. El motor devuelve una estimación y una clasificación revisable, sin retirar activos ni atribuir vulnerabilidades.',
        'La comprensión incluyó la verificación de las diez huellas SHA-256, las 200 000 posiciones consecutivas por archivo y la unicidad de dominios en cada publicación. El EDA examinó 21 194 episodios, 4 317 reingresos, prevalencia por semana, distribución de variables y celdas faltantes. Las etiquetas proceden de los retornos observados en las dos publicaciones posteriores; no son ejemplos sintéticos ni etiquetas de expertos.',
        'La preparación construyó cuatro variables disponibles al inicio: posición previa, posición de la primera ausencia limitada a la profundidad observada, diferencia entre ambas y un indicador de ausencia en el top 200 000. La posición 200 001 codifica censura de profundidad y no una posición real observada. No se usa el nombre del dominio como predictor ni se incorporan posiciones futuras. No hubo celdas faltantes en la tabla derivada.',
        'Se entrenó con episodios iniciados del 6 al 20 de octubre; sus etiquetas estaban disponibles al publicarse la lista del 3 de noviembre. La validación usó el 3 de noviembre y la prueba el 17 de noviembre, con etiquetas disponibles hasta el 17 de noviembre y el 1 de diciembre, respectivamente. Las semanas de inicio del 27 de octubre y el 10 de noviembre se reservaron como separación temporal. Se excluyeron de validación los dominios de entrenamiento y de prueba los de entrenamiento o validación. La disponibilidad de etiquetas en la misma fecha supone ejecutar la decisión después de incorporar esa publicación. Este protocolo reduce la fuga de información, aunque no elimina la dependencia de las ventanas móviles de 30 días.',
        'El modelado comparó regresión logística con estandarización y gradient boosting por histogramas (scikit-learn developers, s. f.-b). La estandarización se ajustó solo con entrenamiento. La regresión usó max_iter=1000; el boosting, 100 iteraciones, 15 hojas máximas, tasa 0,1 y parada temprana desactivada. Se fijó semilla 42. No se realizó una búsqueda extensa de hiperparámetros.',
        f"La selección eligió la mayor precisión promedio (AP) en validación y fijó el umbral que maximizó F1 en ese conjunto, {R['threshold']:.6f}. AP resume la curva de precisión y sensibilidad mediante ponderación de incrementos de sensibilidad (scikit-learn developers, s. f.-a). La prueba final no intervino en esas decisiones y no se reajustó el modelo con validación. Se informaron AP, ROC AUC, Brier, precisión, sensibilidad, F1 y matriz de confusión. La referencia constante empleó la prevalencia de entrenamiento, sin usar etiquetas de prueba.",
        f"La ejecución del nuevo experimento usó Python {R['versions']['python']}, scikit-learn {R['versions']['sklearn']}, NumPy {R['versions']['numpy']} y pandas {R['versions']['pandas']}. Los scripts, versiones y huellas de episodios, predicciones y modelo quedan registrados en ai_report.json. Las versiones citadas antes para figuras pertenecen a la reproducción descriptiva previa.",
    ]:insert(method,text)
    table_before(doc,method,['Conjunto','Episodios','Reingresos','Inicio','Etiquetas hasta'],[[name,v['n'],v['positives'],v['onset_min']+' / '+v['onset_max'],v['labels_until']] for name,v in R['splits'].items()],'Tabla 3\nSeparación temporal y exclusión de dominios para el motor de IA')
    insert(method,f"Nota. Se excluyeron {R['excluded_validation_repeated_domains']} episodios de validación y {R['excluded_test_repeated_domains']} de prueba por dominios previamente usados; {R['excluded_total']} episodios en total quedaron fuera de los tres conjuntos por separación temporal o repetición. No hay dominios compartidos entre conjuntos.")
    insert(method,'Integración del motor y flujo de la aplicación','Heading 2')
    insert(method,'La pantalla de inicio de React y la primera vista del motor Streamlit presentan el modelo entrenado, sus métricas y el formulario de inferencia. FastAPI carga el artefacto verificado por SHA-256 y comprueba la versión de scikit-learn. Administradores y analistas pueden predecir; gestores y auditores consultan resultados. Cada consulta registra actor, acción, posiciones y estimación en la bitácora. La base de despliegue es PostgreSQL; SQLite se conserva para desarrollo. El chatbot de voz y escritura explica las predicciones, mientras la inferencia tabular usa el modelo local y no depende del proveedor conversacional. El sistema conserva temas claro/oscuro, interfaz español/inglés y autorización por roles. La configuración se prepara para hosting y GitHub sin ejecutar su publicación.')
    discussion=next(p for p in original if p.text.startswith('DISCUS'))
    insert(discussion,'P4. Evaluación del motor central de IA','Heading 2')
    insert(discussion,f"Se seleccionó gradient boosting por histogramas. La prueba temporal incluyó {R['test']['n']} episodios, con {R['test']['positives']} reingresos ({100*R['test']['prevalence']:.2f} %). El conjunto de entrenamiento tuvo 10 369 episodios y la validación 1 625. La disminución de prevalencia respecto de entrenamiento refleja un cambio temporal del corpus y desaconseja interpretar la probabilidad como calibrada.")
    rows=[]
    for label,values in [('Gradient boosting',R['test']),('Prevalencia de entrenamiento',R['baseline_test'])]:
        rows.append([label]+[f'{values[k]:.4f}' for k in ('average_precision','roc_auc','brier','precision','recall','f1')])
    table_before(doc,discussion,['Modelo','AP','ROC AUC','Brier','Precisión','Sensibilidad','F1'],rows,'Tabla 6\nResultados en la semana final de prueba, excluida de la selección')
    insert(discussion,'Nota. AP mayor y Brier menor indican mejor desempeño en sus respectivas medidas. El modelo constante conserva la prevalencia de entrenamiento; el umbral de 0,5 no produce positivos en esa referencia.')
    table_before(doc,discussion,['Candidato','AP de validación','ROC AUC de validación'],[[name.replace('_',' '),f"{v['average_precision']:.4f}",f"{v['roc_auc']:.4f}"] for name,v in R['validation_candidates_at_0_5'].items()],'Tabla 7\nSelección de modelo usando únicamente validación')
    insert(discussion,'La matriz de prueba fue: 3 142 verdaderos negativos, 42 falsos positivos, 47 falsos negativos y 12 verdaderos positivos. Por tanto, el umbral detectó 12 de 59 reingresos y omitió 47. La discriminación observada supera a la referencia constante en AP y ROC AUC, pero el F1 de 0,2124 y la sensibilidad de 0,2034 limitan la utilidad como clasificador automático. El experimento no demuestra reducción de costos humanos ni mejora operativa en organizaciones.')
    conclusion=next(p for p in original if p.text=='CONCLUSIONES')
    insert(conclusion,'Alcance predictivo y relación con las reglas','Heading 2')
    insert(conclusion,'El motor es el componente analítico central del sistema: transforma una salida observada en una estimación de reingreso y una propuesta revisable. Las doce reglas aportan referencias descriptivas de volumen y demora, mientras el modelo estima un resultado distinto. No se equiparan sus métricas ni se atribuye al modelo la cobertura garantizada por las identidades de conjuntos. Una futura decisión automática requeriría costos de revisión, análisis de calibración y validación en períodos disjuntos.')
    insert(conclusion,'La prueba cubre una sola semana, con 59 positivos, y la validación una única semana. Las ventanas de Tranco se solapan y el estudio no acredita independencia estadística ni transferencia a otras fuentes. La atribución de activos y los incidentes reales no fueron etiquetados. Estas restricciones se informan junto al desempeño, sin intervalos que presupongan independencia ni afirmaciones causales.')
    last=next(p for p in original if p.text.startswith('P1 mostró'))
    replace(last,last.text+' P4 añadió entrenamiento y evaluación temporal de un motor central de reingreso: AP 0,1473, ROC AUC 0,7633 y F1 0,2124 en 3 243 episodios de prueba.')
    es='ASM Lite integra un motor de inteligencia artificial para predecir reingresos de dominios y doce reglas de seguimiento sobre diez listas semanales reales de Tranco, del 29 de septiembre al 1 de diciembre de 2025, con 2 000 000 de registros. Se identificaron 21 194 episodios de salida del top 100 000 y 4 317 reingresos a 14 días. Mediante CRISP-DM se prepararon cuatro variables disponibles en la primera ausencia y se compararon regresión logística y gradient boosting, con separación temporal y exclusión de dominios entre conjuntos. El modelo seleccionado se entrenó con 10 369 episodios, se validó con 1 625 y se probó con 3 243. En prueba alcanzó AP de 0,1473, ROC AUC de 0,7633, sensibilidad de 0,2034 y F1 de 0,2124. El sistema integra inferencia auditada en FastAPI, React y Streamlit, con PostgreSQL como base de despliegue. Las reglas preservan la comparación emparejada de anticipación y volumen. La prueba de una semana y la dependencia temporal limitan la generalización; las estimaciones requieren revisión humana y no acreditan vulnerabilidades ni pertenencia organizacional.'
    en='ASM Lite integrates an artificial intelligence engine for domain reentry prediction and twelve monitoring policies using ten real weekly Tranco lists from September 29 to December 1, 2025, comprising 2,000,000 records. We identified 21,194 exits from the top 100,000 and 4,317 reentries within 14 days. Following CRISP-DM, four first-absence features were prepared and logistic regression was compared with histogram gradient boosting using temporal separation and domain exclusion across splits. The selected model used 10,369 training, 1,625 validation and 3,243 test episodes. Test average precision was 0.1473, ROC AUC 0.7633, recall 0.2034 and F1 0.2124. The system integrates audited inference through FastAPI, React and Streamlit, with PostgreSQL as the deployment database. The policies retain the paired comparison of alert timing and volume. A single test week and temporal dependence limit generalization; predictions require human review and do not establish vulnerabilities or organizational ownership.'
    replace(doc.tables[1].cell(0,0).paragraphs[0],es)
    replace(doc.tables[2].cell(0,0).paragraphs[0],en)
    for idx,words in [(1,'Palabras clave: inteligencia artificial, CRISP-DM, Tranco, reingreso de dominios, validación temporal.'),(2,'Keywords: artificial intelligence, CRISP-DM, Tranco, domain reentry, temporal validation.')]:
        for p in doc.tables[idx].cell(0,0).paragraphs[1:]:
            if p.text.strip():replace(p,words)
    # Replace citation clusters, including ranges, throughout body and tables.
    def citation(match):
        value=match.group(); nums=[]
        for part in value.split(','):
            found=[int(n) for n in re.findall(r'\d+',part)]
            nums.extend(range(found[0],found[-1]+1) if len(found)>1 and re.search('[–—-]',part) else found)
        return '('+'; '.join(CITES[n] for n in dict.fromkeys(nums))+')'
    paragraphs=list(doc.paragraphs)+[p for t in doc.tables for row in t.rows for cell in row.cells for p in cell.paragraphs]
    for p in paragraphs:
        if re.search(r'\[\d+\]',p.text):
            text=re.sub(r'\[\d+\](?:\s*[–—-]\s*\[\d+\])?(?:,\s*\[\d+\](?:\s*[–—-]\s*\[\d+\])?)*',citation,p.text)
            text=re.sub(r'(Le Pochat|Scheitle|Ruth) et al\. \(\1 et al\., ([^)]+)\)',r'\1 et al. (\2)',text)
            replace(p,text)
    for p in original[119:]:p._p.getparent().remove(p._p)
    # Reuse the reference paragraph role; apply APA hanging indent and ordering.
    for text in sorted(REFERENCES,key=str.casefold):
        p=doc.add_paragraph(text)
        p.paragraph_format.left_indent=Inches(.5);p.paragraph_format.first_line_indent=Inches(-.5)
        p.paragraph_format.space_after=Pt(5)
        for run in p.runs:run.font.name='Times New Roman';run.font.size=Pt(10)
        # APA italicizes periodical names/volume and standalone report or web titles.
        spans=['Journal of Cybersecurity, 11','Information and Software Technology, 104','ACM Computing Surveys, 57',
               'Journal of Web Semantics','PLOS Computational Biology, 9',
               'Information security continuous monitoring (ISCM) for federal information systems and organizations',
               'The NIST Cybersecurity Framework (CSF) 2.0', 'PROV-DM: The PROV data model',
               'List methodology','CRISP-DM help overview','average_precision_score','HistGradientBoostingClassifier',
               'Alerting rules','Detection and handling of state flapping','Public suffix list and change history',
               'Cisco popularity list','CISA issues Binding Operational Directive 23-01: Improving asset visibility and vulnerability detection on federal networks']
        matched=next((span for span in spans if span in text),None)
        if matched:
            for run in p.runs:run.text=''
            before,after=text.split(matched,1)
            p.add_run(before);p.add_run(matched).italic=True;p.add_run(after)
            for run in p.runs:run.font.name='Times New Roman';run.font.size=Pt(10)
    doc.core_properties.title='ASM Lite: motor de IA para reingreso de dominios en Tranco'
    doc.core_properties.subject='CRISP-DM, datos reales y evaluación temporal reproducible'
    doc.save(OUT)
    # Check factual anchors and preserve original figures/equations.
    text='\n'.join(p.text for p in doc.paragraphs)
    assert 'no entrena modelos' not in text and 'posible trabajo futuro' not in text
    assert not re.search(r'\[\d+\]',text)
    print(str(OUT))
    sheets(WORK/'reference_render','reference')

if __name__=='__main__':main()
