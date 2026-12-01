from sqlmodel import Session, select
from models.inspector_model import InspectorModel
from typing import List, Optional

def get_all(session: Session) -> List[InspectorModel]:
    return session.exec(select(InspectorModel).order_by(InspectorModel.apellido)).all()

def get_by_id(session: Session, id: int) -> Optional[InspectorModel]:
    return session.get(InspectorModel, id)

def create(session: Session, inspector: InspectorModel) -> InspectorModel:
    session.add(inspector)
    session.commit()
    session.refresh(inspector)
    return inspector

def update(session: Session, inspector: InspectorModel) -> InspectorModel:
    session.add(inspector)
    session.commit()
    session.refresh(inspector)
    return inspector

def delete(session: Session, inspector: InspectorModel):
    session.delete(inspector)
    session.commit()

def count_reclamos_asociados(session: Session, id_inspector: int) -> int:
    """Verifica si existen reclamos o expedientes asignados a este inspector."""
    from models.reclamo_model import ReclamoModel
    statement = select(ReclamoModel).where(ReclamoModel.idInspector == id_inspector)
    resultado = session.exec(statement).first()
    return 1 if resultado else 0
