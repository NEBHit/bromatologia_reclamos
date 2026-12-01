from fastapi import APIRouter, Depends, Body, Form, Request, status
from typing import Optional
from sqlmodel import Session
from fastapi.responses import RedirectResponse, JSONResponse
from fastapi.templating import Jinja2Templates
from datetime import datetime

from config.conexion import get_session
from models.localidad_model import LocalidadModel
from services.localidad_service import LocalidadService
from services.reclamo_service import ReclamoService

router = APIRouter()
templates = Jinja2Templates(directory="templates")

@router.get("/localidades")
async def get_localidades(request: Request, session: Session = Depends(get_session)):
    service = LocalidadService(session)
    localidades = service.listar_localidades()

    # Tarjetas superiores del layout
    serviceR = ReclamoService(session)
    anio_actual = datetime.now().year
    reclamos_todos = serviceR.listar_todos_conEstado()
    reclamos_anio = [
        r for r in reclamos_todos
        if (r.get("fechaIngresoSistema") or r.get("fechaHoraHecho") or datetime.now()).year == anio_actual
    ]
    metricas = serviceR.calcular_metricas(reclamos_anio)
    
    return templates.TemplateResponse(
        "listar_localidades.html", 
        {
            "request": request,
            "metricas": metricas,
            "localidades": localidades
        },
        media_type="text/html; charset=utf-8"
    )

@router.post("/agregar_localidad")
async def agregar_localidad_post(
    request: Request,
    nombre: str = Form(...),
    codigoPostal: Optional[str] = Form(None),
    session: Session = Depends(get_session)
):
    nueva_localidad = LocalidadModel(
        nombre=nombre.strip().upper(),
        codigoPostal=codigoPostal.strip().upper() if codigoPostal else None,
        idUsuarioCrear=request.session.get("user_id")
    )

    service = LocalidadService(session)
    service.crear_localidad(nueva_localidad)

    return RedirectResponse("/localidades", status_code=303)

@router.put("/localidad/{idLocalidad}")
async def update_localidad(
    idLocalidad: int,
    localidad_data: dict = Body(...),
    session: Session = Depends(get_session)
):
    service = LocalidadService(session)
    localidad = service.obtener_localidad_por_id(idLocalidad)

    if not localidad:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={"error": "Localidad no encontrada"}
        )

    localidad.nombre = localidad_data.get("nombre", "").strip().upper()
    if hasattr(localidad, "codigoPostal"):
        localidad.codigoPostal = (localidad_data.get("codigoPostal") or "").strip().upper()

    service.actualizar_localidad(localidad)
    return {"message": "Localidad actualizada con éxito"}

@router.delete("/localidad/{idLocalidad}")
async def delete_localidad(
    idLocalidad: int,
    session: Session = Depends(get_session)
):
    service = LocalidadService(session)
    resultado = service.eliminar_localidad(idLocalidad)

    if resultado == "no existe":
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={"error": "Localidad no encontrada"}
        )
    elif resultado == "relacionado":
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content={"error": "No se puede eliminar la Localidad porque tiene reclamos o denuncias asociadas"}
        )
    elif resultado != "exito":
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"error": "Ocurrió un error inesperado al intentar eliminar la localidad"}
        )

    return JSONResponse(
        status_code=status.HTTP_200_OK,
        content={"message": "Localidad eliminada exitosamente"}
    )