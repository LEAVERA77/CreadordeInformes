# Creador de Informes de Calidad de Servicio

Programa en Python que procesa archivos PDF cuyo nombre comience con **`incidencias`** (sin distinguir mayúsculas/minúsculas) y genera automáticamente un **Informe de Calidad de Servicio en formato `.docx`** con los mismos análisis, gráficos comparativos y formato institucional.

## Contenido del informe generado

1. **Portada y Síntesis ejecutiva** con totales por zona (urbana/rural), tasas fuera de término y hallazgos principales.
2. **Gráficos comparativos horizontales por EMPA/guardia** (Zona Urbana y Zona Rural), codificados por color (`>25%` rojo, `>20%` ámbar, `≤20%` verde) con etiquetas `XX.X% (fuera/total)`.
3. **1. Indicadores generales del distrito** (casos, fuera de término, tasa vencida, a término, límite).
4. **2. Comparativa por EMPA a cargo de guardia** (incluyendo tiempo de respuesta media).
5. **3. Comparativa por localidad y EMPA** (Urbana y Rural).
6. **4. Motivo del reclamo** (Urbana y Rural).
7. **5. Reclamos puntuales con demora excesiva** (Top 8 por exceso sobre el límite en cada zona: 1 h 30 min urbano y 3 h rural).

## Instalación

```bash
pip install -r requirements.txt
```

## Uso

### Interfaz Web Moderna (Recomendado)
Iniciá el servidor web local:
```bash
python app.py
```
Luego abrí en tu navegador `http://localhost:5000`, arrastrá o seleccioná un archivo PDF cuyo nombre comience con `incidencias`, revisá la vista previa interactiva (KPIs, gráficos comparativos y tablas) y descargá el informe en `.docx`.

### Línea de comandos (CLI)
Procesar un archivo PDF específico:
```bash
python generar_informe.py "Incidencias 2026.pdf"
```

### Especificar el nombre del archivo `.docx` de salida
```bash
python generar_informe.py "Incidencias 2026.pdf" -o "Informe Calidad Maria_Grande Detallado.docx"
```

### Procesar todos los PDFs `incidencias*.pdf` de una carpeta
```bash
python generar_informe.py ./carpeta_pdfs --salida-dir ./informes_generados
```

> **Nota:** El programa valida automáticamente que el archivo de entrada sea `.pdf` y que su nombre comience con la palabra `incidencias`.


La tabla de reclamos puntuales incluye fecha, marca horaria disponible, día de semana, NIS, medidor y nombre del cliente cuando esos campos están presentes en el PDF. Si la fuente no contiene un campo, el informe lo muestra como —; no se infieren identificadores. La hora derivada de Observaciones es la primera marca del historial y no necesariamente la hora de ingreso del reclamo.
