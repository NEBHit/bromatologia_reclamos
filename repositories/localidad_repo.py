from sqlmodel import Session, select
from typing import List, Optional
from models.localidad_model import LocalidadModel
from models.reclamo_model import ReclamoModel

def get_all(session: Session) -> List[LocalidadModel]:
    return session.exec(select(LocalidadModel).order_by(LocalidadModel.nombre)).all()

def get_by_id(session: Session, id: int) -> Optional[LocalidadModel]:
    return session.get(LocalidadModel, id)

def create(session: Session, localidad: LocalidadModel) -> LocalidadModel:
    session.add(localidad)
    session.commit()
    session.refresh(localidad)
    return localidad

def update(session: Session, localidad: LocalidadModel) -> LocalidadModel:
    session.add(localidad)
    session.commit()
    session.refresh(localidad)
    return localidad

def delete(session: Session, localidad: LocalidadModel):
    session.delete(localidad)
    session.commit()

def count_reclamos_asociados(session: Session, id_localidad: int) -> int:
    """Verifica si existen reclamos registrados en esta localidad."""
    statement = select(ReclamoModel).where(ReclamoModel.idLocalidad == id_localidad)
    resultado = session.exec(statement).first()
    return 1 if resultado else 0