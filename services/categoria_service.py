from sqlmodel import Session
from typing import List, Optional
from models.categoria_model import CategoriaModel
from repositories import categoria_repo

class CategoriaService:
    def __init__(self, session: Session):
        self.session = session

    def listar_categorias(self) -> List[CategoriaModel]:
        return categoria_repo.get_all(self.session)

    def obtener_categoria_por_id(self, id: int) -> Optional[CategoriaModel]:
        return categoria_repo.get_by_id(self.session, id)

    def obtener_proximo_orden(self) -> int:
        return categoria_repo.get_max_orden(self.session) + 1

    def listar_categoriasSoloSeleccionadas(self, ) -> List[CategoriaModel]:
        return categoria_repo.get_all(self.session)
           
    def listar_categoriasSoloSeleccionadas(self, ids: List[int]) -> List[CategoriaModel]:
        """Retorna las categorías seleccionadas por el usuario."""
        # Se filtran solo valores enteros válidos por seguridad
        ids_limpios = [int(i) for i in ids if str(i).isdigit()]
        return categoria_repo.get_all_idsSelect(self.session, ids_limpios)

    def listar_activas(self) -> List[CategoriaModel]:
        return categoria_repo.get_activas(self.session)

    def crear_categoria(self, nueva_categoria: CategoriaModel) -> CategoriaModel:
        # Si el orden indicado ya está en uso o colisiona, se desplazan las siguientes hacia adelante
        categoria_repo.desplazar_orden_crear(self.session, nueva_categoria.orden)
        return categoria_repo.create(self.session, nueva_categoria)

    def actualizar_categoria(self, id_categoria: int, nombre: str, nuevo_orden: int, requiere_detalle: bool) -> Optional[CategoriaModel]:
        categoria = categoria_repo.get_by_id(self.session, id_categoria)
        if not categoria:
            return None

        orden_anterior = categoria.orden

        # Si cambió el número de orden, reacomodamos las categorías intermedias
        if orden_anterior != nuevo_orden:
            categoria_repo.reacomodar_orden_editar(self.session, id_categoria, orden_anterior, nuevo_orden)

        categoria.nombre = nombre
        categoria.orden = nuevo_orden
        categoria.requiereDetalle = requiere_detalle

        return categoria_repo.update(self.session, categoria)

    def eliminar_categoria(self, id: int) -> str:
        categoria = categoria_repo.get_by_id(self.session, id)
        if not categoria:
            return "no existe"

        # No permitir borrar si está vinculada a reclamos
        if categoria_repo.count_reclamos_asociados(self.session, id) > 0:
            return "relacionado"

        orden_eliminado = categoria.orden
        try:
            categoria_repo.delete(self.session, categoria)
            # Recompactar el orden para no dejar saltos vacíos
            categoria_repo.desplazar_orden_eliminar(self.session, orden_eliminado)
            self.session.commit()
            return "exito"
        except Exception:
            self.session.rollback()
            return "relacionado"