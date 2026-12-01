//======================================================================
// Funcion para cerrar ventanas modales
//======================================================================
function cerrarModal(idModal) {
    $('#' + idModal).modal('hide');
}

//======================================================================
// Función genérica para eliminar entidades vía AJAX (DELETE)
// Usada por modales de eliminación: Inspectores, Categorías, Localidades
//======================================================================
async function eliminarEntidad(url, mensajeExito = "Registro eliminado exitosamente.") {
    try {
        const response = await fetch(url, {
            method: 'DELETE',
            headers: {
                'Content-Type': 'application/json'
            }
        });

        if (response.ok) {
            $('.modal').modal('hide');
            location.reload();
        } else {
            const errorData = await response.json();
            alert(errorData.error || errorData.detail || "No se puede eliminar el registro porque posee datos vinculados.");
        }
    } catch (err) {
        console.error("Error al eliminar entidad:", err);
        alert("Ocurrió un error de conexión al intentar eliminar el registro. Intente nuevamente.");
    }
}

$(document).ready(function () {
    //======================================================================
    // MODAL INSPECTOR 
    //======================================================================
    $('#update_Inspector').on('show.bs.modal', function (event) {
        let button = $(event.relatedTarget);
        let id = button.data('id');
        let nombre = button.data('nombre');
        let apellido = button.data('descripcion');

        let modal = $(this);
        modal.find('#IDINSPECTOREditHIDDEN').val(id);
        modal.find('#NOMBREEdit').val(nombre);
        modal.find('#APELLIDOEdit').val(apellido);
    });

    $('#delete_Inspector').on('show.bs.modal', function (event) {
        let button = $(event.relatedTarget);
        let id = button.data('id');
        let nombre = button.data('nombre');
        let apellido = button.data('descripcion');

        let modal = $(this);
        modal.find('#IDINSPECTORDelHIDDEN').val(id);

        if (nombre && apellido) {
            modal.find('#lblInspectorEliminarTexto').html(
                `¿Está seguro de eliminar al inspector <strong>${nombre} ${apellido}</strong>? Si posee expedientes asignados, el sistema no permitirá borrarlo.`
            );
        }
    });

    //======================================================================
    // MODAL CATEGORIA
    //======================================================================
    $('#delete_Categoria').on('show.bs.modal', function (event) {
        let button = $(event.relatedTarget);
        let id = button.data('id');
        let nombre = button.data('nombre');

        let modal = $(this);
        modal.find('#IDCATEGORIADelHIDDEN').val(id);

        if (nombre) {
            modal.find('#lblCategoriaEliminarTexto').html(
                `¿Está seguro de eliminar la categoría <strong>${nombre}</strong>? Si posee reclamos vinculados, el sistema rechazará la eliminación.`
            );
        }
    });

    //======================================================================
    // MODAL LOCALIDAD
    //======================================================================
    $('#delete_Localidad').on('show.bs.modal', function (event) {
        let button = $(event.relatedTarget);
        let id = button.data('id');
        let nombre = button.data('nombre');

        let modal = $(this);
        modal.find('#IDLOCALIDADDelHIDDEN').val(id);

        if (nombre) {
            modal.find('#lblLocalidadEliminarTexto').html(
                `¿Está seguro de eliminar la localidad <strong>${nombre}</strong>? Si posee comercios o reclamos asociados, el sistema no permitirá borrarla.`
            );
        }
    });

    /*//======================================================================
    // MODAL RECLAMO - ACTUALIZAR
    //======================================================================
    $('#modalReclamo').on('show.bs.modal', function (event) {
        let button = $(event.relatedTarget);

        let id = button.data('id');
        let expediente = button.data('expediente');
        let comercio = button.data('comercio');
        let denunciante = button.data('denunciante');
        let fecha = button.data('fecha');
        let descripcion = button.data('descripcion');
        let estado = button.data('estado');
        let prioridad = button.data('prioridad');

        let modal = $(this);
        // ID oculto
        modal.find('#idReclamoEdit').val(id);

        // Textos informativos de contexto
        modal.find('#expedienteReclamoText').text(expediente || 'S/N');
        modal.find('#comercioReclamoText').text(comercio || 'No especificado');
        modal.find('#denuncianteReclamoText').text(denunciante || 'Anónimo');
        modal.find('#fechaReclamoText').text(fecha || '-');

        // Campos editables
        modal.find('#descripcionReclamoEdit').val(descripcion || '');
        modal.find('#estadoReclamoEdit').val(estado);
        modal.find('#prioridadReclamoEdit').val(prioridad ? 'true' : 'false');
    });*/

    //======================================================================
    // MODAL RECLAMO - ACTUALIZAR
    //======================================================================
    $('#modalReclamo').on('show.bs.modal', async function (event) {
        let button = $(event.relatedTarget);
        if (!button.length) return;

        let idReclamo = button.data('id');

        if (!idReclamo) return;

        // Reseteamos las solapas a la primera (Gestión)
        $('#tabsReclamo a[href="#tab-gestion"]').tab('show');

        // Llamamos a la función que busca toda la información en el backend
        await cargarDatosReclamoModal(idReclamo);
    });

});