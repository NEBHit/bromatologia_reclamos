from sqlmodel import Session
from typing import List, Optional
from models.localidad_model import LocalidadModel
from repositories import localidad_repo

class LocalidadService:
    def __init__(self, session: Session):
        self.session = session

    def listar_localidades(self) -> List[LocalidadModel]:
        return localidad_repo.get_all(self.session)

    def obtener_localidad_por_id(self, id: int) -> Optional[LocalidadModel]:
        return localidad_repo.get_by_id(self.session, id)

    def crear_localidad(self, nueva_localidad: LocalidadModel) -> LocalidadModel:
        return localidad_repo.create(self.session, nueva_localidad)

    def actualizar_localidad(self, update_localidad: LocalidadModel) -> Optional[LocalidadModel]:
        localidad = localidad_repo.get_by_id(self.session, update_localidad.idLocalidad)
        if not localidad:
            return None
        localidad.nombre = update_localidad.nombre
        if hasattr(localidad, "codigoPostal"):
            localidad.codigoPostal = update_localidad.codigoPostal
        return localidad_repo.update(self.session, localidad)

    def eliminar_localidad(self, id: int) -> str:
        localidad = localidad_repo.get_by_id(self.session, id)
        if not localidad:
            return "no existe"

        # Validar si tiene reclamos asociados antes de borrar
        if localidad_repo.count_reclamos_asociados(self.session, id) > 0:
            return "relacionado"

        try:
            localidad_repo.delete(self.session, localidad)
            return "exito"
        except Exception:
            self.session.rollback()
            return "relacionado"