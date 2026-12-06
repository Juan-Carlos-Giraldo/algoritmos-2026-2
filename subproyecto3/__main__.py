import argparse
import json
import sys
from pathlib import Path

from .cargador_validador import EntradaInvalidaError, cargar_entrada
from .cadena_dp import CadenaDP, brute_force_best
from .cobertura import (
    CoberturaInvalidaError,
    LimiteFuerzaBrutaError,
    comparar_cobertura,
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
from .dag import (
    DagInvalidoError,
    LimiteDagExactoError,
    comparar_dag,
    resolver_dag_exacta,
    resolver_dag_heuristica,
)
from .demo import generar_ejemplos, generar_informe
from .presupuesto_unico import (
    PresupuestoUnicoInvalidoError,
    resolver_presupuesto_unico,
)


def _parse_args():
    parser = argparse.ArgumentParser(description="Subproyecto 3 - Etapas 1, 2 y 3")
    subparsers = parser.add_subparsers(dest="comando", required=True)

    validar = subparsers.add_parser("validar", help="Valida una entrada JSON")
    validar.add_argument("entrada", help="Ruta al archivo JSON")

    cadena = subparsers.add_parser("cadena", help="Resuelve la Parte I")
    cadena.add_argument("entrada", help="Ruta al archivo JSON")
    cadena.add_argument("--comparar-fuerza-bruta", action="store_true", help="Muestra la verificación por fuerza bruta")
    cadena.add_argument("--salida", help="Carpeta donde guardar la respuesta JSON")

    cobertura = subparsers.add_parser(
        "cobertura",
        help="Resuelve la cobertura de riesgos de auditoría",
    )
    cobertura.add_argument("entrada", help="Ruta al archivo JSON")
    cobertura.add_argument(
        "--ponderado",
        action="store_true",
        help="Minimiza el costo de auditoría en vez de la cantidad de variantes",
    )
    cobertura.add_argument(
        "--fuerza-bruta",
        action="store_true",
        help="Usa fuerza bruta como solución exacta (máximo 20 candidatas)",
    )
    cobertura.add_argument("--salida", help="Carpeta donde guardar la respuesta JSON")

    ejemplos = subparsers.add_parser("generar-ejemplos", help="Crea ejemplos, resultados JSON e informe HTML")
    ejemplos.add_argument("--salida", default="salidas", help="Carpeta de salida (por defecto: salidas)")

    informe = subparsers.add_parser(
        "generar-informe",
        help="Genera un informe HTML de aceleración y cobertura para una entrada",
    )
    informe.add_argument("entrada", help="Ruta al archivo JSON")
    informe.add_argument(
        "--salida",
        default="salidas",
        help="Carpeta de salida (por defecto: salidas)",
    )

    conjunto = subparsers.add_parser(
        "conjunto",
        help="Resuelve la optimización conjunta de auditoría y aceleración",
    )
    conjunto.add_argument("entrada", help="Ruta al archivo JSON G3")
    conjunto.add_argument(
        "--metodo",
        choices=("exacto", "heuristico", "mejora_local", "recocido_simulado", "comparar"),
        default="comparar",
        help="Método conjunto (por defecto: comparar)",
    )
    conjunto.add_argument("--semilla", type=int, default=42)
    conjunto.add_argument("--iteraciones", type=int, default=300)
    conjunto.add_argument("--salida", help="Carpeta donde guardar la respuesta JSON")

    unico = subparsers.add_parser(
        "presupuesto-unico",
        help="Un solo presupuesto B: cobertura de costo mínimo y mochila con el resto",
    )
    unico.add_argument("entrada", help="Ruta al archivo JSON G3")
    unico.add_argument(
        "--presupuesto",
        type=int,
        default=None,
        help="Presupuesto B (por defecto: presupuesto conjunto de la entrada)",
    )
    unico.add_argument("--salida", help="Carpeta donde guardar la respuesta JSON")

    dag = subparsers.add_parser(
        "dag",
        help="Resuelve aceleración sobre un flujo DAG",
    )
    dag.add_argument("entrada", help="Ruta al archivo JSON")
    dag.add_argument(
        "--metodo",
        choices=("exacto", "heuristico", "comparar"),
        default="comparar",
        help="Método DAG (por defecto: comparar)",
    )
    dag.add_argument(
        "--max-etapas",
        type=int,
        default=15,
        help="Máximo de etapas para enumeración exacta (por defecto: 15)",
    )
    dag.add_argument("--salida", help="Carpeta donde guardar la respuesta JSON")

    return parser.parse_args()


def _main():
    args = _parse_args()
    if args.comando == "generar-ejemplos":
        archivos = generar_ejemplos(args.salida)
        print(f"Se generaron {len(archivos)} archivos en {Path(args.salida).resolve()}:")
        for archivo in archivos:
            print(f"- {archivo}")
        return

    if args.comando == "generar-informe":
        try:
            archivos = generar_informe(args.entrada, args.salida)
        except (EntradaInvalidaError, CoberturaInvalidaError) as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            raise SystemExit(1)
        print(f"Se generó el informe en {Path(args.salida).resolve()}:")
        for archivo in archivos:
            print(f"- {archivo}")
        return

    try:
        entrada = cargar_entrada(args.entrada)
    except EntradaInvalidaError as exc:
        print(f"ERROR: {exc.campo}: {exc.motivo}", file=sys.stderr)
        raise SystemExit(1)

    if args.comando == "validar":
        resumen = {
            "valida": True,
            "formato": entrada.formato,
            "presupuesto_aceleracion": entrada.presupuesto,
            "etapas": len(entrada.etapas),
            "aristas_flujo": len(entrada.precedencias),
            "categorias_riesgo": len(entrada.categorias),
        }
        if entrada.presupuesto_conjunto is not None:
            resumen["presupuesto_conjunto"] = entrada.presupuesto_conjunto
        print(json.dumps(resumen, ensure_ascii=False, indent=2))
        return

    if args.comando == "cadena":
        try:
            solucion = CadenaDP(entrada)
            tabla = solucion.tabla_dp()
            seleccionadas, reduccion, fila_final = solucion.reconstruir(tabla)
        except EntradaInvalidaError as exc:
            print(f"ERROR: {exc.campo}: {exc.motivo}", file=sys.stderr)
            print(
                "Pista: para un flujo ramificado usa el comando 'dag'.",
                file=sys.stderr,
            )
            raise SystemExit(1)
        resultado = {
            "formato_entrada": entrada.formato,
            "presupuesto_aceleracion": entrada.presupuesto,
            "presupuesto_conjunto": entrada.presupuesto_conjunto,
            "numero_etapas": len(entrada.etapas),
            "etapas_aceleradas": seleccionadas,
            "reduccion_maxima": reduccion,
            "duracion_total": solucion.duracion_total(seleccionadas),
            "fila_final": fila_final,
            "tabla_dp": tabla,
        }
        if args.comparar_fuerza_bruta:
            resultado["verificacion_fuerza_bruta"] = brute_force_best(entrada)
        if args.salida:
            carpeta_salida = Path(args.salida)
            carpeta_salida.mkdir(parents=True, exist_ok=True)
            archivo_salida = carpeta_salida / f"resultado_{Path(args.entrada).stem}.json"
            archivo_salida.write_text(
                json.dumps(resultado, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            resultado["archivo_guardado"] = str(archivo_salida)
        print(json.dumps(resultado, indent=2))
        return

    if args.comando == "cobertura":
        try:
            resultado = comparar_cobertura(
                entrada,
                ponderado=args.ponderado,
                usar_fuerza_bruta=args.fuerza_bruta,
            )
        except (
            CoberturaInvalidaError,
            LimiteFuerzaBrutaError,
        ) as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            raise SystemExit(1)
        if args.salida:
            carpeta_salida = Path(args.salida)
            carpeta_salida.mkdir(parents=True, exist_ok=True)
            tipo_objetivo = "ponderada" if args.ponderado else "no_ponderada"
            tipo_exacta = "fuerza_bruta" if args.fuerza_bruta else "dp"
            archivo_salida = carpeta_salida / (
                f"cobertura_{Path(args.entrada).stem}_{tipo_objetivo}_{tipo_exacta}.json"
            )
            archivo_salida.write_text(
                json.dumps(resultado, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            resultado["archivo_guardado"] = str(archivo_salida)
        print(json.dumps(resultado, ensure_ascii=False, indent=2))
        return

    if args.comando == "conjunto":
        try:
            if args.metodo == "exacto":
                resultado = resolver_conjunto_exacta(entrada)
            elif args.metodo == "heuristico":
                resultado = resolver_conjunto_heuristica(entrada)
            elif args.metodo == "mejora_local":
                resultado = mejorar_conjunto_local(entrada, args.iteraciones)
            elif args.metodo == "recocido_simulado":
                resultado = resolver_conjunto_recocido(
                    entrada,
                    semilla=args.semilla,
                    iteraciones=args.iteraciones,
                )
            else:
                resultado = comparar_conjunto(
                    entrada,
                    semilla=args.semilla,
                    iteraciones=args.iteraciones,
                )
        except (
            EntradaInvalidaError,
            Etapa3InvalidaError,
            SinSolucionConjuntaError,
            CoberturaInvalidaError,
        ) as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            raise SystemExit(1)
        if args.salida:
            carpeta_salida = Path(args.salida)
            carpeta_salida.mkdir(parents=True, exist_ok=True)
            archivo_salida = carpeta_salida / (
                f"conjunto_{Path(args.entrada).stem}_{args.metodo}.json"
            )
            archivo_salida.write_text(
                json.dumps(resultado, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            resultado["archivo_guardado"] = str(archivo_salida)
        print(json.dumps(resultado, ensure_ascii=False, indent=2))
        return

    if args.comando == "presupuesto-unico":
        try:
            resultado = resolver_presupuesto_unico(entrada, args.presupuesto)
        except (
            PresupuestoUnicoInvalidoError,
            CoberturaInvalidaError,
            EntradaInvalidaError,
        ) as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            raise SystemExit(1)
        if args.salida:
            carpeta_salida = Path(args.salida)
            carpeta_salida.mkdir(parents=True, exist_ok=True)
            archivo_salida = carpeta_salida / (
                f"presupuesto_unico_{Path(args.entrada).stem}.json"
            )
            archivo_salida.write_text(
                json.dumps(resultado, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            resultado["archivo_guardado"] = str(archivo_salida)
        print(json.dumps(resultado, ensure_ascii=False, indent=2))
        return

    if args.comando == "dag":
        try:
            if args.metodo == "exacto":
                resultado = resolver_dag_exacta(entrada, args.max_etapas)
            elif args.metodo == "heuristico":
                resultado = resolver_dag_heuristica(entrada)
            else:
                resultado = comparar_dag(entrada, args.max_etapas)
        except (
            DagInvalidoError,
            LimiteDagExactoError,
            EntradaInvalidaError,
        ) as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            raise SystemExit(1)
        if args.salida:
            carpeta_salida = Path(args.salida)
            carpeta_salida.mkdir(parents=True, exist_ok=True)
            archivo_salida = carpeta_salida / (
                f"dag_{Path(args.entrada).stem}_{args.metodo}.json"
            )
            archivo_salida.write_text(
                json.dumps(resultado, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            resultado["archivo_guardado"] = str(archivo_salida)
        print(json.dumps(resultado, ensure_ascii=False, indent=2))
        return

    raise SystemExit(2)


if __name__ == "__main__":
    _main()
