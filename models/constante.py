from enum import IntEnum

class EstadoReclamoEnum(IntEnum):
    RECIBIDO = 1
    EN_EVALUACION_INSPECCION = 2
    RESUELTO = 3
    
    # Aliases retrocompatibles
    EN_EVALUACION = 2
    EN_INSPECCION = 2
    NOTIFICADO = 3


class PrioridadReclamoEnum(IntEnum):
    NORMAL = 0
    URGENTE = 1

class RecurrenciaHechoEnum(IntEnum):
    PRIMERAVEZ = 1
    HECHOREITERADO = 2
    NOLOSE = 3
