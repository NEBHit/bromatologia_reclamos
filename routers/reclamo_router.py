import json
import random

from config.security import limiter
from config.conexion import get_session

from fastapi import APIRouter, Depends, Form, Request, status, UploadFile, File, BackgroundTasks, Query
from fastapi.responses import RedirectResponse, JSONResponse
from fastapi.templating import Jinja2Templates

from sqlmodel import Session
from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel

from models.constante import EstadoReclamoEnum

from models.reclamo_model import ReclamoModel
from models.evidencia_model import EvidenciaModel

from services.reclamo_service import ReclamoService
from services.categoria_service import CategoriaService
from services.estadoReclamo_service import EstadoReclamoService
from services.localidad_service import LocalidadService
from services.inspector_service import InspectorService

from utils.mail import (
    enviar_notificacion_reclamo,
    enviar_notificacion_reclamo_anonimo_interno,
    enviar_notificacion_atencion,
    enviar_notificacion_resuelto,
    enviar_notificacion_expediente
)
from utils import archivosUpload

router = APIRouter(prefix="/reclamos", tags=["Gestión Interna de Reclamos"])
templates = Jinja2Templates(directory="templates")

#Esquema de datos recibidos desde frontEnd
class ReclamoUpdateSchema(BaseModel):
    # Datos Operativos
    descripcion: Optional[str] = None
    notificacionVecino: Optional[str] = None
    idEstado: Optional[int] = None
    idInspector: Optional[int] = None
    prioridad: Optional[bool] = None

    # Datos Comercio
    comercioNombre: Optional[str] = None
    calle: Optional[str] = None
    localidadNombre: Optional[str] = None
    areaCelComercio: Optional[int] = None
    nroCelComercio: Optional[int] = None
    horaApertura: Optional[str] = None
    horaCierre: Optional[str] = None

    # Datos Denunciante
    nomDenunciante: Optional[str] = None
    apeDenunciante: Optional[str] = None
    emailDenunciante: Optional[str] = None
    areaCelDenunciante: Optional[int] = None
    nroCelDenunciante: Optional[int] = None


def parsear_hora_comercio(valor_hora: Optional[str]) -> Optional[datetime]:
    #Convierte cadenas tipo '08:30', '08:30:00' 
    
    if not valor_hora or not valor_hora.strip():
        return None
    valor_hora = valor_hora.strip()
    try:
        # Si viene en formato ISO completo
        return datetime.fromisoformat(valor_hora)
    except ValueError:
        pass
    
    try:
        # Si viene en formato 'HH:MM' desde un <input type="time">
        t = datetime.strptime(valor_hora, "%H:%M").time()
        # Se fija una fecha base neutra (ej. 2000-01-01) para satisfacer la columna TIMESTAMP/DATETIME
        return datetime.combine(datetime(2000, 1, 1).date(), t)
    except ValueError:
        pass

    try:
        # Si viene en formato 'HH:MM:SS'
        t = datetime.strptime(valor_hora, "%H:%M:%S").time()
        return datetime.combine(datetime(2000, 1, 1).date(), t)
    except ValueError:
        return None


# ==========================================
# REPORTES DE RECLAMOS
# ==========================================
@router.get("/reportes/resumen-estados")
async def reporte_resumen_estados_view(
    request: Request,
    anio: Optional[int] = Query(default=None),
    mes: Optional[int] = Query(default=None),
    session: Session = Depends(get_session)
):
    service = ReclamoService(session)
    anio_actual = datetime.now().year
    anio_filtro = anio or anio_actual
    mes_filtro = mes if mes and 1 <= mes <= 12 else None

    # Datos del reporte
    datos_reporte = service.reporte_resumen_estados(anio=anio_filtro, mes=mes_filtro)

    # Métricas para que las tarjetas superiores del layout no queden vacías
    reclamos_todos = service.listar_todos_conEstado()
    reclamos_anio = [
        r for r in reclamos_todos
        if (r.get("fechaIngresoSistema") or r.get("fechaHoraHecho") or datetime.now()).year == anio_actual
    ]
    metricas = service.calcular_metricas(reclamos_anio)

    # Lista de años disponibles para el combo
    anios_disponibles = sorted(
        list({
            (r.get("fechaIngresoSistema") or r.get("fechaHoraHecho") or datetime.now()).year
            for r in reclamos_todos
        } or {anio_actual}),
        reverse=True
    )

    meses = [
        {"num": 1, "nombre": "Enero"}, {"num": 2, "nombre": "Febrero"},
        {"num": 3, "nombre": "Marzo"}, {"num": 4, "nombre": "Abril"},
        {"num": 5, "nombre": "Mayo"}, {"num": 6, "nombre": "Junio"},
        {"num": 7, "nombre": "Julio"}, {"num": 8, "nombre": "Agosto"},
        {"num": 9, "nombre": "Septiembre"}, {"num": 10, "nombre": "Octubre"},
        {"num": 11, "nombre": "Noviembre"}, {"num": 12, "nombre": "Diciembre"}
    ]

    return templates.TemplateResponse(
        "reportes/reporte_ReclamosPorEstados.html",
        {
            "request": request,
            "metricas": metricas,
            "reporte": datos_reporte,
            "anios": anios_disponibles,
            "anio_sel": anio_filtro,
            "meses": meses,
            "mes_sel": mes_filtro
        }
    )

@router.get("/reportes/pendientes-inspeccion")
async def reporte_pendientes_inspeccion_view(
    request: Request,
    idInspector: Optional[str] = Query(default=None),
    idLocalidad: Optional[str] = Query(default=None),
    session: Session = Depends(get_session)
):
    service = ReclamoService(session)
    service_i = InspectorService(session)
    service_l = LocalidadService(session)
    service_e = EstadoReclamoService(session)  # <-- Instanciar servicio de estados

    # Parsear filtros
    insp_id = None
    if idInspector and idInspector.strip() not in ("", "-1"):
        insp_id = int(idInspector.strip())

    loc_id = None
    if idLocalidad and idLocalidad.strip() not in ("", "-1"):
        loc_id = int(idLocalidad.strip())

    lista_pendientes = service.reporte_pendientes_inspeccion(
        id_inspector=insp_id,
        id_localidad=loc_id
    )

    # Tarjetas superiores del layout
    anio_actual = datetime.now().year
    reclamos_todos = service.listar_todos_conEstado()
    reclamos_anio = [
        r for r in reclamos_todos
        if (r.get("fechaIngresoSistema") or r.get("fechaHoraHecho") or datetime.now()).year == anio_actual
    ]
    metricas = service.calcular_metricas(reclamos_anio)

    inspectores = service_i.listar_inspectores()
    localidades = service_l.listar_localidades()
    estados = service_e.listar_estados()       # <-- Listar estados para el modal

    return templates.TemplateResponse(
        "reportes/reporte_ReclamosPendientesDeInspeccion.html",
        {
            "request": request,
            "metricas": metricas,
            "pendientes": lista_pendientes,
            "inspectores": inspectores,
            "localidades": localidades,
            "estados": estados,               # <-- Enviado al template para el modal
            "id_inspector_sel": insp_id,
            "id_localidad_sel": loc_id,
            "total_pendientes": len(lista_pendientes),
            "fecha_reporte": datetime.now().strftime("%d/%m/%Y %H:%M")
        }
    )

@router.get("/reportes/por-categoria")
async def reporte_por_categoria_view(
    request: Request,
    anio: Optional[int] = Query(default=None),
    mes: Optional[int] = Query(default=None),
    session: Session = Depends(get_session)
):
    service = ReclamoService(session)
    anio_actual = datetime.now().year
    anio_filtro = anio or anio_actual
    mes_filtro = mes if mes and 1 <= mes <= 12 else None

    # Procesar reporte
    datos_reporte = service.reporte_reclamos_por_categoria(anio=anio_filtro, mes=mes_filtro)

    # Tarjetas fijas de layout.html
    reclamos_todos = service.listar_todos_conEstado()
    reclamos_anio = [
        r for r in reclamos_todos
        if (r.get("fechaIngresoSistema") or r.get("fechaHoraHecho") or datetime.now()).year == anio_actual
    ]
    metricas = service.calcular_metricas(reclamos_anio)

    # Lista de años detectados
    anios_disponibles = sorted(
        list({
            (r.get("fechaIngresoSistema") or r.get("fechaHoraHecho") or datetime.now()).year
            for r in reclamos_todos
        } or {anio_actual}),
        reverse=True
    )

    meses = [
        {"num": 1, "nombre": "Enero"}, {"num": 2, "nombre": "Febrero"},
        {"num": 3, "nombre": "Marzo"}, {"num": 4, "nombre": "Abril"},
        {"num": 5, "nombre": "Mayo"}, {"num": 6, "nombre": "Junio"},
        {"num": 7, "nombre": "Julio"}, {"num": 8, "nombre": "Agosto"},
        {"num": 9, "nombre": "Septiembre"}, {"num": 10, "nombre": "Octubre"},
        {"num": 11, "nombre": "Noviembre"}, {"num": 12, "nombre": "Diciembre"}
    ]

    return templates.TemplateResponse(
        "reportes/reporte_ReclamosPorCategorias.html",
        {
            "request": request,
            "metricas": metricas,
            "reporte": datos_reporte,
            "anios": anios_disponibles,
            "anio_sel": anio_filtro,
            "meses": meses,
            "mes_sel": mes_filtro
        }
    )

#=============================================================
# FIN REPORTES 
#=============================================================

@router.get("")
async def get_reclamos(
    request: Request,
    anio: Optional[int] = Query(default=None),
    nroReclamo: Optional[str] = Query(default=None),
    nroExpediente: Optional[str] = Query(default=None), # retrocompatible
    comercio: Optional[str] = Query(default=None),
    idLocalidad: Optional[str] = Query(default=None),
    idCategoria: Optional[str] = Query(default=None),
    tipoDenunciante: Optional[str] = Query(default=None),
    idEstado: Optional[str] = Query(default=None),
    prioridad: Optional[str] = Query(default=None),
    session: Session = Depends(get_session)
):
    service = ReclamoService(session)
    reclamos = service.listar_todos_conEstado()

    # 1. CALCULAR AÑOS SOBRE TODOS LOS RECLAMOS
    anios_set = set()
    for item in reclamos:
        fecha = item.get("fechaIngresoSistema") or item.get("fechaHoraHecho") if isinstance(item, dict) else (getattr(item, "fechaIngresoSistema", None) or getattr(item, "fechaHoraHecho", None))
        if fecha:
            if isinstance(fecha, datetime):
                anios_set.add(fecha.year)
            elif isinstance(fecha, str) and len(fecha) >= 4 and fecha[:4].isdigit():
                anios_set.add(int(fecha[:4]))

    anio_actual_sistema = datetime.now().year
    if not anios_set:
        anios_set.add(anio_actual_sistema)

    anios = sorted(anios_set, reverse=True)
    anio_actual = anio if anio is not None else anios[0]

    # 2. FILTRAR POR AÑO (INCLUYE TODOS LOS ESTADOS)
    reclamos_filtrados = []
    for item in reclamos:
        fecha = item.get("fechaIngresoSistema") or item.get("fechaHoraHecho") if isinstance(item, dict) else (getattr(item, "fechaIngresoSistema", None) or getattr(item, "fechaHoraHecho", None))
        y = None
        if isinstance(fecha, datetime):
            y = fecha.year
        elif isinstance(fecha, str) and len(fecha) >= 4 and fecha[:4].isdigit():
            y = int(fecha[:4])

        if y == anio_actual:
            reclamos_filtrados.append(item)

    # 4. FILTROS ESPECÍFICOS CAMPO POR CAMPO

    # Nro de Reclamo con prefijo contemplado
    filtro_reclamo = nroReclamo or nroExpediente
    if filtro_reclamo and filtro_reclamo.strip():
        txt_rec = filtro_reclamo.strip().lower()
        reclamos_filtrados = [
            r for r in reclamos_filtrados
            if txt_rec in str(r.get("nroReclamo", "")).lower() or txt_rec in str(r.get("nroExpediente", "")).lower()
        ]

    # Comercio
    if comercio and comercio.strip():
        txt_comercio = comercio.strip().lower()
        reclamos_filtrados = [
            r for r in reclamos_filtrados
            if txt_comercio in str(r.get("comercioNombre", "")).lower()
        ]

    # Localidad
    if idLocalidad and idLocalidad.strip() not in ("", "-1", "None"):
        reclamos_filtrados = [
            r for r in reclamos_filtrados
            if str(r.get("idLocalidad", "")) == str(idLocalidad).strip()
        ]

    # Categoría
    if idCategoria and idCategoria.strip() not in ("", "-1", "None"):
        cat_buscada = int(idCategoria.strip())
        reclamos_filtrados = [
            r for r in reclamos_filtrados
            if cat_buscada in r.get("categorias_ids", [])
        ]

    # Tipo de Solicitante (Anónimo / Identificado)
    if tipoDenunciante and tipoDenunciante.strip() != "":
        if tipoDenunciante == "anonimo":
            reclamos_filtrados = [r for r in reclamos_filtrados if bool(r.get("esAnonimo")) is True]
        elif tipoDenunciante == "identificado":
            reclamos_filtrados = [r for r in reclamos_filtrados if bool(r.get("esAnonimo")) is False]

    # Estado
    if idEstado and idEstado.strip() not in ("", "-1", "None"):
        reclamos_filtrados = [
            r for r in reclamos_filtrados
            if str(r.get("idEstadoActual", "")) == str(idEstado).strip()
        ]

    # Prioridad
    if prioridad and prioridad.strip() != "":
        prio_bool = prioridad.strip().lower() in ("true", "1")
        reclamos_filtrados = [
            r for r in reclamos_filtrados
            if bool(r.get("prioridad")) == prio_bool
        ]

    # 5. ORDENAR DEL MÁS NUEVO AL MÁS VIEJO CON RESUELTOS AL FINAL
    reclamos_activos = [
        r for r in reclamos_filtrados 
        if not (r.get("idEstadoActual") == 3 or "RESUELT" in str(r.get("nombreEstado", "")).upper())
    ]
    reclamos_resueltos = [
        r for r in reclamos_filtrados 
        if (r.get("idEstadoActual") == 3 or "RESUELT" in str(r.get("nombreEstado", "")).upper())
    ]

    sort_key = lambda x: (
        x.get("fechaIngresoSistema") or x.get("fechaHoraHecho") or datetime.min,
        x.get("idReclamo") or 0
    )
    reclamos_activos.sort(key=sort_key, reverse=True)
    reclamos_resueltos.sort(key=sort_key, reverse=True)

    # Activos primero (más nuevo a más viejo), y los resueltos al final (más nuevo a más viejo)
    reclamos_filtrados = reclamos_activos + reclamos_resueltos

    # 6. MÉTRICAS Y DATOS AUXILIARES
    reclamos_anio_completo = [
        r for r in reclamos
        if (r.get("fechaIngresoSistema") or r.get("fechaHoraHecho") or datetime.now()).year == anio_actual
    ]
    metricas = service.calcular_metricas(reclamos_anio_completo)

    estado_service = EstadoReclamoService(session)
    # Incluimos todos los estados para permitir filtrar por cualquiera de ellos (incluido Resuelto)
    estados = estado_service.listar_estados()

    categoria_service = CategoriaService(session)
    categorias = categoria_service.listar_categorias()

    serviceL = LocalidadService(session)
    localidades = serviceL.listar_localidades()
    
    serviceI = InspectorService(session)
    inspectores = serviceI.listar_inspectores()
       
    return templates.TemplateResponse(
        "listar_reclamos.html",
        {
            "request": request,
            "reclamos": reclamos_filtrados,
            "total_registros": len(reclamos_filtrados),
            "anios": anios,
            "anio_actual": anio_actual,
            "metricas": metricas,
            "estados": estados,
            "categorias": categorias,
            "localidades": localidades,
            "inspectores": inspectores,
            "filtros": {
                "nroReclamo": nroReclamo or nroExpediente or "",
                "nroExpediente": nroReclamo or nroExpediente or "", # <-- ENVIADO AL TEMPLATE
                "comercio": comercio or "",
                "idLocalidad": idLocalidad or "",
                "idCategoria": idCategoria or "",
                "tipoDenunciante": tipoDenunciante or "",
                "idEstado": idEstado or "",
                "prioridad": prioridad or ""
            }
        },
        media_type="text/html; charset=utf-8"
    )


@router.get("/{idReclamo:int}/data")
async def get_reclamo_json(
    idReclamo: int,
    session: Session = Depends(get_session)
):
    service = ReclamoService(session)
    reclamo = service.obtener_por_id(idReclamo)

    if not reclamo:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={"error": "Reclamo no encontrado"}
        )

    # 1. Obtener evidencias
    evidencias = service.obtener_evidencias_reclamo(idReclamo)
    evidencias_lista = [
        {
            "idEvidencia": ev.idEvidencia,
            "nombreArchivo": ev.nombreArchivo,
            "rutaAlmacenamiento": ev.rutaAlmacenamiento,
            "tipoMime": ev.tipoMime,
            "tamanoBytes": ev.tamanoBytes
        }
        for ev in evidencias
    ]

    # 2. Obtener categorías
    categorias = service.obtener_categorias_reclamo(idReclamo)
    categorias_lista = [
        {
            "id": c.idCategoria,
            "nombre": c.nombre
        }
        for c in categorias
    ]

    # 3. Obtener localidad
    localidad = service.obtener_localidad_reclamo(reclamo.idLocalidad)
    nombre_localidad = localidad.nombre if localidad else f"Localidad ID: {reclamo.idLocalidad}"

    # 4. Obtener detalle alimento si existe
    detalle_alimento = service.obtener_detalle_alimento_reclamo(idReclamo)
    detalle_alimento_dict = None
    if detalle_alimento:
        # Formatear la fecha si es un objeto date/datetime o ya viene en string
        fecha_venc_str = None
        if detalle_alimento.fechaVencimiento:
            if hasattr(detalle_alimento.fechaVencimiento, "strftime"):
                fecha_venc_str = detalle_alimento.fechaVencimiento.strftime("%d/%m/%Y")
            else:
                fecha_venc_str = str(detalle_alimento.fechaVencimiento)

        detalle_alimento_dict = {
            "productoNombreMarca": detalle_alimento.productoNombreMarca,
            "fechaVencimiento": fecha_venc_str,
            "nroLote": detalle_alimento.nroLote,
            "estadoConservacion": detalle_alimento.estadoConservacion
        }

    # 5. Obtener inspector si está asignado
    nombre_inspector = None
    if getattr(reclamo, "idInspector", None):
        inspector = service.obtener_inspector_reclamo(reclamo.idInspector)
        if inspector:
            nombre_inspector = f"{inspector.nombre} {inspector.apellido}".strip()

    # 6. Obtener historial cronológico del reclamo
    historial_raw = service.obtener_historial_reclamo(idReclamo)
    historial_lista = [
        {
            "idHistorial": h["idHistorial"],
            "fecha": h["fechaHistorial"].strftime("%d/%m/%Y %H:%M") if h.get("fechaHistorial") else "--",
            "estado": h["nombreEstado"],
            "colorBadge": h["colorBadge"],
            "usuario": h["nombreUsuario"],
            "observaciones": h["observaciones"] or "Sin observaciones registradas"
        }
        for h in historial_raw
    ]

    # Obtenemos la última observación para el formulario (si existe)
    ultima_obs = historial_lista[-1]["observaciones"] if historial_lista else ""

    data = {
        "idReclamo": reclamo.idReclamo,
        "nroReclamo": reclamo.nroReclamo,
        "nroExpediente": reclamo.nroReclamo,
        "comercioNombre": reclamo.comercioNombre or "Sin Nombre de Fantasía",
        "idLocalidad": reclamo.idLocalidad,
        "localidadNombre": nombre_localidad,
        "calle": reclamo.calle,
        "areaCelComercio": reclamo.areaCelComercio,
        "nroCelComercio": reclamo.nroCelComercio,
        "horaApertura": reclamo.horaAperturaComercio.strftime("%H:%M") if reclamo.horaAperturaComercio else None,
        "horaCierre": reclamo.horaCierreComercio.strftime("%H:%M") if reclamo.horaCierreComercio else None,
        "latitud": reclamo.latitud,
        "longitud": reclamo.longitud,
        
        "categorias": categorias_lista,
        "categoriaDetalle": reclamo.categoriaDetalle,
        "detalleAlimento": detalle_alimento_dict,
        "evidencias": evidencias_lista,
       
        "prioridad": reclamo.prioridad,
        "idEstadoActual": reclamo.idEstadoActual,
        "fechaHoraHecho": reclamo.fechaHoraHecho.strftime("%d/%m/%Y %H:%M") if reclamo.fechaHoraHecho else None,
        "idRecurrenciaHecho": reclamo.idRecurrenciaHecho,
        "incidenteHecho": reclamo.incidenteHecho,

        "esAnonimo": reclamo.esAnonimo,
        "nomDenunciante": reclamo.nomDenunciante,
        "apeDenunciante": reclamo.apeDenunciante,
        "areaCelDenunciante": reclamo.areaCelDenunciante,
        "nroCelDenunciante": reclamo.nroCelDenunciante,
        "emailDenunciante": reclamo.emailDenunciante,

        "idInspector": reclamo.idInspector,
        "inpectorNombre": nombre_inspector,   

        "historial": historial_lista,
        "observaciones": ultima_obs,
        "notificacionVecino": reclamo.notificacionVecino or ""
    }

    return JSONResponse(status_code=status.HTTP_200_OK, content=data)

# ==========================================
# 1. RUTA ESTÁTICA /exito (PRIMERO)
# ==========================================
@router.get("/exito")
async def reclamo_exito_view(
    request: Request,
    rec: Optional[str] = Query(default=None),
    expte: Optional[str] = Query(default=None)
):
    codigo_reclamo = rec or expte or "BRO-S/N"
    return templates.TemplateResponse(
        "reclamo_exito.html",
        {
            "request": request,
            "nro_reclamo": codigo_reclamo,
            "nro_expediente": codigo_reclamo
        }
    )

@router.get("/captcha-code")
async def obtener_codigo_captcha(request: Request):
  """Genera el código de seguridad, lo guarda en la sesión y lo envía al front."""
  caracteres = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"
  codigo = "".join(random.choices(caracteres, k=6))
  request.session["captcha_valido"] = codigo
  return {"codigo": codigo}


# ==========================================
# 2. RUTA DINÁMICA /{idReclamo} (DESPUÉS)
# ==========================================
@router.put("/{idReclamo}")
async def actualizar_reclamo(
    idReclamo: int,
    datos: ReclamoUpdateSchema,
    request: Request,
    background_tasks: BackgroundTasks,
    session: Session = Depends(get_session),
):
    service = ReclamoService(session)
    id_usuario = request.session.get("user_id", 1)

    try:
        # 1. Verificar existencia del reclamo
        reclamo_existente = service.obtener_por_id(idReclamo)
        if not reclamo_existente:
            return JSONResponse(
                status_code=status.HTTP_404_NOT_FOUND,
                content={"error": "Reclamo no encontrado"},
            )

        # 2. Restricción estricta: Una vez resuelto / notificado, no se puede modificar más
        if reclamo_existente.idEstadoActual == EstadoReclamoEnum.RESUELTO:
            return JSONResponse(
                status_code=status.HTTP_400_BAD_REQUEST,
                content={"error": "Este reclamo ya ha sido resuelto y notificado. No se permiten modificaciones adicionales."},
            )

        # 2.b. Restricción: El estado RECIBIDO es de ingreso inicial y no es elegible manualmente
        if datos.idEstado == EstadoReclamoEnum.RECIBIDO:
            return JSONResponse(
                status_code=status.HTTP_400_BAD_REQUEST,
                content={"error": "El estado RECIBIDO corresponde únicamente al ingreso inicial de la denuncia."},
            )

        estado_anterior = reclamo_existente.idEstadoActual

        # 3. Guardar cambios en el reclamo e historial
        reclamo_actualizado = service.actualizar_reclamo(
            id_reclamo=idReclamo,
            datos=datos,
            id_usuario=id_usuario,
            parsear_hora_comercio_fn=parsear_hora_comercio
        )

        # 4. Disparo de correos automáticos al vecino si hubo cambio de estado
        hubo_cambio_estado = (datos.idEstado is not None and datos.idEstado != estado_anterior)
        if hubo_cambio_estado and not reclamo_actualizado.esAnonimo and reclamo_actualizado.emailDenunciante:
            email_limpio = reclamo_actualizado.emailDenunciante.strip()
            if "\r" not in email_limpio and "\n" not in email_limpio and "@" in email_limpio:
                nombre_vecino = f"{reclamo_actualizado.nomDenunciante or ''} {reclamo_actualizado.apeDenunciante or ''}".strip() or "Vecino/a"
                comercio_ref = reclamo_actualizado.comercioNombre or reclamo_actualizado.calle

                # CASO A: Pasa a EN EVALUACIÓN / EN INSPECCIÓN (2)
                if reclamo_actualizado.idEstadoActual == EstadoReclamoEnum.EN_EVALUACION_INSPECCION:
                    nombre_insp = None
                    if reclamo_actualizado.idInspector:
                        insp = service.obtener_inspector_reclamo(reclamo_actualizado.idInspector)
                        if insp:
                            nombre_insp = f"{insp.nombre} {insp.apellido}"

                    background_tasks.add_task(
                        enviar_notificacion_atencion,
                        destinatario=email_limpio,
                        nombre_completo=nombre_vecino,
                        nro_reclamo=reclamo_actualizado.nroReclamo,
                        comercio=comercio_ref,
                        inspector=nombre_insp,
                    )

                # CASO B: Pasa a RESUELTO (3)
                elif reclamo_actualizado.idEstadoActual == EstadoReclamoEnum.RESUELTO:
                    dictamen = (
                        (datos.notificacionVecino or "").strip()
                        or (datos.descripcion or "").strip()
                        or "Reclamo resuelto conforme a las actuaciones y controles del área de Bromatología."
                    )
                    background_tasks.add_task(
                        enviar_notificacion_resuelto,
                        destinatario=email_limpio,
                        nombre_completo=nombre_vecino,
                        nro_reclamo=reclamo_actualizado.nroReclamo,
                        comercio=comercio_ref,
                        comentario_resolucion=dictamen,
                    )

        return JSONResponse(
            status_code=status.HTTP_200_OK,
            content={"message": "Reclamo actualizado correctamente"},
        )

    except Exception as error:
        session.rollback()
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"error": f"Error al actualizar: {str(error)}"},
        )
    
@router.delete("/{idReclamo}")
async def delete_reclamo(
    idReclamo: int, session: Session = Depends(get_session)
):
    service = ReclamoService(session)
    exito = service.eliminar_reclamo(idReclamo)

    if exito == "no existe":
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={"error": "Reclamo no encontrado"},
        )
    else:
        return JSONResponse(
            status_code=status.HTTP_200_OK,
            content={"message": "Reclamo eliminado correctamente"},
        )


# Router público sin prefijo para el formulario de vecinos
public_router = APIRouter(tags=["Portal Vecino"])

# Si tu router tiene prefix="/reclamos", en el form de HTML la ruta debe ser /reclamos/reclamoVecino
# O bien puedes declarar la ruta sin prefix directamente
@router.post("/reclamoVecino")
@limiter.limit("5/minute")
async def registrar_reclamo_vecino(
    request: Request,
    background_tasks: BackgroundTasks,
    session: Session = Depends(get_session),
    
    #Datos del Comercio
    comercioNombre: Optional[str] = Form(None),
    idLocalidad: int = Form(...),
    calle: str = Form(...),
    areaCelComercio: Optional[str] = Form(None),
    nroCelComercio: Optional[str] = Form(None),
    horaAperturaComercio: Optional[str] = Form(None),
    horaCierreComrcio: Optional[str] = Form(None),  
    latitud: Optional[str] = Form(None),
    longitud: Optional[str] = Form(None),

    #Categorías
    categoriasJson: str = Form(...),
    categoriaDetalle: Optional[str] = Form(None),

    #Detalle del Alimento (opcionales) solo se cargan si se selcciono la categoria 1 o 2
    productoNombreMarca: Optional[str] = Form(None),
    fechaVencimiento: Optional[str] = Form(None),
    nroLote: Optional[str] = Form(None),
    estadoConservacion: Optional[str] = Form(None),

    #Detalle del Hecho
    prioridad: Optional[str] = Form(None),
    fechaHoraHecho: str = Form(...),
    idRecurrenciaHecho: Optional[str] = Form(None),
    incidenteHecho: Optional[str] = Form(None),

    #Archivos de evidencias
    evidencias: List[UploadFile] = File(default=[]),

    #Denunciante
    esAnonimo: str = Form(...),
    nomDenunciante: Optional[str] = Form(None),
    apeDenunciante: Optional[str] = Form(None),
    areaCelDenunciante: Optional[str] = Form(None),
    nroCelDenunciante: Optional[str] = Form(None),
    emailDenunciante: Optional[str] = Form(None),

    #Declaración Jurada y Captcha
    aceptaDeclaracionJurada: Optional[str] = Form(None),
    form_token: Optional[str] = Form(None),
    captchaInput: Optional[str] = Form(None),
):
    try:
        # VERIFICAR EL TOKEN (Solo lectura, NO QUEMAR AÚN)
        token_sesion = request.session.get("form_token_valido")
        if not form_token or not token_sesion or form_token != token_sesion:
            return JSONResponse(
                status_code=status.HTTP_400_BAD_REQUEST,
                content={
                    "status": "error",
                    "detail": "Este trámite ya fue completado. Si desea ingresar un nuevo reclamo, recargue la página."
                }
            )
        
        # VERIFICAR EL CAPTCHA CONTRA LA SESIÓN 
        codigo_sesion = request.session.get("captcha_valido")
        if (
            not captchaInput
            or not codigo_sesion
            or captchaInput.strip().upper() != codigo_sesion.upper()
        ):
            return JSONResponse(
                status_code=status.HTTP_400_BAD_REQUEST,
                content={
                    "status": "error",
                    "detail": (
                        "El código de seguridad ingresado es incorrecto o expiró."
                        " Intente nuevamente."
                    ),
                },
            )
        # Consumir el captcha para evitar reutilización
        request.session.pop("captcha_valido", None)

        # Conversiones numéricas seguras
        area_comercio_int = int(areaCelComercio) if areaCelComercio and areaCelComercio.isdigit() else None
        nro_comercio_int = int(nroCelComercio) if nroCelComercio and nroCelComercio.isdigit() else None
        
        area_denun_int = int(areaCelDenunciante) if areaCelDenunciante and areaCelDenunciante.isdigit() else None
        nro_denun_int = int(nroCelDenunciante) if nroCelDenunciante and nroCelDenunciante.isdigit() else None
        
        lat_float = float(latitud) if latitud and latitud.strip() else None
        lon_float = float(longitud) if longitud and longitud.strip() else None

        recurrencia_int = int(idRecurrenciaHecho) if idRecurrenciaHecho and idRecurrenciaHecho.isdigit() else None

        # Parsear horarios de apertura y cierre
        dt_apertura = parsear_hora_comercio(horaAperturaComercio)
        dt_cierre = parsear_hora_comercio(horaCierreComrcio)

        # Parsear categorías
        categorias_db = []

        #Ver qué llega exactamente en el campo Form
        #print(f"\n--- [DEBUG] Raw categoriasJson: {repr(categoriasJson)} ---")

        if categoriasJson and categoriasJson.strip():
            categorias_data = json.loads(categoriasJson) if categoriasJson else []
         
            # Asegurar que sea una lista
            if isinstance(categorias_data, list):
                ids_categorias = []
                for c in categorias_data:
                    val = c.get("idCategoria") if isinstance(c, dict) else c
                    try:
                        if val is not None:
                            ids_categorias.append(int(val))
                    except (ValueError, TypeError) as err:
                        continue

                # Eliminar duplicados manteniendo orden
                ids_categorias = list(dict.fromkeys(ids_categorias))
                
                # Ver los IDs limpios que se mandan al servicio
                #print(f"[DEBUG] IDs extraídos finales: {ids_categorias}")

                if ids_categorias:
                    categoria_service = CategoriaService(session)
                    categorias_db = categoria_service.listar_categoriasSoloSeleccionadas(ids_categorias)
                
        # Determinar flag anónimo
        es_anonimo_bool = str(esAnonimo).strip().lower() in ("true", "1", "yes")

        prioridad_bool = str(prioridad).strip().lower() in ("true", "1", "on", "yes")

        # Parsear fecha del hecho
        try:
            fecha_hecho_dt = datetime.fromisoformat(fechaHoraHecho)
        except (ValueError, TypeError):
            fecha_hecho_dt = datetime.now()

       
        # Procesar Detalle Alimento a list[dict]
        # Si se agregá un campo Form detalleAlimentoJson en el endpoint, parsealo acá.
        # Por ahora dejamos la lista lista para el service:
        detalle_alimento_lista_dict: list[dict] = []

        # Se verifica si al menos cargó el nombre del producto o alguno de los campos
        tiene_datos_alimento = any([
            productoNombreMarca and productoNombreMarca.strip(),
            fechaVencimiento and fechaVencimiento.strip(),
            nroLote and nroLote.strip(),
            estadoConservacion and estadoConservacion.strip()
        ])

        if tiene_datos_alimento:
            # Parsear fecha de vencimiento si viene con valor
            fecha_venc_parsed = None
            if fechaVencimiento and fechaVencimiento.strip():
                try:
                    # El input type="date" envía siempre formato YYYY-MM-DD
                    fecha_venc_parsed = datetime.strptime(fechaVencimiento.strip(), "%Y-%m-%d").date()
                except ValueError:
                    fecha_venc_parsed = None

            item_alimento = {
                "productoNombreMarca": productoNombreMarca.strip() if productoNombreMarca else None,
                "fechaVencimiento": fecha_venc_parsed,  # o fechaVencimiento.strip() si tu modelo usa string
                "nroLote": nroLote.strip() if nroLote else None,
                "estadoConservacion": estadoConservacion.strip() if estadoConservacion else None,
            }
            detalle_alimento_lista_dict.append(item_alimento)

        print(f"[DEBUG] Detalle Alimento procesado: {detalle_alimento_lista_dict}")

        # Filtrar archivos de evidencias válidos
        archivos_validos = [f for f in evidencias if f.filename and f.filename.strip()]

        # Generar número de reclamo
        anio = datetime.now().year
        num_aleatorio = random.randint(1000, 9999)
        nro_reclamo = f"REC-BROM-{anio}-{num_aleatorio}"

        # Obtener usuario de sesión de forma segura (None si es vecino público)
        usuario_actual = request.session.get("user_id")

        # Crear instancia del ReclamoModel
        nuevo_reclamo_instancia = ReclamoModel(
            nroReclamo=nro_reclamo,
            comercioNombre=comercioNombre.strip() if comercioNombre and comercioNombre.strip() else "Sin Nombre de Fantasía",
            idLocalidad=idLocalidad,
            calle=calle.strip(),
            latitud=lat_float,
            longitud=lon_float,
            areaCelComercio=area_comercio_int,
            nroCelComercio=nro_comercio_int,
            horaAperturaComercio=dt_apertura,
            horaCierreComercio=dt_cierre,
            categoriaDetalle=categoriaDetalle.strip() if categoriaDetalle else None,
            prioridad=prioridad_bool,
            fechaHoraHecho=fecha_hecho_dt,
            idRecurrenciaHecho=recurrencia_int,
            incidenteHecho=incidenteHecho.strip() if incidenteHecho else None,
            esAnonimo=es_anonimo_bool,
            nomDenunciante=None if es_anonimo_bool else (nomDenunciante.strip() if nomDenunciante else None),
            apeDenunciante=None if es_anonimo_bool else (apeDenunciante.strip() if apeDenunciante else None),
            areaCelDenunciante=None if es_anonimo_bool else area_denun_int,
            nroCelDenunciante=None if es_anonimo_bool else nro_denun_int,
            emailDenunciante=None if es_anonimo_bool else (emailDenunciante.strip() if emailDenunciante else None),
            aceptaDeclaracionJurada=bool(aceptaDeclaracionJurada),
            idEstadoActual=EstadoReclamoEnum.RECIBIDO,
            idUsuarioCrear=usuario_actual,
            idUsuarioMod=usuario_actual,
            fechaMod=datetime.now()
        )

        # 7. LLAMADA AL SERVICE (con await respetando su firma exacta)
        service = ReclamoService(session)
        nuevo_reclamo = await service.nuevo_reclamo_publico(
            nuevo_Reclamo=nuevo_reclamo_instancia,
            detalleAlimento=detalle_alimento_lista_dict,
            categorias=categorias_db,
            archivos_evidencias=archivos_validos
        )
               

        # --- FILTRO ANTI HEADER-INJECTION Y DISPARO DE CORREO ---
        # Si es identificado con email válido: se envía al vecino con copia (CC) a Bromatología.
        # Si es anónimo (o sin email válido): se envía aviso interno a Bromatología.
        # -------------------------------------------------------------
        comercio_referencia = (
            nuevo_reclamo.comercioNombre or nuevo_reclamo.calle
        )
        descripcion_correo = incidenteHecho or "Sin descripción detallada"
        email_enviado_vecino = False

        if not es_anonimo_bool and emailDenunciante:
            email_limpio = emailDenunciante.strip()
            # Prevenir inyección de saltos de línea (CRLF) en cabeceras SMTP
            if (
                "\r" not in email_limpio
                and "\n" not in email_limpio
                and "@" in email_limpio
            ):
                nombre_vecino = (
                    f"{nomDenunciante or ''} {apeDenunciante or ''}".strip()
                    or "Vecino/a"
                )

                background_tasks.add_task(
                    enviar_notificacion_reclamo,
                    destinatario=email_limpio,
                    nombre_completo=nombre_vecino,
                    nro_reclamo=nuevo_reclamo.nroReclamo,
                    comercio=comercio_referencia,
                    descripcion=descripcion_correo,
                )
                email_enviado_vecino = True

        if not email_enviado_vecino:
            background_tasks.add_task(
                enviar_notificacion_reclamo_anonimo_interno,
                nro_reclamo=nuevo_reclamo.nroReclamo,
                comercio=comercio_referencia,
                descripcion=descripcion_correo,
            )
       
        return JSONResponse(
            status_code=status.HTTP_201_CREATED,
            content={
                "status": "ok",
                "nroReclamo": nuevo_reclamo.nroReclamo,
                "nroExpediente": nuevo_reclamo.nroReclamo,
                "mensaje": "Reclamo generado exitosamente",
                "redirect": f"/reclamos/exito?rec={nuevo_reclamo.nroReclamo}"
            }
        )

    except Exception as error:
        session.rollback()
        print(f"[ERROR BACKEND RECLAMO]: {error}")
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"status": "error", "detail": str(error)}
        )

