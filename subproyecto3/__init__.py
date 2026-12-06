"""Implementación de las etapas 1, 2 y 3 del Subproyecto 3."""

from .models import (
    AuditoriaVariante,
    CategoriaRiesgo,
    Entrada,
    Etapa,
    Interaccion,
    Solucion,
)
from .cargador_validador import (
    EntradaInvalidaError,
    cargar_entrada,
    validar_cadena_entrada,
)
from .cadena_dp import CadenaDP, brute_force_best, obtener_resultado_cadena
from .cobertura import (
    CoberturaInvalidaError,
    LimiteFuerzaBrutaError,
    comparar_cobertura,
    fuerza_bruta_cobertura,
    resolver_cobertura_exacta,
    voraz_cobertura,
)
from .conjunto import (
    Etapa3InvalidaError,
    SinSolucionConjuntaError,
    comparar_conjunto,
    mejorar_conjunto_local,
    resolver_conjunto_exacta,
    resolver_conjunto_heuristica,
    resolver_conjunto_recocido,
)
from .presupuesto_unico import (
    PresupuestoUnicoInvalidoError,
    resolver_presupuesto_unico,
)
from .dag import (
    DagInvalidoError,
    LimiteDagExactoError,
    comparar_dag,
    duracion_ruta_critica,
    es_cadena,
    resolver_dag_exacta,
    resolver_dag_heuristica,
)

__all__ = [
    "Entrada",
    "Etapa",
    "Interaccion",
    "CategoriaRiesgo",
    "AuditoriaVariante",
    "Solucion",
    "EntradaInvalidaError",
    "cargar_entrada",
    "validar_cadena_entrada",
    "CadenaDP",
    "brute_force_best",
    "obtener_resultado_cadena",
    "CoberturaInvalidaError",
    "LimiteFuerzaBrutaError",
    "resolver_cobertura_exacta",
    "fuerza_bruta_cobertura",
    "voraz_cobertura",
    "comparar_cobertura",
    "Etapa3InvalidaError",
    "SinSolucionConjuntaError",
    "comparar_conjunto",
    "mejorar_conjunto_local",
    "resolver_conjunto_exacta",
    "resolver_conjunto_heuristica",
    "resolver_conjunto_recocido",
    "PresupuestoUnicoInvalidoError",
    "resolver_presupuesto_unico",
    "DagInvalidoError",
    "LimiteDagExactoError",
    "comparar_dag",
    "duracion_ruta_critica",
    "es_cadena",
    "resolver_dag_exacta",
    "resolver_dag_heuristica",
]
