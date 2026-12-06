from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from typing import Dict, List, Optional, Sequence, Tuple

from .models import Entrada


class CoberturaInvalidaError(ValueError):
    """La instancia no permite ejecutar el método de cobertura solicitado."""


class LimiteFuerzaBrutaError(ValueError):
    """La fuerza bruta se solicitó para demasiadas candidatas."""


@dataclass(frozen=True)
class _Candidata:
    id: str
    grupo: str
    riesgos: frozenset[str]
    mascara: int
    costo: Optional[int]


def _preparar_candidatas(entrada: Entrada) -> Tuple[List[_Candidata], int]:
    riesgos = sorted(entrada.categorias)
    indices = {riesgo: indice for indice, riesgo in enumerate(riesgos)}
    candidatas = []
    ids_vistos = set()

    for interaccion in entrada.interacciones:
        if interaccion.id in ids_vistos:
            raise CoberturaInvalidaError(
                f"ID de candidata duplicado: {interaccion.id}"
            )
        ids_vistos.add(interaccion.id)
        desconocidos = interaccion.categorias - set(indices)
        if desconocidos:
            raise CoberturaInvalidaError(
                f"{interaccion.id} cubre riesgos no declarados: "
                f"{', '.join(sorted(desconocidos))}"
            )
        mascara = 0
        for riesgo in interaccion.categorias:
            mascara |= 1 << indices[riesgo]
        grupo = interaccion.grupo_exclusivo or f"@{interaccion.id}"
        candidatas.append(
            _Candidata(
                id=interaccion.id,
                grupo=grupo,
                riesgos=interaccion.categorias,
                mascara=mascara,
                costo=interaccion.costo_auditoria,
            )
        )

    if riesgos:
        cobertura_total = 0
        for candidata in candidatas:
            cobertura_total |= candidata.mascara
        mascara_objetivo = (1 << len(riesgos)) - 1
        if cobertura_total != mascara_objetivo:
            faltantes = [
                riesgo
                for indice, riesgo in enumerate(riesgos)
                if not cobertura_total & (1 << indice)
            ]
            raise CoberturaInvalidaError(
                f"Riesgos sin cobertura: {', '.join(faltantes)}"
            )
    else:
        mascara_objetivo = 0

    return candidatas, mascara_objetivo


def _agrupar(candidatas: List[_Candidata]) -> List[Tuple[str, List[_Candidata]]]:
    grupos: Dict[str, List[_Candidata]] = {}
    for candidata in candidatas:
        grupos.setdefault(candidata.grupo, []).append(candidata)
    return [
        (grupo, sorted(opciones, key=lambda opcion: opcion.id))
        for grupo, opciones in grupos.items()
    ]


def _solucion_dict(
    candidatas: List[_Candidata],
    ponderado: bool,
    exacta: bool,
    metodo: str,
) -> dict:
    seleccionadas = sorted(candidatas, key=lambda candidata: candidata.id)
    riesgos = sorted(
        set().union(*(candidata.riesgos for candidata in seleccionadas))
        if seleccionadas
        else set()
    )
    costos_disponibles = all(candidata.costo is not None for candidata in seleccionadas)
    costo_total = (
        sum(candidata.costo or 0 for candidata in seleccionadas)
        if costos_disponibles
        else None
    )
    return {
        "metodo": metodo,
        "exacta": exacta,
        "ponderada": ponderado,
        "variantes_auditadas": [candidata.id for candidata in seleccionadas],
        "cantidad_variantes": len(seleccionadas),
        "costo_auditoria": costo_total,
        "riesgos_cubiertos": riesgos,
    }


def _validar_costos(candidatas: List[_Candidata]) -> None:
    faltantes = [candidata.id for candidata in candidatas if candidata.costo is None]
    if faltantes:
        raise CoberturaInvalidaError(
            "Falta costo de auditoría para: " + ", ".join(sorted(faltantes))
        )


def resolver_cobertura_exacta(entrada: Entrada, ponderado: bool = False) -> dict:
    """Minimiza candidatas o costo mediante DP por máscaras de riesgos y grupos."""
    candidatas, mascara_objetivo = _preparar_candidatas(entrada)
    if ponderado:
        _validar_costos(candidatas)
    grupos = _agrupar(candidatas)

    # Cada máscara conserva el menor objetivo y, en empate, los IDs lexicográficos.
    estados: Dict[int, Tuple[int, Tuple[str, ...]]] = {0: (0, tuple())}
    por_id = {candidata.id: candidata for candidata in candidatas}
    for _, opciones in grupos:
        siguientes = dict(estados)
        for mascara_actual, (objetivo_actual, ids_actuales) in estados.items():
            for candidata in opciones:
                if candidata.mascara == 0:
                    continue
                nueva_mascara = mascara_actual | candidata.mascara
                incremento = (
                    candidata.costo or 0
                    if ponderado
                    else 1
                )
                nuevo_objetivo = objetivo_actual + incremento
                nuevos_ids = tuple(sorted(ids_actuales + (candidata.id,)))
                anterior = siguientes.get(nueva_mascara)
                if (
                    anterior is None
                    or nuevo_objetivo < anterior[0]
                    or (nuevo_objetivo == anterior[0] and nuevos_ids < anterior[1])
                ):
                    siguientes[nueva_mascara] = (nuevo_objetivo, nuevos_ids)
        estados = siguientes

    mejor = estados.get(mascara_objetivo)
    if mejor is None:
        raise CoberturaInvalidaError(
            "No existe una selección de variantes mutuamente compatibles que cubra todos los riesgos"
        )
    elegidas = [por_id[candidata_id] for candidata_id in mejor[1]]
    resultado = _solucion_dict(
        elegidas,
        ponderado,
        exacta=True,
        metodo="dp_mascara_riesgos",
    )
    resultado["objetivo"] = mejor[0]
    resultado["tipo_objetivo"] = "costo" if ponderado else "cantidad"
    return resultado


def fuerza_bruta_cobertura(
    entrada: Entrada,
    ponderado: bool = False,
    limite_candidatas: int = 20,
) -> dict:
    """Enumera subconjuntos, respetando como máximo una variante por etapa."""
    candidatas, mascara_objetivo = _preparar_candidatas(entrada)
    if len(candidatas) > limite_candidatas:
        raise LimiteFuerzaBrutaError(
            f"La fuerza bruta admite hasta {limite_candidatas} candidatas; "
            f"la entrada tiene {len(candidatas)}"
        )
    if ponderado:
        _validar_costos(candidatas)

    mejor_objetivo: Optional[int] = None
    mejor_ids: Tuple[str, ...] = tuple()
    for seleccion in range(1 << len(candidatas)):
        mascara_cubierta = 0
        grupos_usados = set()
        ids_seleccionados = []
        objetivo = 0
        valida = True
        for indice, candidata in enumerate(candidatas):
            if not (seleccion & (1 << indice)):
                continue
            if candidata.grupo in grupos_usados:
                valida = False
                break
            grupos_usados.add(candidata.grupo)
            mascara_cubierta |= candidata.mascara
            ids_seleccionados.append(candidata.id)
            objetivo += (
                candidata.costo or 0
                if ponderado
                else 1
            )
        if not valida or mascara_cubierta != mascara_objetivo:
            continue
        ids_tuple = tuple(sorted(ids_seleccionados))
        if (
            mejor_objetivo is None
            or objetivo < mejor_objetivo
            or (objetivo == mejor_objetivo and ids_tuple < mejor_ids)
        ):
            mejor_objetivo = objetivo
            mejor_ids = ids_tuple

    if mejor_objetivo is None:
        raise CoberturaInvalidaError(
            "No existe una selección de variantes mutuamente compatibles que cubra todos los riesgos"
        )
    por_id = {candidata.id: candidata for candidata in candidatas}
    resultado = _solucion_dict(
        [por_id[candidata_id] for candidata_id in mejor_ids],
        ponderado,
        exacta=True,
        metodo="fuerza_bruta",
    )
    resultado["objetivo"] = mejor_objetivo
    resultado["tipo_objetivo"] = "costo" if ponderado else "cantidad"
    return resultado


def _cota_armonica(d: int) -> float:
    return sum(1 / k for k in range(1, d + 1)) if d > 0 else 0.0


def voraz_cobertura(entrada: Entrada, ponderado: bool = False) -> dict:
    """Cobertura voraz con desempate determinista y variantes exclusivas por etapa."""
    candidatas, mascara_objetivo = _preparar_candidatas(entrada)
    if ponderado:
        _validar_costos(candidatas)
    grupos = _agrupar(candidatas)
    union_por_grupo = {
        grupo: _mascara_union(opciones)
        for grupo, opciones in grupos
    }
    for grupo, opciones in grupos:
        if len(opciones) > 1 and not any(
            opcion.mascara == union_por_grupo[grupo] for opcion in opciones
        ):
            raise CoberturaInvalidaError(
                f"El grupo exclusivo {grupo} necesita una variante que cubra "
                "la unión de sus opciones para garantizar la terminación voraz"
            )

    seleccionadas: List[_Candidata] = []
    grupos_usados = set()
    mascara_cubierta = 0
    ids_riesgos = sorted(entrada.categorias)
    traza: List[dict] = []

    while mascara_cubierta != mascara_objetivo:
        grupos_activos = [
            grupo for grupo, _ in grupos if grupo not in grupos_usados
        ]
        prefijos = [0]
        for grupo in grupos_activos:
            prefijos.append(prefijos[-1] | union_por_grupo[grupo])
        sufijos = [0] * (len(grupos_activos) + 1)
        for indice in range(len(grupos_activos) - 1, -1, -1):
            sufijos[indice] = (
                sufijos[indice + 1]
                | union_por_grupo[grupos_activos[indice]]
            )
        indice_activo = {
            grupo: indice for indice, grupo in enumerate(grupos_activos)
        }
        elegibles = []
        for candidata in candidatas:
            if candidata.grupo in grupos_usados:
                continue
            nuevos = candidata.mascara & ~mascara_cubierta
            cantidad_nueva = nuevos.bit_count()
            if cantidad_nueva == 0:
                continue

            indice = indice_activo[candidata.grupo]
            posible = (
                mascara_cubierta
                | candidata.mascara
                | prefijos[indice]
                | sufijos[indice + 1]
            )
            if posible != mascara_objetivo:
                continue

            if ponderado:
                razon = Fraction(candidata.costo or 0, cantidad_nueva)
                clave = (razon, candidata.id)
            else:
                clave = (-cantidad_nueva, candidata.id)
            elegibles.append((clave, candidata))

        if not elegibles:
            raise CoberturaInvalidaError(
                "La selección voraz no puede completar la cobertura con las variantes restantes"
            )
        elegibles.sort(key=lambda elemento: elemento[0])
        _, elegida = elegibles[0]
        cubierta_antes = mascara_cubierta
        nuevos_elegida = elegida.mascara & ~cubierta_antes
        seleccionadas.append(elegida)
        grupos_usados.add(elegida.grupo)
        mascara_cubierta |= elegida.mascara
        traza.append(
            {
                "paso": len(traza) + 1,
                "elegida": elegida.id,
                "costo": elegida.costo,
                "riesgos_nuevos": _ids_riesgos(nuevos_elegida, ids_riesgos),
                "razon_costo_por_riesgo_nuevo": (
                    float(Fraction(elegida.costo or 0, nuevos_elegida.bit_count()))
                    if ponderado
                    else None
                ),
                "riesgos_cubiertos_acumulados": _ids_riesgos(
                    mascara_cubierta, ids_riesgos
                ),
                "riesgos_pendientes": _ids_riesgos(
                    mascara_objetivo & ~mascara_cubierta, ids_riesgos
                ),
                "costo_acumulado": sum(c.costo or 0 for c in seleccionadas),
                "siguientes_mejores_candidatas": [
                    {
                        "candidata": alternativa.id,
                        "riesgos_nuevos": (
                            alternativa.mascara & ~cubierta_antes
                        ).bit_count(),
                        "costo": alternativa.costo,
                    }
                    for _, alternativa in elegibles[1:4]
                ],
            }
        )

    resultado = _solucion_dict(
        seleccionadas,
        ponderado,
        exacta=False,
        metodo="voraz_ponderado" if ponderado else "voraz_no_ponderado",
    )
    resultado["objetivo"] = (
        resultado["costo_auditoria"]
        if ponderado
        else resultado["cantidad_variantes"]
    )
    resultado["tipo_objetivo"] = "costo" if ponderado else "cantidad"
    resultado["traza"] = traza
    return resultado


def _ids_riesgos(mascara: int, ids_riesgos: List[str]) -> List[str]:
    return [riesgo for i, riesgo in enumerate(ids_riesgos) if mascara >> i & 1]


def voraz_cobertura_referencia(
    universo: Sequence[str],
    conjuntos: Sequence[Sequence[str]],
) -> List[int]:
    """Voraz de libro sobre conjuntos explícitos (modelo del enunciado).

    En cada ronda recorre las n candidatas y calcula ``|S_i - cubierto|``, que
    cuesta O(|S_i|) = O(r); hay a lo sumo r rondas porque cada una cubre al
    menos un riesgo nuevo. Luego T(n, r) = r * n * O(r) = O(n r^2). Devuelve los
    índices elegidos. Existe para medir el análisis teórico sin la
    aceleración por máscaras de bits de :func:`voraz_cobertura`.
    """
    sets = [set(conjunto) for conjunto in conjuntos]
    por_cubrir = set(universo)
    cubierto: set = set()
    elegidas: List[int] = []
    while por_cubrir - cubierto:
        mejor, mejor_nuevos = -1, 0
        for indice, conjunto in enumerate(sets):
            nuevos = len(conjunto - cubierto)
            if nuevos > mejor_nuevos:
                mejor, mejor_nuevos = indice, nuevos
        if mejor < 0:
            raise CoberturaInvalidaError("El universo no puede cubrirse")
        elegidas.append(mejor)
        cubierto |= sets[mejor]
    return elegidas


def _mascara_union(candidatas: List[_Candidata]) -> int:
    mascara = 0
    for candidata in candidatas:
        mascara |= candidata.mascara
    return mascara


def comparar_cobertura(
    entrada: Entrada,
    ponderado: bool = False,
    usar_fuerza_bruta: bool = False,
) -> dict:
    candidatas, _ = _preparar_candidatas(entrada)
    if ponderado:
        _validar_costos(candidatas)
    exacta = (
        fuerza_bruta_cobertura(entrada, ponderado=ponderado)
        if usar_fuerza_bruta
        else resolver_cobertura_exacta(entrada, ponderado=ponderado)
    )
    voraz = voraz_cobertura(entrada, ponderado=ponderado)
    objetivo_optimo = exacta["objetivo"]
    objetivo_voraz = voraz["objetivo"]
    razon = (
        1.0
        if objetivo_optimo == 0 and objetivo_voraz == 0
        else float("inf")
        if objetivo_optimo == 0
        else objetivo_voraz / objetivo_optimo
    )
    d = max((len(candidata.riesgos) for candidata in candidatas), default=0)
    cota = _cota_armonica(d)
    hay_exclusividad = any(
        len(opciones) > 1 for _, opciones in _agrupar(candidatas)
    )
    return {
        "formato_entrada": entrada.formato,
        "ponderada": ponderado,
        "exacta": exacta,
        "voraz": voraz,
        "razon_aproximacion": razon,
        "d_max": d,
        "cota_armonica_h_d": cota,
        "cumple_cota_armonica_medida": (
            True if d == 0 else razon <= cota + 1e-12
        ),
        "garantia_teorica_h_d_aplicable": not hay_exclusividad,
        "observacion": (
            "La cota H(d) es garantía teórica para Set Cover sin grupos "
            "mutuamente excluyentes; con variantes por etapa este valor se "
            "reporta solo como comparación empírica."
            if hay_exclusividad
            else "Modelo estándar de Set Cover: la cota H(d) aplica."
        ),
    }
