import os
from datetime import datetime
from typing import List, Optional
from fastapi import UploadFile
from sqlmodel import Session

from models.constante import EstadoReclamoEnum
from models.reclamo_model import ReclamoModel
from models.detalleAlimentoReclamo_model import DetalleAlimentoReclamoModel
from models.evidencia_model import EvidenciaModel
from models.historialEstadoReclamo_model import HistorialEstadoReclamoModel
from models.reclamoCategoria_model import ReclamoCategoriaModel


from repositories import reclamo_repo
from repositories import reclamoCategoria_repo
from repositories import detalleAlimentoReclamo_repo
from repositories import historialEstadoReclamo_repo
from repositories import evidencia_repo

class ReclamoService:
    def __init__(self, session: Session):
        self.session = session

    def listar_todos(self) -> List[ReclamoModel]:
        return reclamo_repo.get_all(self.session)

    def listar_todos_conEstado(self):
        """Retorna todos los reclamos con la descripción y color del estado."""
        return reclamo_repo.get_all_Estado(self.session)

    def calcular_metricas(self, reclamos_anio: list) -> dict:
        """Calcula los totales para las tarjetas superiores del panel."""
        metricas = {
            "recibidos": 0,
            "evaluacion": 0,
            "inspeccion": 0,
            "evaluacion_inspeccion": 0,
            "resueltos": 0,
            "total": len(reclamos_anio)
        }

        for item in reclamos_anio:
            # item puede ser dict o tener atributo nombreEstado
            nombre = (item.get("nombreEstado") if isinstance(item, dict) else getattr(item, "nombreEstado", "")) or ""
            n_upper = nombre.upper()

            if "RECIB" in n_upper:
                metricas["recibidos"] += 1
            elif "EVALUA" in n_upper or "INSPEC" in n_upper:
                metricas["evaluacion_inspeccion"] += 1
                metricas["evaluacion"] += 1
                metricas["inspeccion"] += 1
            elif "RESUELT" in n_upper or "NOTIF" in n_upper:
                metricas["resueltos"] += 1

        return metricas

    def obtener_por_id(self, id_reclamo: int) -> Optional[ReclamoModel]:
        return reclamo_repo.get_by_id(self.session, id_reclamo)

    def obtener_categorias_reclamo(self, id_reclamo: int):
        return reclamo_repo.get_categorias_reclamo(self.session, id_reclamo)

    def obtener_evidencias_reclamo(self, id_reclamo: int):
        return reclamo_repo.get_evidencias_reclamo(self.session, id_reclamo)

    def obtener_detalle_alimento_reclamo(self, id_reclamo: int):
        return reclamo_repo.get_detalle_alimento_reclamo(self.session, id_reclamo)

    def obtener_localidad_reclamo(self, id_localidad: int):
        return reclamo_repo.get_localidad_reclamo(self.session, id_localidad)

    def obtener_inspector_reclamo(self, id_Inspector: int):
        return reclamo_repo.get_inspector_reclamo(self.session, id_Inspector)

    def obtener_por_nro_reclamo(self, nro_reclamo: str) -> Optional[ReclamoModel]:
        return reclamo_repo.get_by_nro_reclamo(self.session, nro_reclamo)

    def obtener_por_expediente(self, nro_expediente: str) -> Optional[ReclamoModel]:
        """Alias retrocompatible para búsqueda por número de reclamo."""
        return self.obtener_por_nro_reclamo(nro_expediente)

    def listar_por_estado(self, id_estado: int) -> List[ReclamoModel]:
        return reclamo_repo.get_by_estado(self.session, id_estado)

    def verificar_reclamo_duplicado_reciente(self, calle: str, minutos: int = 2) -> Optional[ReclamoModel]:
        if not calle:
            return None
        return reclamo_repo.buscar_duplicado_reciente(session=self.session, calle=calle, minutos=minutos)

    async def nuevo_reclamo_publico(
        self,
        nuevo_Reclamo: ReclamoModel,
        detalleAlimento: list[dict],
        categorias: list[dict],
        archivos_evidencias: List[UploadFile],
        upload_dir: str = "static/uploads"
    ) -> ReclamoModel:
        """
        Coordina la creación completa del reclamo público:
        1. Persiste el ReclamoModel principal vía reclamo_repo.
        2. Registra el Historial inicial vía historialEstadoReclamo_repo.
        3. Persiste Detalles de Alimentos si existen vía detalleAlimentoReclamo_repo.
        4. Guarda archivos físicos y crea registros vía evidencia_repo.
        """
        # Persistir reclamo en BD a través de su repositorio
        reclamo_guardado = reclamo_repo.create(self.session, nuevo_Reclamo)

        # Persistir relación N a N (Reclamo <-> Categorías) 
        if categorias:
            for cat in categorias:
                reclamoCategoria = ReclamoCategoriaModel(
                    idReclamo = reclamo_guardado.idReclamo,
                    idCategoria = cat.idCategoria
                )
                reclamoCategoria_repo.create(self.session, reclamoCategoria)

        # Registrar entrada inicial en el Historial a través de su repositorio
        historial_inicial = HistorialEstadoReclamoModel(
            idReclamo=reclamo_guardado.idReclamo,
            idEstadoReclamo=EstadoReclamoEnum.RECIBIDO,
            idUsuario=reclamo_guardado.idUsuarioCrear,
            fechaHistorial=datetime.now(),
            observaciones="Ingreso del reclamo desde el portal web municipal"
        )

        historialEstadoReclamo_repo.create(self.session, historial_inicial)

        # Procesar y persistir Detalle de Alimento si se proporcionó
        if detalleAlimento:
            for item in detalleAlimento:
                nuevo_detalle_alimento = DetalleAlimentoReclamoModel(
                    idReclamo=reclamo_guardado.idReclamo,
                    productoNombreMarca=item["productoNombreMarca"],
                    fechaVencimiento=item["fechaVencimiento"],
                    nroLote=item["nroLote"],
                    estadoConservacion=item["estadoConservacion"]
                )
                detalleAlimentoReclamo_repo.create(self.session, nuevo_detalle_alimento)

        
        # Procesar y guardar evidencias físicas y en BD a través de evidencia_repo
        archivos_validos = [f for f in archivos_evidencias if f and f.filename and f.filename.strip()]
        if archivos_validos:
            os.makedirs(upload_dir, exist_ok=True)
            for archivo in archivos_validos:
                contenido = await archivo.read()
                tamano = len(contenido)
                nombre_guardado = f"{reclamo_guardado.idReclamo}_{archivo.filename}"
                ruta_fisica = os.path.join(upload_dir, nombre_guardado)

                with open(ruta_fisica, "wb") as f:
                    f.write(contenido)

                nueva_evidencia = EvidenciaModel(
                    idReclamo=reclamo_guardado.idReclamo,
                    nombreArchivo=archivo.filename,
                    rutaAlmacenamiento=ruta_fisica,
                    tipoMime=archivo.content_type or "application/octet-stream",
                    tamanoBytes=tamano,
                    fechaSubida=datetime.now()
                )
                evidencia_repo.create(self.session, nueva_evidencia)

        return reclamo_guardado

    def cambiar_estado(
        self, 
        id_reclamo: int, 
        nuevo_estado_id: int, 
        id_usuario: Optional[int] = None, 
        observaciones: Optional[str] = None
    ) -> Optional[ReclamoModel]:
        reclamo = reclamo_repo.get_by_id(self.session, id_reclamo)
        if not reclamo:
            return None

        reclamo.idEstadoActual = nuevo_estado_id
        if id_usuario:
            reclamo.idUsuarioModificar = id_usuario
        reclamo.fechaMod = datetime.now()
        reclamo_actualizado = reclamo_repo.update(self.session, reclamo)

        historial = HistorialEstadoReclamoModel(
            idReclamo=id_reclamo,
            idEstadoReclamo=nuevo_estado_id,
            idUsuario=id_usuario,
            fechaHistorial=datetime.now(),
            observaciones=observaciones or f"Cambio de estado a {nuevo_estado_id}"
        )
        historialEstadoReclamo_repo.create(self.session, historial)

        return reclamo_actualizado

    def obtener_historial_reclamo(self, id_reclamo: int) -> list:
        return historialEstadoReclamo_repo.get_by_reclamo_id(self.session, id_reclamo)

    def actualizar_reclamo(
        self,
        id_reclamo: int,
        datos,
        id_usuario: Optional[int] = None,
        parsear_hora_comercio_fn=None
    ) -> Optional[ReclamoModel]:
        reclamo = reclamo_repo.get_by_id(self.session, id_reclamo)
        if not reclamo:
            return None

        # 1. Detectar si realmente cambia el estado antes de asignar el nuevo
        estado_anterior = reclamo.idEstadoActual
        cambio_estado = (datos.idEstado is not None and datos.idEstado != estado_anterior)

        if datos.prioridad is not None:
            reclamo.prioridad = datos.prioridad

        if datos.idEstado is not None:
            reclamo.idEstadoActual = datos.idEstado

        reclamo.idInspector = datos.idInspector

        # 2. Datos del Comercio
        if datos.comercioNombre is not None:
            reclamo.comercioNombre = datos.comercioNombre.strip() or "Sin Nombre de Fantasía"
        if datos.calle is not None:
            reclamo.calle = datos.calle.strip()
        if datos.areaCelComercio is not None:
            reclamo.areaCelComercio = datos.areaCelComercio
        if datos.nroCelComercio is not None:
            reclamo.nroCelComercio = datos.nroCelComercio

        if parsear_hora_comercio_fn:
            if datos.horaApertura is not None:
                reclamo.horaAperturaComercio = parsear_hora_comercio_fn(datos.horaApertura)
            if datos.horaCierre is not None:
                reclamo.horaCierreComercio = parsear_hora_comercio_fn(datos.horaCierre)

        # 3. Datos del Denunciante (solo si no es anónimo)
        if not reclamo.esAnonimo:
            if datos.nomDenunciante is not None:
                reclamo.nomDenunciante = datos.nomDenunciante.strip() or None
            if datos.apeDenunciante is not None:
                reclamo.apeDenunciante = datos.apeDenunciante.strip() or None
            if datos.emailDenunciante is not None:
                reclamo.emailDenunciante = datos.emailDenunciante.strip() or None
            if datos.areaCelDenunciante is not None:
                reclamo.areaCelDenunciante = datos.areaCelDenunciante
            if datos.nroCelDenunciante is not None:
                reclamo.nroCelDenunciante = datos.nroCelDenunciante

        if hasattr(datos, "notificacionVecino") and datos.notificacionVecino is not None:
            reclamo.notificacionVecino = datos.notificacionVecino.strip() or None

        # Auditoría del Reclamo
        reclamo.idUsuarioMod = id_usuario
        reclamo.fechaMod = datetime.now()

        # Guardar cambios generales del reclamo
        reclamo_update = reclamo_repo.update(self.session, reclamo)

        # 4. Manejo del Historial de Estado y Observaciones
        obs_texto = datos.descripcion.strip() if datos.descripcion else None

        if cambio_estado:
            # CASO A: Cambió el estado -> Se crea una nueva fila de historial
            nuevo_historial = HistorialEstadoReclamoModel(
                idReclamo=id_reclamo,
                idEstadoReclamo=reclamo.idEstadoActual,
                idUsuario=id_usuario,
                fechaHistorial=datetime.now(),
                observaciones=obs_texto or f"Cambio al estado {reclamo.idEstadoActual}"
            )
            historialEstadoReclamo_repo.create(self.session, nuevo_historial)

        elif obs_texto is not None:
            # CASO B: El estado no cambió, pero se envió observación -> actualizar la existente si cambió
            ultimo_historial = historialEstadoReclamo_repo.get_ultimo_by_reclamo_id(self.session, id_reclamo)
            if ultimo_historial:
                # Comparamos ignorando diferencias de mayúsculas/espacios
                obs_previa = (ultimo_historial.observaciones or "").strip().upper()
                if obs_texto.upper() != obs_previa:
                    ultimo_historial.observaciones = obs_texto
                    ultimo_historial.idUsuario = id_usuario
                    ultimo_historial.fechaHistorial = datetime.now()
                    historialEstadoReclamo_repo.update(self.session, ultimo_historial)

        return reclamo_update


    def eliminar_reclamo(self, id_reclamo: int) -> str:
        reclamo = reclamo_repo.get_by_id(self.session, id_reclamo)
        if not reclamo:
            return "no existe"
        
        reclamo_repo.delete(self.session, reclamo)
        return "exito"



    # ===============================================================
    # REPORTES 
    # ===============================================================
    def reporte_resumen_estados(self, anio: int, mes: Optional[int] = None) -> dict:
        """Genera el resumen de reclamos agrupados por estado para un año y mes opcional."""
        reclamos = self.listar_todos_conEstado()

        # Filtrar por año y mes
        filtrados = []
        for r in reclamos:
            fecha = r.get("fechaIngresoSistema") or r.get("fechaHoraHecho")
            if not fecha:
                continue

            y = fecha.year if isinstance(fecha, datetime) else int(str(fecha)[:4])
            m = fecha.month if isinstance(fecha, datetime) else int(str(fecha)[5:7])

            if y != anio:
                continue
            if mes is not None and m != mes:
                continue

            filtrados.append(r)

        total_periodo = len(filtrados)

        # Contadores por estado
        conteo = {
            "Recibido": {"cantidad": 0, "badge": "background-color: var(--muni-magenta); color: #fff;"},
            "En Evaluación / En Inspección": {"cantidad": 0, "badge": "background-color: #f59e0b; color: #fff;"},
            "Resuelto": {"cantidad": 0, "badge": "background-color: var(--muni-slate); color: #fff;"}
        }

        for r in filtrados:
            est_nom = (r.get("nombreEstado") or "").upper()
            if "RECIB" in est_nom:
                conteo["Recibido"]["cantidad"] += 1
            elif "EVALUA" in est_nom or "INSPEC" in est_nom:
                conteo["En Evaluación / En Inspección"]["cantidad"] += 1
            elif "RESUELT" in est_nom or "NOTIF" in est_nom:
                conteo["Resuelto"]["cantidad"] += 1

        # Construir filas con porcentajes
        filas = []
        for nombre, datos in conteo.items():
            cant = datos["cantidad"]
            porcentaje = round((cant / total_periodo * 100), 1) if total_periodo > 0 else 0.0
            filas.append({
                "estado": nombre,
                "cantidad": cant,
                "porcentaje": porcentaje,
                "ancho_css": f"{porcentaje}%",  
                "style_badge": datos["badge"]
            })
            
        return {
            "filas": filas,
            "total_periodo": total_periodo,
            "recibidos": conteo["Recibido"]["cantidad"],
            "evaluacion_inspeccion": conteo["En Evaluación / En Inspección"]["cantidad"],
            "evaluacion": conteo["En Evaluación / En Inspección"]["cantidad"],
            "inspeccion": conteo["En Evaluación / En Inspección"]["cantidad"],
            "resueltos": conteo["Resuelto"]["cantidad"]
        } 

    def reporte_pendientes_inspeccion(
        self,
        id_inspector: Optional[int] = None,
        id_localidad: Optional[int] = None
    ) -> list:
        """Obtiene reclamos activos con cálculo de días transcurridos para la planilla de inspección."""
        reclamos = self.listar_todos_conEstado()
        pendientes = []
        ahora = datetime.now()

        for r in reclamos:
            est_nom = (r.get("nombreEstado") or "").upper()
            # Excluir los ya resueltos
            if "RESUELT" in est_nom:
                continue

            # Filtro por inspector (si viene valor específico)
            if id_inspector is not None:
                # -1 o 0 representa 'Sin asignar'
                if id_inspector == 0 and r.get("idInspector"):
                    continue
                elif id_inspector > 0 and r.get("idInspector") != id_inspector:
                    continue

            # Filtro por localidad
            if id_localidad is not None and id_localidad > 0:
                if r.get("idLocalidad") != id_localidad:
                    continue

            # Calcular días transcurridos desde que ingresó
            fecha_base = r.get("fechaIngresoSistema") or r.get("fechaHoraHecho") or ahora
            if isinstance(fecha_base, str):
                try:
                    fecha_base = datetime.fromisoformat(fecha_base)
                except ValueError:
                    fecha_base = ahora

            dias_espera = (ahora.date() - fecha_base.date()).days

            # Obtener datos complementarios de inspector y localidad
            nombre_insp = "Sin Asignar"
            if r.get("idInspector"):
                insp_obj = self.obtener_inspector_reclamo(r.get("idInspector"))
                if insp_obj:
                    nombre_insp = f"{insp_obj.nombre} {insp_obj.apellido}".strip()

            nombre_loc = "Localidad N/A"
            if r.get("idLocalidad"):
                loc_obj = self.obtener_localidad_reclamo(r.get("idLocalidad"))
                if loc_obj:
                    nombre_loc = loc_obj.nombre

            item_pendiente = dict(r)
            item_pendiente["dias_espera"] = dias_espera
            item_pendiente["inspector_nombre"] = nombre_insp
            item_pendiente["localidad_nombre"] = nombre_loc
            item_pendiente["fecha_formateada"] = fecha_base.strftime("%d/%m/%Y")
            pendientes.append(item_pendiente)

        # Ordenar: reclamos prioritarios primero y luego los más antiguos en espera
        pendientes.sort(key=lambda x: (not bool(x.get("prioridad")), -x["dias_espera"]))
        return pendientes   

    def reporte_reclamos_por_categoria(self, anio: int, mes: Optional[int] = None) -> dict:
        """Calcula la distribución de reclamos agrupados por categoría para un período dado."""
        reclamos = self.listar_todos_conEstado()

        # 1. Filtrar por año y mes
        filtrados = []
        for r in reclamos:
            fecha = r.get("fechaIngresoSistema") or r.get("fechaHoraHecho")
            if not fecha:
                continue

            y = fecha.year if isinstance(fecha, datetime) else int(str(fecha)[:4])
            m = fecha.month if isinstance(fecha, datetime) else int(str(fecha)[5:7])

            if y != anio:
                continue
            if mes is not None and m != mes:
                continue

            filtrados.append(r)

        total_periodo = len(filtrados)

        # 2. Conteo de categorías asociadas a los reclamos filtrados
        conteo_categorias = {}
        for r in filtrados:
            id_reclamo = r.get("idReclamo")
            cats = self.obtener_categorias_reclamo(id_reclamo)
            if not cats:
                conteo_categorias["Sin Categoría"] = conteo_categorias.get("Sin Categoría", 0) + 1
            else:
                for c in cats:
                    nombre_cat = c.nombre or c.descripcion or f"Categoría #{c.idCategoria}"
                    conteo_categorias[nombre_cat] = conteo_categorias.get(nombre_cat, 0) + 1

        # 3. Sumatoria total de asignaciones a categorías
        total_asignaciones = sum(conteo_categorias.values())

        # 4. Construir y ordenar de mayor a menor
        filas = []
        colores_badge = [
            "background-color: var(--muni-teal); color: #fff;",
            "background-color: var(--muni-magenta); color: #fff;",
            "background-color: #f59e0b; color: #fff;",
            "background-color: #3b82f6; color: #fff;",
            "background-color: #6366f1; color: #fff;",
            "background-color: var(--muni-slate); color: #fff;"
        ]

        idx = 0
        for nombre, cant in sorted(conteo_categorias.items(), key=lambda item: item[1], reverse=True):
            porcentaje = round((cant / total_asignaciones * 100), 1) if total_asignaciones > 0 else 0.0
            filas.append({
                "posicion": idx + 1,
                "categoria": nombre,
                "cantidad": cant,
                "porcentaje": porcentaje,
                "ancho_css": f"{porcentaje}%",
                "style_badge": colores_badge[idx % len(colores_badge)]
            })
            idx += 1

        return {
            "filas": filas,
            "total_reclamos": total_periodo,
            "total_asignaciones": total_asignaciones
        }