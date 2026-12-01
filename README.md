# Sistema de Gestión de Reclamos

Sistema web para la recepción, seguimiento y resolución de reclamos bromatológicos en el Partido de 9 de Julio.

La plataforma permite a los vecinos radicar reclamos con georreferenciación y fotografías desde la web, y al personal de Bromatología gestionar los casos, asignar inspectores, coordinar inspecciones y emitir las resoluciones correspondientes con aviso automático por correo electrónico.

## Contexto del Organismo

- **Organismo:** Municipalidad de 9 de Julio (Buenos Aires)
- **Dependencia:** Dirección General de Bromatología
- **Desarrollo:** Dirección de Sistemas de Información
- **Correo Oficial:** `bromatologia@9dejulio.gov.ar`

---

## Funcionalidades Principales

### 1. Formulario Web Vecinal (`/reclamoVecino`)
- Formulario público accesible desde celulares o computadoras sin inicio de sesión.
- Carga de datos del comercio y ubicación en mapa interactivo (Leaflet / OpenStreetMap).
- Selección de la categoría del reclamo (higiene, plagas, rótulos, alimentos con vencimiento o lote).
- Registro del relato del hecho y carga de fotografías o tickets como evidencia.
- Identificación ciudadana o modalidad de **Denuncia Anónima**.
- Generación de comprobante con código **`REC-BROM-YYYY-XXXX`** y confirmación automática por correo.
- Detección de prioridad alta ante posibles riesgos de intoxicación alimentaria.

### 2. Panel Interno de Reclamos (`/reclamos`)
- Acceso restringido para personal municipal con usuario, contraseña y captcha.
- **3 Tarjetas Operativas en cabecera:**
  - *Reclamos Recibidos:* Casos recién ingresados.
  - *En Evaluación / Inspección:* Casos en curso con inspector asignado.
  - *Resueltos / Notificados:* Casos concluidos.
- **Filtros de búsqueda:** Por N° de Reclamo (`REC-BROM-`), comercio, dirección, localidad, tipo de solicitante (anónimo o identificado) y estado.
- **Orden del listado:**
  - Reclamos activos arriba (del más nuevo al más viejo, con botón de edición con lápiz azul).
  - Reclamos resueltos al final de la tabla (del más nuevo al más viejo, con botón de consulta solo lectura).

### 3. Estados del Reclamo
El ciclo operativo se estructura en tres estados con disparadores automáticos de comunicación:
```
┌─────────────────┐       ┌─────────────────────────────────┐       ┌─────────────────┐
│   1. RECIBIDO   │ ────> │ 2. EN EVALUACIÓN / EN INSPECCIÓN│ ────> │   3. RESUELTO   │
└─────────────────┘       └─────────────────────────────────┘       └─────────────────┘
  (Ingreso Web)             (Inspector Asignado Obligatorio)          (Cierre Inmutable)
  ✉ "Reclamo ingresado"     ✉ "Su reclamo está siendo atendido"       ✉ "Reclamo resuelto"
```
El ciclo de vida del trámite contempla 3 estados:
1. **`RECIBIDO` (ID 1):** Ingreso inicial del vecino vía web. No es elegible manualmente. Envía email de confirmación al vecino.
2. **`EN EVALUACIÓN / EN INSPECCIÓN` (ID 2):** Análisis técnico e inspección en terreno. Requiere inspector asignado obligatorio. Envía email: *"SU RECLAMO ESTÁ SIENDO ATENDIDO"*.
3. **`RESUELTO` (ID 3):** Cierre definitivo del reclamo. Envía email: *"SU RECLAMO HA SIDO RESUELTO"* con el dictamen correspondiente. Una vez resuelto, el caso queda cerrado y no admite modificaciones posteriores.

### 4. Modal de Edición y Gestión Operativa
- Ventana modal organizada en 5 pestañas:
  1. *Detalle del Reclamo:* Datos del hecho, alimentos involucrados y prioridad.
  2. *Comercio & Mapa:* Dirección, teléfono, horarios y ubicación en mapa.
  3. *Evidencias:* Fotos y documentos adjuntos.
  4. *Datos del Denunciante:* Datos de contacto o indicador de denuncia anónima.
  5. *Estado de Inspección:* Historial de cambios, cambio de estado, inspector asignado, **Observación Interna / Acta de Inspección** (registro municipal) y **Mensaje de Notificación al Denunciante** (texto que se envía por correo al vecino, omitido si es anónimo).

### 5. Reportes e Informes
- **Planilla de Inspecciones Pendientes (`/reclamos/reportes/pendientes-inspeccion`):** Órdenes de inspección activas con inspector asignado, localidad, días de demora y formato limpio para impresión.
- **Reclamos por Estados (`/reclamos/reportes/resumen-estados`):** Resumen estadístico de reclamos del período.
- **Ranking por Categoría (`/reclamos/reportes/por-categoria`):** Estadísticas de infracciones más frecuentes.

### 6. Tablas Maestras
- Mantenimiento de **Inspectores**, **Categorías** y **Localidades**.

---

## Tecnologías

- **Backend:** Python 3.11+, FastAPI
- **Base de Datos:** MySQL / MariaDB con SQLModel y SQLAlchemy
- **Frontend:** Jinja2, HTML5, CSS3, Bootstrap 4.3, Leaflet (OpenStreetMap)
- **Seguridad:** Starlette SessionMiddleware, SlowAPI (rate limiting)
- **Correo:** Relay SMTP institucional (`bromatologia@9dejulio.gov.ar`)
- **Documentación:** Manual de Usuario en PDF disponible en `/static/manual/Manual_de_Usuario_Bromatologia.pdf`

---

## Estructura del Proyecto
```text
bromatologia_reclamos/
├── app.py                      # Punto de entrada de la aplicación FastAPI
├── config/                     # Conexión a BD, seguridad y configuraciones
│   ├── auth.py
│   ├── conexion.py
│   ├── security.py
│   └── settings.py
├── models/                     # Modelos de datos (SQLModel)
├── repositories/               # Consultas y acceso a datos
├── services/                   # Lógica de negocio y métricas
├── routers/                    # Rutas y controladores
│   ├── publico_router.py       # Formulario vecinal /reclamoVecino
│   ├── reclamo_router.py       # Gestión interna /reclamos y reportes
│   └── usuario_router.py       # Autenticación y login
├── templates/                  # Vistas Jinja2
├── utils/                      # Carga de archivos y envío de emails
├── static/                     # Archivos estáticos (CSS, JS, imágenes, manual PDF)
├── uploads/                    # Fotos y evidencias subidas
├── generar_manual_word.py      # Generador del manual de usuario (Word y PDF)
├── requirements.txt            # Dependencias del proyecto
└── .env                        # Variables de entorno
```
---

## Instalación y Ejecución

1. **Clonar el repositorio:**
   ```bash
   git clone https://github.com/sistemas9dj/bromatologia_reclamos.git
   cd bromatologia_reclamos
   ```

3. **Instalar dependencias:**
   ```bash
   pip install -r requirements.txt
   ```

4. **Iniciar el servidor:**
   ```bash
   uvicorn app:app --reload --host 0.0.0.0 --port 8000
   ```

5. **Accesos:**
   - Panel Interno: `http://localhost:8000/login`
   - Formulario Vecinal: `http://localhost:8000/reclamoVecino`
   - Documentación API: `http://localhost:8000/docs`

---

## Subir cambios a GitHub

Cada vez que realices modificaciones en el proyecto y quieras guardarlas en GitHub, ejecutá estos 3 comandos en la terminal dentro de la carpeta del proyecto:

```bash
git add .
git commit -m "Descripción breve del cambio"
git push
```


