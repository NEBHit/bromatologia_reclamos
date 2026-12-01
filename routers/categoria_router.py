from fastapi import APIRouter, Depends, Body, Form, Request, status
from typing import Optional
from sqlmodel import Session
from fastapi.responses import RedirectResponse, JSONResponse
from fastapi.templating import Jinja2Templates
from datetime import datetime

from config.conexion import get_session
from models.categoria_model import CategoriaModel
from services.categoria_service import CategoriaService
from services.reclamo_service import ReclamoService

router = APIRouter()
templates = Jinja2Templates(directory="templates")

@router.get("/categorias")
async def get_categorias(request: Request, session: Session = Depends(get_session)):
    service = CategoriaService(session)
    categorias = service.listar_categorias()
    proximo_orden = service.obtener_proximo_orden()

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
        "listar_categorias.html", 
        {
            "request": request,
            "metricas": metricas,
            "categorias": categorias,
            "proximo_orden": proximo_orden
        },
        media_type="text/html; charset=utf-8"
    )

@router.post("/agregar_categoria")
async def agregar_categoria_post(
    request: Request,
    nombre: str = Form(...),
    orden: int = Form(...),
    requiereDetalle: Optional[str] = Form(None),
    session: Session = Depends(get_session)
):
    requiere_detalle_bool = requiereDetalle in ("on", "true", "1", "True")

    nueva_categoria = CategoriaModel(
        nombre=nombre.strip().upper(),
        orden=max(1, int(orden)),
        requiereDetalle=requiere_detalle_bool
    )

    service = CategoriaService(session)
    service.crear_categoria(nueva_categoria)

    return RedirectResponse("/categorias", status_code=303)

@router.put("/categoria/{idCategoria}")
async def update_categoria(
    idCategoria: int,
    categoria_data: dict = Body(...),
    session: Session = Depends(get_session)
):
    service = CategoriaService(session)
    nombre = categoria_data.get("nombre", "").strip().upper()
    orden = max(1, int(categoria_data.get("orden", 1)))
    requiere_detalle = bool(categoria_data.get("requiereDetalle", False))

    categoria_actualizada = service.actualizar_categoria(
        id_categoria=idCategoria,
        nombre=nombre,
        nuevo_orden=orden,
        requiere_detalle=requiere_detalle
    )

    if not categoria_actualizada:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={"error": "Categoría no encontrada"}
        )

    return {"message": "Categoría actualizada y orden reacomodado con éxito"}

@router.delete("/categoria/{idCategoria}")
async def delete_categoria(
    idCategoria: int,
    session: Session = Depends(get_session)
):
    service = CategoriaService(session)
    resultado = service.eliminar_categoria(idCategoria)

    if resultado == "no existe":
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={"error": "Categoría no encontrada"}
        )
    elif resultado == "relacionado":
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content={"error": "No se puede eliminar la Categoría porque está asignada a uno o más reclamos"}
        )
    elif resultado != "exito":
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"error": "Ocurrió un error inesperado al intentar eliminar la categoría"}
        )

    return JSONResponse(
        status_code=status.HTTP_200_OK,
        content={"message": "Categoría eliminada exitosamente"}
    )