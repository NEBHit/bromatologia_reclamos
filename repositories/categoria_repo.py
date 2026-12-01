from sqlmodel import Session, select
from typing import List, Optional
from models.categoria_model import CategoriaModel

try:
    from models.reclamoCategoria_model import ReclamoCategoriaModel
except ImportError:
    ReclamoCategoriaModel = None

def get_all(session: Session) -> List[CategoriaModel]:
    return session.exec(select(CategoriaModel).order_by(CategoriaModel.orden, CategoriaModel.nombre)).all()

def get_all_idsSelect(session: Session, ids: List[int]) -> List[CategoriaModel]:
    if not ids:
        return []
        
    statement = select(CategoriaModel).where(CategoriaModel.idCategoria.in_(ids))
    return session.exec(statement).all()

def get_activas(session: Session) -> List[CategoriaModel]:
    return session.exec(
        select(CategoriaModel)
        .where(CategoriaModel.activa == True)
        .order_by(CategoriaModel.orden)
    ).all()

def get_by_id(session: Session, id: int) -> Optional[CategoriaModel]:
    return session.get(CategoriaModel, id)

def get_max_orden(session: Session) -> int:
    """Devuelve el orden más alto actual o 0 si no hay categorías."""
    categorias = session.exec(select(CategoriaModel)).all()
    if not categorias:
        return 0
    return max((c.orden for c in categorias if c.orden is not None), default=0)

def desplazar_orden_crear(session: Session, orden_nuevo: int):
    """Desplaza hacia adelante (+1) todas las categorías con orden >= orden_nuevo."""
    categorias_a_mover = session.exec(
        select(CategoriaModel).where(CategoriaModel.orden >= orden_nuevo)
    ).all()
    for cat in categorias_a_mover:
        cat.orden += 1
        session.add(cat)
    session.flush()

def reacomodar_orden_editar(session: Session, id_categoria: int, orden_anterior: int, orden_nuevo: int):
    """Reajusta las posiciones intermedias al mover una categoría de lugar."""
    if orden_nuevo < orden_anterior:
        # Se movió hacia arriba: las que estaban en el medio bajan (+1)
        afectadas = session.exec(
            select(CategoriaModel).where(
                CategoriaModel.idCategoria != id_categoria,
                CategoriaModel.orden >= orden_nuevo,
                CategoriaModel.orden < orden_anterior
            )
        ).all()
        for cat in afectadas:
            cat.orden += 1
            session.add(cat)
    elif orden_nuevo > orden_anterior:
        # Se movió hacia abajo: las que estaban en el medio suben (-1)
        afectadas = session.exec(
            select(CategoriaModel).where(
                CategoriaModel.idCategoria != id_categoria,
                CategoriaModel.orden <= orden_nuevo,
                CategoriaModel.orden > orden_anterior
            )
        ).all()
        for cat in afectadas:
            cat.orden -= 1
            session.add(cat)
    session.flush()

def desplazar_orden_eliminar(session: Session, orden_eliminado: int):
    """Cierra el hueco (-1) de todas las categorías posteriores a la eliminada."""
    posteriores = session.exec(
        select(CategoriaModel).where(CategoriaModel.orden > orden_eliminado)
    ).all()
    for cat in posteriores:
        cat.orden -= 1
        session.add(cat)
    session.flush()

def create(session: Session, categoria: CategoriaModel) -> CategoriaModel:
    session.add(categoria)
    session.commit()
    session.refresh(categoria)
    return categoria

def update(session: Session, categoria: CategoriaModel) -> CategoriaModel:
    session.add(categoria)
    session.commit()
    session.refresh(categoria)
    return categoria

def delete(session: Session, categoria: CategoriaModel):
    session.delete(categoria)
    session.commit()

def count_reclamos_asociados(session: Session, id_categoria: int) -> int:
    if ReclamoCategoriaModel:
        statement = select(ReclamoCategoriaModel).where(ReclamoCategoriaModel.idCategoria == id_categoria)
        resultado = session.exec(statement).first()
        return 1 if resultado else 0
    return 0