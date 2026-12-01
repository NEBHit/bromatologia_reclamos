from typing import List, Optional
from sqlmodel import Session, select
from models.historialEstadoReclamo_model import HistorialEstadoReclamoModel
from models.estadoReclamo_model import EstadoReclamoModel
from models.usuario_model import UsuarioModel


def get_by_id(session: Session, id_historial: int) -> Optional[HistorialEstadoReclamoModel]:
    return session.get(HistorialEstadoReclamoModel, id_historial)

def get_by_reclamo_id(session: Session, id_reclamo: int):
    """
    Obtiene todos los registros del historial con el nombre del estado, 
    color del badge y el nombre de usuario operador, ordenados cronológicamente.
    """
    stmt = (
        select(
            HistorialEstadoReclamoModel,
            EstadoReclamoModel.nombre.label("nombreEstado"),
            EstadoReclamoModel.colorBadge.label("colorBadge"),
            UsuarioModel.usuario.label("nombreUsuario")
        )
        .outerjoin(EstadoReclamoModel, EstadoReclamoModel.idEstadoReclamo == HistorialEstadoReclamoModel.idEstadoReclamo)
        .outerjoin(UsuarioModel, UsuarioModel.idUsuario == HistorialEstadoReclamoModel.idUsuario)
        .where(HistorialEstadoReclamoModel.idReclamo == id_reclamo)
        .order_by(HistorialEstadoReclamoModel.fechaHistorial.asc())
    )
    resultados = session.exec(stmt).all()

    lista = []
    for hist, nombre_estado, color_badge, usuario in resultados:
        item = hist.model_dump()
        item["nombreEstado"] = nombre_estado or "Sin Estado"
        item["colorBadge"] = color_badge or "badge badge-secondary"
        item["nombreUsuario"] = usuario or "Sistema / Vecino"
        lista.append(item)

    return lista

def create(session: Session, historial: HistorialEstadoReclamoModel) -> HistorialEstadoReclamoModel:
    session.add(historial)
    session.commit()
    session.refresh(historial)
    return historial

def delete(session: Session, historial: HistorialEstadoReclamoModel):
    session.delete(historial)
    session.commit()

# =========================================================================
# FUNCIONES PARA RECUPERAR EL ÚLTIMO HISTORIAL Y ACTUALIZAR SUS OBSERVACIONES
# =========================================================================
def get_ultimo_by_reclamo_id(session: Session, id_reclamo: int) -> Optional[HistorialEstadoReclamoModel]:
    """
    Obtiene la entrada más reciente del historial del reclamo para poder 
    actualizar sus observaciones si no cambió de estado.
    """
    stmt = (
        select(HistorialEstadoReclamoModel)
        .where(HistorialEstadoReclamoModel.idReclamo == id_reclamo)
        .order_by(HistorialEstadoReclamoModel.fechaHistorial.desc())
    )
    return session.exec(stmt).first()


def update(session: Session, historial: HistorialEstadoReclamoModel) -> HistorialEstadoReclamoModel:
    """Actualiza los datos (por ejemplo observaciones) de un historial existente."""
    session.add(historial)
    session.commit()
    session.refresh(historial)
    return historial