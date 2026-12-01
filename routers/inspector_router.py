from fastapi import APIRouter, Depends, Body, Form, Request, status
from typing import List
from sqlmodel import Session
from fastapi.responses import RedirectResponse, JSONResponse
from config.conexion import get_session
from fastapi.templating import Jinja2Templates
from datetime import datetime

from models.inspector_model import InspectorModel
from services.inspector_service import InspectorService
from services.reclamo_service import ReclamoService

router = APIRouter()
templates = Jinja2Templates(directory="templates")

@router.get("/inspectores")
async def get_inspectores(request: Request, session: Session = Depends(get_session)):
    service = InspectorService(session)  
    inspectores = service.listar_inspectores() 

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
        "listar_inspectores.html", 
        { 
            "request": request,
            "metricas": metricas,
            "inspectores": inspectores
        },
        media_type="text/html; charset=utf-8"
    )

@router.post("/agregar_inspector")
async def agregar_inspector_post(
    request: Request,
    nombre: str = Form(...),
    apellido: str = Form(...),
    session: Session = Depends(get_session)
):
    nuevo_inspector = InspectorModel(
        nombre=nombre.strip().upper(),
        apellido=apellido.strip().upper(),
        idUsuarioCrear=request.session.get("user_id")
    )
    
    service = InspectorService(session)
    service.crear_inspector(nuevo_inspector)
    
    return RedirectResponse("/inspectores", status_code=303)

@router.put("/inspector/{idInspector}")
async def update_inspector(
    idInspector: int,
    inspector_data: dict = Body(...),
    session: Session = Depends(get_session)
):
    service = InspectorService(session)
    inspector = service.obtener_inspector_por_id(idInspector)
    
    if not inspector:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={"error": "Inspector no encontrado"}
        )
    
    inspector.nombre = inspector_data.get("nombre", "").strip().upper()
    inspector.apellido = inspector_data.get("apellido", "").strip().upper()
    
    service.actualizar_inspector(inspector)
    return {"message": "Inspector actualizado con éxito"}

@router.delete("/inspector/{idInspector}")
async def delete_inspector(
    idInspector: int,
    session: Session = Depends(get_session)
):
    service = InspectorService(session)
    exito = service.eliminar_inspector(idInspector)

    if exito == "no existe":
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={"error": "Inspector no encontrado"}
        )
    elif exito == "relacionado":
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content={"error": "No se puede eliminar el Inspector porque está asignado a un expediente o reclamo"}
        )
    elif exito != "exito":
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"error": "Ocurrió un error inesperado al intentar eliminar el inspector"}
        )
    
    return JSONResponse(
        status_code=status.HTTP_200_OK,
        content={"message": "Inspector eliminado exitosamente"}
    )