from __future__ import annotations

import json
from typing import Any, List, Optional, Sequence, Set, Tuple

from .models import (
    AuditoriaVariante,
    CategoriaRiesgo,
    Entrada,
    Etapa,
    Interaccion,
)


class EntradaInvalidaError(ValueError):
    def __init__(self, campo: str, motivo: str):
        super().__init__(f"{campo}: {motivo}")
        self.campo = campo
        self.motivo = motivo


def _assert_entero(valor: Any, campo: str) -> int:
    if isinstance(valor, bool) or not isinstance(valor, int):
        raise EntradaInvalidaError(campo, "debe ser un entero")
    return valor


def _validar_no_negativo(valor: Any, campo: str) -> int:
    valor_int = _assert_entero(valor, campo)
    if valor_int < 0:
        raise EntradaInvalidaError(campo, "no puede ser negativo")
    return valor_int


def _presupuesto_opcional(parametros: dict, nombre: str) -> Optional[int]:
    """Presupuesto no negativo, o None si el campo no se declara."""
    valor = parametros.get(nombre)
    if valor is None:
        return None
    return _validar_no_negativo(valor, f"parametros.{nombre}")


def _validar_lista_cadenas(valor: Any, campo: str, no_vacia: bool = False) -> Set[str]:
    if not isinstance(valor, list):
        raise EntradaInvalidaError(campo, "debe ser una lista")
    if no_vacia and not valor:
        raise EntradaInvalidaError(campo, "no puede ser vacía")
    resultado = set()
    for indice, elemento in enumerate(valor):
        if not isinstance(elemento, str):
            raise EntradaInvalidaError(f"{campo}[{indice}]", "debe ser una cadena")
        resultado.add(elemento)
    return resultado


def _validar_cadena(etapas: Sequence[Etapa], precedencias: Sequence[Tuple[str, str]]) -> None:
    esperadas = [
        (etapas[indice].id, etapas[indice + 1].id)
        for indice in range(len(etapas) - 1)
    ]
    if list(precedencias) != esperadas:
        raise EntradaInvalidaError(
            "flujo",
            "para la DP de cadena, las aristas deben enlazar etapas consecutivas "
            "en el orden de la lista",
        )


def validar_cadena_entrada(entrada: Entrada) -> None:
    _validar_cadena(entrada.etapas, entrada.precedencias)


def _validar_flujo_g3(
    ids_etapas: Set[str],
    precedencias: Sequence[Tuple[str, str]],
) -> None:
    aristas_vistas = set()
    for indice, (origen, destino) in enumerate(precedencias):
        campo = f"flujo[{indice}]"
        if origen not in ids_etapas or destino not in ids_etapas:
            raise EntradaInvalidaError(
                campo,
                "referencia una etapa inexistente",
            )
        if (origen, destino) in aristas_vistas:
            raise EntradaInvalidaError(campo, "arista duplicada")
        aristas_vistas.add((origen, destino))
    _validar_dag(ids_etapas, precedencias)


def _cargar_g3(payload: dict, require_auditoria_costo: bool) -> Entrada:
    parametros = payload.get("parametros")
    if not isinstance(parametros, dict):
        raise EntradaInvalidaError("parametros", "debe ser un objeto")

    # Cada variante de la segunda entrega declara un solo presupuesto: B de
    # aceleración (auditoría ponderada, DAG) o el conjunto (un solo B para
    # auditar y acelerar). Se exige al menos uno; si falta el de aceleración se
    # usa el conjunto, que en esa variante es el único B.
    presupuesto_aceleracion = _presupuesto_opcional(
        parametros, "presupuesto_aceleracion_B"
    )
    presupuesto_conjunto = _presupuesto_opcional(
        parametros, "presupuesto_conjunto_aceleracion_y_auditoria"
    )
    if presupuesto_aceleracion is None and presupuesto_conjunto is None:
        raise EntradaInvalidaError(
            "parametros",
            "debe declarar presupuesto_aceleracion_B o "
            "presupuesto_conjunto_aceleracion_y_auditoria",
        )
    presupuesto = (
        presupuesto_aceleracion
        if presupuesto_aceleracion is not None
        else presupuesto_conjunto
    )
    numero_etapas = _validar_no_negativo(
        parametros.get("numero_etapas"),
        "parametros.numero_etapas",
    )
    numero_categorias = _validar_no_negativo(
        parametros.get("numero_categorias_riesgo"),
        "parametros.numero_categorias_riesgo",
    )

    riesgos_raw = payload.get("categorias_riesgo")
    if not isinstance(riesgos_raw, list):
        raise EntradaInvalidaError("categorias_riesgo", "debe ser una lista")
    riesgos: List[CategoriaRiesgo] = []
    riesgos_por_id = {}
    for indice, riesgo_raw in enumerate(riesgos_raw):
        campo = f"categorias_riesgo[{indice}]"
        if not isinstance(riesgo_raw, dict):
            raise EntradaInvalidaError(campo, "debe ser un objeto")
        riesgo_id = riesgo_raw.get("id")
        nombre = riesgo_raw.get("categoria")
        if not isinstance(riesgo_id, str) or not riesgo_id:
            raise EntradaInvalidaError(f"{campo}.id", "debe ser una cadena no vacía")
        if riesgo_id in riesgos_por_id:
            raise EntradaInvalidaError(f"{campo}.id", f"duplicado: {riesgo_id}")
        if not isinstance(nombre, str) or not nombre:
            raise EntradaInvalidaError(f"{campo}.categoria", "debe ser una cadena no vacía")
        importancia = _validar_no_negativo(
            riesgo_raw.get("importancia"),
            f"{campo}.importancia",
        )
        riesgo = CategoriaRiesgo(riesgo_id, nombre, importancia)
        riesgos.append(riesgo)
        riesgos_por_id[riesgo_id] = riesgo

    if len(riesgos) != numero_categorias:
        raise EntradaInvalidaError(
            "parametros.numero_categorias_riesgo",
            f"declara {numero_categorias}, pero hay {len(riesgos)} categorías",
        )

    etapas_raw = payload.get("etapas")
    if not isinstance(etapas_raw, list):
        raise EntradaInvalidaError("etapas", "debe ser una lista")
    if len(etapas_raw) != numero_etapas:
        raise EntradaInvalidaError(
            "parametros.numero_etapas",
            f"declara {numero_etapas}, pero hay {len(etapas_raw)} etapas",
        )

    etapas: List[Etapa] = []
    interacciones: List[Interaccion] = []
    ids_etapas = set()
    for indice, etapa_raw in enumerate(etapas_raw):
        campo = f"etapas[{indice}]"
        if not isinstance(etapa_raw, dict):
            raise EntradaInvalidaError(campo, "debe ser un objeto")
        etapa_id = etapa_raw.get("id")
        if not isinstance(etapa_id, str) or not etapa_id:
            raise EntradaInvalidaError(f"{campo}.id", "debe ser una cadena no vacía")
        if etapa_id in ids_etapas:
            raise EntradaInvalidaError(f"{campo}.id", f"duplicado: {etapa_id}")
        ids_etapas.add(etapa_id)

        tiempo = _validar_no_negativo(
            etapa_raw.get("duracion_normal"),
            f"{campo}.duracion_normal",
        )
        costo = _validar_no_negativo(
            etapa_raw.get("costo_aceleracion"),
            f"{campo}.costo_aceleracion",
        )
        reduccion = _validar_no_negativo(
            etapa_raw.get("reduccion_tiempo_si_acelera"),
            f"{campo}.reduccion_tiempo_si_acelera",
        )
        if reduccion > tiempo:
            raise EntradaInvalidaError(
                f"{campo}.reduccion_tiempo_si_acelera",
                "no puede ser mayor que duracion_normal",
            )

        riesgos_completa = _validar_lista_cadenas(
            etapa_raw.get("riesgos_cubiertos_auditoria_completa"),
            f"{campo}.riesgos_cubiertos_auditoria_completa",
        )
        desconocidos = riesgos_completa - set(riesgos_por_id)
        if desconocidos:
            raise EntradaInvalidaError(
                f"{campo}.riesgos_cubiertos_auditoria_completa",
                f"riesgos no declarados: {', '.join(sorted(desconocidos))}",
            )

        # Los datos del monitor traen una interacción por etapa: su costo en
        # `costo_auditoria` y `variaciones_auditoria` solo lo repite.
        costo_auditoria_etapa = etapa_raw.get("costo_auditoria")
        if costo_auditoria_etapa is not None:
            costo_auditoria_etapa = _validar_no_negativo(
                costo_auditoria_etapa,
                f"{campo}.costo_auditoria",
            )
        variantes_raw = etapa_raw.get("variaciones_auditoria")
        if not variantes_raw and costo_auditoria_etapa is not None:
            variantes_raw = [
                {
                    "id": "completa",
                    "costo": costo_auditoria_etapa,
                    "riesgos_cubiertos": sorted(riesgos_completa),
                }
            ]
        if not isinstance(variantes_raw, list) or not variantes_raw:
            raise EntradaInvalidaError(
                f"{campo}.variaciones_auditoria",
                "debe ser una lista no vacía",
            )
        variantes: List[AuditoriaVariante] = []
        ids_variantes = set()
        for variante_indice, variante_raw in enumerate(variantes_raw):
            variante_campo = f"{campo}.variaciones_auditoria[{variante_indice}]"
            if not isinstance(variante_raw, dict):
                raise EntradaInvalidaError(variante_campo, "debe ser un objeto")
            variante_id = variante_raw.get("id")
            if not isinstance(variante_id, str) or not variante_id:
                raise EntradaInvalidaError(
                    f"{variante_campo}.id",
                    "debe ser una cadena no vacía",
                )
            if variante_id in ids_variantes:
                raise EntradaInvalidaError(
                    f"{variante_campo}.id",
                    f"duplicado: {variante_id}",
                )
            ids_variantes.add(variante_id)
            costo_variante = _validar_no_negativo(
                variante_raw.get("costo"),
                f"{variante_campo}.costo",
            )
            riesgos_variante = _validar_lista_cadenas(
                variante_raw.get("riesgos_cubiertos"),
                f"{variante_campo}.riesgos_cubiertos",
            )
            desconocidos = riesgos_variante - set(riesgos_por_id)
            if desconocidos:
                raise EntradaInvalidaError(
                    f"{variante_campo}.riesgos_cubiertos",
                    f"riesgos no declarados: {', '.join(sorted(desconocidos))}",
                )
            if not riesgos_variante.issubset(riesgos_completa):
                raise EntradaInvalidaError(
                    f"{variante_campo}.riesgos_cubiertos",
                    "una variación no puede cubrir riesgos fuera de la auditoría completa",
                )
            variante = AuditoriaVariante(
                id=variante_id,
                costo=costo_variante,
                riesgos_cubiertos=frozenset(riesgos_variante),
            )
            variantes.append(variante)
            interacciones.append(
                Interaccion(
                    id=f"{etapa_id}:{variante_id}",
                    categorias=frozenset(riesgos_variante),
                    costo_auditoria=costo_variante,
                    grupo_exclusivo=etapa_id,
                )
            )

        completas = [v for v in variantes if v.id == "completa"]
        if not completas:
            raise EntradaInvalidaError(
                f"{campo}.variaciones_auditoria",
                "debe incluir la variación 'completa'",
            )
        if completas[0].riesgos_cubiertos != frozenset(riesgos_completa):
            raise EntradaInvalidaError(
                f"{campo}.riesgos_cubiertos_auditoria_completa",
                "debe coincidir con riesgos_cubiertos de la variación 'completa'",
            )
        if (
            costo_auditoria_etapa is not None
            and completas[0].costo != costo_auditoria_etapa
        ):
            raise EntradaInvalidaError(
                f"{campo}.costo_auditoria",
                "debe coincidir con el costo de la variación 'completa'",
            )

        etapas.append(
            Etapa(
                id=etapa_id,
                tiempo_ejecucion=tiempo,
                costo_aceleracion=costo,
                duracion_acelerada=tiempo - reduccion,
                riesgos_cubiertos_auditoria_completa=frozenset(riesgos_completa),
                variaciones_auditoria=variantes,
            )
        )

    flujo_raw = payload.get("flujo")
    if not isinstance(flujo_raw, list):
        raise EntradaInvalidaError("flujo", "debe ser una lista")
    flujo: List[Tuple[str, str]] = []
    for indice, arista in enumerate(flujo_raw):
        campo = f"flujo[{indice}]"
        if not isinstance(arista, dict):
            raise EntradaInvalidaError(campo, "debe ser un objeto con origen y destino")
        origen = arista.get("origen")
        destino = arista.get("destino")
        if not isinstance(origen, str) or not isinstance(destino, str):
            raise EntradaInvalidaError(campo, "origen y destino deben ser cadenas")
        flujo.append((origen, destino))
    _validar_flujo_g3(ids_etapas, flujo)

    cobertura_completa = set().union(
        *(etapa.riesgos_cubiertos_auditoria_completa for etapa in etapas)
    ) if etapas else set()
    riesgos_sin_cobertura = set(riesgos_por_id) - cobertura_completa
    if riesgos_sin_cobertura:
        raise EntradaInvalidaError(
            "etapas.riesgos_cubiertos_auditoria_completa",
            f"riesgos sin cobertura: {', '.join(sorted(riesgos_sin_cobertura))}",
        )

    if require_auditoria_costo and any(
        interaccion.costo_auditoria is None for interaccion in interacciones
    ):
        raise EntradaInvalidaError(
            "etapas.variaciones_auditoria.costo",
            "el costo es obligatorio para la ejecución de auditoría",
        )

    return Entrada(
        presupuesto=presupuesto,
        etapas=etapas,
        precedencias=flujo,
        categorias=set(riesgos_por_id),
        interacciones=interacciones,
        presupuesto_conjunto=presupuesto_conjunto,
        categorias_riesgo=riesgos,
        formato="G3",
    )


def _cargar_legacy(payload: dict, require_auditoria_costo: bool) -> Entrada:
    presupuesto = _validar_no_negativo(payload.get("presupuesto"), "presupuesto")

    etapas_raw = payload.get("etapas", [])
    if not isinstance(etapas_raw, list):
        raise EntradaInvalidaError("etapas", "debe ser una lista")

    etapas: List[Etapa] = []
    ids_etapas = set()
    for indice, etapa_raw in enumerate(etapas_raw):
        campo = f"etapas[{indice}]"
        if not isinstance(etapa_raw, dict):
            raise EntradaInvalidaError(campo, "debe ser un objeto")
        etapa_id = etapa_raw.get("id")
        if not isinstance(etapa_id, str) or not etapa_id:
            raise EntradaInvalidaError(f"{campo}.id", "debe ser una cadena no vacía")
        if etapa_id in ids_etapas:
            raise EntradaInvalidaError(f"{campo}.id", f"duplicado: {etapa_id}")
        ids_etapas.add(etapa_id)
        tiempo = _validar_no_negativo(
            etapa_raw.get("tiempo_ejecucion"),
            f"{campo}.tiempo_ejecucion",
        )
        costo = _validar_no_negativo(
            etapa_raw.get("costo_aceleracion"),
            f"{campo}.costo_aceleracion",
        )
        duracion_acelerada = _validar_no_negativo(
            etapa_raw.get("duracion_acelerada"),
            f"{campo}.duracion_acelerada",
        )
        if duracion_acelerada > tiempo:
            raise EntradaInvalidaError(
                f"{campo}.duracion_acelerada",
                "no puede ser mayor que tiempo_ejecucion",
            )
        etapas.append(
            Etapa(
                id=etapa_id,
                tiempo_ejecucion=tiempo,
                costo_aceleracion=costo,
                duracion_acelerada=duracion_acelerada,
            )
        )

    precedencias_raw = payload.get("precedencias", [])
    if precedencias_raw is None:
        precedencias_raw = []
    if not isinstance(precedencias_raw, list):
        raise EntradaInvalidaError("precedencias", "debe ser una lista")
    ids_etapa = {etapa.id for etapa in etapas}
    precedencias: List[Tuple[str, str]] = []
    for indice, pareja in enumerate(precedencias_raw):
        if not isinstance(pareja, (list, tuple)) or len(pareja) != 2:
            raise EntradaInvalidaError(
                f"precedencias[{indice}]",
                "debe ser un par [origen, destino]",
            )
        origen, destino = pareja
        if not isinstance(origen, str) or not isinstance(destino, str):
            raise EntradaInvalidaError(
                f"precedencias[{indice}]",
                "cada valor debe ser una cadena",
            )
        if origen not in ids_etapa or destino not in ids_etapa:
            raise EntradaInvalidaError(
                f"precedencias[{indice}]",
                "referencia una etapa inexistente",
            )
        precedencias.append((origen, destino))
    _validar_dag(ids_etapa, precedencias)

    auditoria = payload.get("auditoria", {})
    if auditoria is None:
        auditoria = {}
    if not isinstance(auditoria, dict):
        raise EntradaInvalidaError("auditoria", "debe ser un objeto")
    interacciones_raw = auditoria.get("interacciones", [])
    if not isinstance(interacciones_raw, list):
        raise EntradaInvalidaError("auditoria.interacciones", "debe ser una lista")

    categorias_decl = auditoria.get("categorias")
    categorias = (
        _validar_lista_cadenas(categorias_decl, "auditoria.categorias")
        if categorias_decl is not None
        else set()
    )
    interacciones: List[Interaccion] = []
    ids_interacciones = set()
    for indice, interaccion_raw in enumerate(interacciones_raw):
        campo = f"auditoria.interacciones[{indice}]"
        if not isinstance(interaccion_raw, dict):
            raise EntradaInvalidaError(campo, "debe ser un objeto")
        interaccion_id = interaccion_raw.get("id")
        if not isinstance(interaccion_id, str) or not interaccion_id:
            raise EntradaInvalidaError(f"{campo}.id", "debe ser una cadena no vacía")
        if interaccion_id in ids_interacciones:
            raise EntradaInvalidaError(f"{campo}.id", f"duplicado: {interaccion_id}")
        ids_interacciones.add(interaccion_id)
        cobertura = _validar_lista_cadenas(
            interaccion_raw.get("categorias"),
            f"{campo}.categorias",
            no_vacia=True,
        )
        if categorias_decl is not None and not cobertura.issubset(categorias):
            desconocidas = cobertura - categorias
            raise EntradaInvalidaError(
                f"{campo}.categorias",
                f"categorías no declaradas: {', '.join(sorted(desconocidas))}",
            )
        costo = interaccion_raw.get("costo_auditoria")
        if require_auditoria_costo and costo is None:
            raise EntradaInvalidaError(
                f"{campo}.costo_auditoria",
                "es obligatorio en esta ejecución",
            )
        if costo is not None:
            costo = _validar_no_negativo(costo, f"{campo}.costo_auditoria")
        interacciones.append(
            Interaccion(
                id=interaccion_id,
                categorias=frozenset(cobertura),
                costo_auditoria=costo,
            )
        )
        if categorias_decl is None:
            categorias.update(cobertura)

    if interacciones:
        cubiertas = set().union(*(interaccion.categorias for interaccion in interacciones))
        faltantes = categorias - cubiertas
        if faltantes:
            raise EntradaInvalidaError(
                "auditoria",
                f"las categorías {', '.join(sorted(faltantes))} no están cubiertas",
            )

    return Entrada(
        presupuesto=presupuesto,
        etapas=etapas,
        precedencias=precedencias,
        categorias=categorias,
        interacciones=interacciones,
    )


def _validar_dag(ids_etapa: Set[str], aristas: Sequence[Tuple[str, str]]) -> None:
    adyacencia = {etapa_id: [] for etapa_id in ids_etapa}
    for origen, destino in aristas:
        adyacencia[origen].append(destino)
    visitados = set()
    en_camino = set()

    def visitar(nodo: str) -> None:
        if nodo in en_camino:
            raise EntradaInvalidaError("precedencias", "hay un ciclo en el grafo")
        if nodo in visitados:
            return
        en_camino.add(nodo)
        for vecino in adyacencia[nodo]:
            visitar(vecino)
        en_camino.remove(nodo)
        visitados.add(nodo)

    for etapa_id in ids_etapa:
        visitar(etapa_id)


def cargar_entrada(ruta_json: str, require_auditoria_costo: bool = False) -> Entrada:
    try:
        with open(ruta_json, "r", encoding="utf-8") as archivo:
            payload = json.load(archivo)
    except json.JSONDecodeError as exc:
        raise EntradaInvalidaError("json", f"archivo JSON no válido: {exc.msg}") from exc
    except OSError as exc:
        raise EntradaInvalidaError(
            "archivo", f"no se pudo leer {str(ruta_json)!r}: {exc.strerror or exc}"
        ) from exc
    except UnicodeDecodeError as exc:
        raise EntradaInvalidaError(
            "archivo", f"{str(ruta_json)!r} no está codificado en UTF-8"
        ) from exc

    if not isinstance(payload, dict):
        raise EntradaInvalidaError("root", "la entrada debe ser un objeto JSON")
    if "parametros" in payload:
        return _cargar_g3(payload, require_auditoria_costo)
    if "presupuesto" in payload:
        return _cargar_legacy(payload, require_auditoria_costo)
    raise EntradaInvalidaError(
        "root",
        "no se reconoce el formato; se esperaba el esquema G3 o el formato legado",
    )


def cargar_entrada_desde_json(
    ruta_json: str,
    require_auditoria_costo: bool = False,
) -> Entrada:
    return cargar_entrada(ruta_json, require_auditoria_costo=require_auditoria_costo)
