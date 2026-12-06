# Etapa 3: optimización conjunta y flujos DAG

## Alcance

La Etapa 3 incorpora dos extensiones:

1. **Caso conjunto G3:** seleccionar variantes de auditoría que cubran todos
   los riesgos y aceleraciones de etapas, respetando un presupuesto compartido
   y la exclusividad de variantes por etapa.
2. **Flujo DAG:** calcular y reducir la duración de la ruta crítica cuando las
   etapas tienen precedencias generales, incluidas ramificaciones.

El caso conjunto usa
`presupuesto_conjunto_aceleracion_y_auditoria`. No sustituye el
`presupuesto_aceleracion_B`, que sigue siendo el límite del comando `cadena`.

## Optimización exacta conjunta

Sean \(R\) los riesgos, \(n\) las etapas, \(q_i\) las variantes de auditoría
de la etapa \(i\), \(B\) el presupuesto conjunto, \(c_i\) el costo de
aceleración, \(d_i\) la reducción de duración y \(a_{iv}\) el costo de la
variante \(v\). Una etapa puede seleccionar ninguna o una variante y, de forma
independiente, acelerarse o no:

\[
\max \sum_{i=1}^{n} d_i x_i
\]

sujeto a:

\[
\bigcup_{i,v:y_{iv}=1} C_{iv}=R,\qquad
\sum_i c_i x_i+\sum_{i,v}a_{iv}y_{iv}\le B,
\]

\[
\sum_v y_{iv}\le 1\quad \forall i,\qquad x_i,y_{iv}\in\{0,1\}.
\]

La programación dinámica procesa las etapas en orden. Un estado
\((M,b)\) indica la máscara de riesgos cubiertos y el costo conjunto empleado;
el valor almacenado es la mayor reducción alcanzable. Para cada etapa se
prueban la opción sin auditoría o cada variante disponible, combinadas con las
dos decisiones de aceleración. Se descartan los estados que exceden el
presupuesto y se podan estados dominados: para una misma máscara, un costo
mayor que no mejora la reducción de un estado más barato no puede conducir a
una solución mejor. El camino de decisiones permite reconstruir ambas
selecciones.

Con \(r=|R|\), la cota de peor caso de la implementación dispersa es
\(O((B+1)\,2^r\log(B+2)\sum_i(q_i+1))\) en tiempo, incluida la poda ordenada
de estados, y \(O((B+1)\,2^r)\) en espacio, más el almacenamiento de las
decisiones para reconstrucción. Es pseudopolinomial en el valor numérico del
presupuesto y exponencial en el número de riesgos. La representación dispersa
reduce el trabajo para las instancias observadas, pero no cambia esa cota.

## Heurísticas conjuntas

- **Voraz + DP:** el voraz ponderado de la Etapa 2 fija una cobertura factible
  con como máximo una variante por etapa. Se resta su costo del presupuesto
  conjunto y `CadenaDP` optimiza las aceleraciones con lo restante. La
  comparación informa la pérdida de reducción frente a la solución exacta.
- **Búsqueda local:** parte de la solución voraz y explora agregar, retirar o
  intercambiar una variante. Se descartan vecinos que no cubren todo el
  universo, violan exclusividad o exceden el presupuesto. Para cada cobertura
  vecina, la DP vuelve a optimizar las aceleraciones; por eso no se exploran
  manualmente aceleraciones que no puedan mejorar esa DP. Solo se acepta una
  mejora estricta.
- **Recocido simulado:** usa los mismos vecinos y permite aceptar una reducción
  temporal con probabilidad \(\exp(\Delta/T)\). Guarda la mejor solución
  observada, usa un generador local con semilla y aplica enfriamiento geométrico.
  Su calidad es reproducible con la misma entrada, parámetros y semilla.

Sean \(m\) las candidatas de auditoría, \(k\) las seleccionadas e \(I\) el
número de iteraciones. La heurística inicial cuesta el voraz de cobertura más
una DP de cadena \(O(nB)\). En cada iteración, los vecindarios tienen a lo sumo
\(O(km)\) movimientos; cada movimiento ejecuta comprobaciones lineales sobre
las candidatas y una DP de cadena, por lo que búsqueda local/recocido quedan
acotados por \(O(Ikm(m+nB))\) en esta implementación.

## Optimización de ruta crítica DAG

La duración del DAG es la longitud del camino de mayor duración. Se obtiene un
orden topológico y se propaga, para cada nodo, la mayor duración acumulada y
su camino antecesor. El cálculo cuesta \(O(n+m)\), donde \(n\) es el número de
etapas y \(m\) el número de aristas.

- **Exacto:** enumera todas las selecciones de aceleraciones factibles,
  recalcula la ruta crítica y elige la duración mínima; los empates se
  resuelven por menor costo y luego por IDs. Complejidad
  \(O(2^n(n+m))\), límite por defecto de 15 etapas configurable con
  `--max-etapas`. Si el flujo es una cadena, el exacto es la Mochila 0/1 de la
  Etapa 1 (\(O(nB)\), sin límite de etapas).
- **Heurístico:** en cada iteración recalcula la ruta crítica actual y elige
  una etapa aún no acelerada sobre ella que quepa en el presupuesto y tenga
  reducción positiva máxima por costo. Desempate (segunda entrega): mayor
  \(d_i/c_i\); luego mayor \(d_i\); luego menor índice. Si hay varias rutas
  críticas se toma la lexicográficamente menor. Complejidad \(O(n(n+m))\).

La heurística no garantiza optimalidad. La prueba y el contraejemplo usan una
cadena de tres etapas:

| Etapa | Duración normal | Costo | Reducción | Razón reducción/costo |
|---|---:|---:|---:|---:|
| A | 5 | 2 | 4 | 2.00 |
| B | 6 | 3 | 5 | 1.67 |
| C | 6 | 3 | 5 | 1.67 |

Con precedencias A→B→C y presupuesto 6, la heurística escoge A primero y luego
B (desempate por ID): costo 5, reducción 9 y duración 8. El exacto escoge B y
C: costo 6, reducción 10 y duración 7. Así, la ruta crítica resultante de la
heurística es una unidad más larga.

## Interfaz de línea de comandos

Comparar los cuatro métodos conjuntos, fijar semilla/iteraciones y guardar el
JSON:

```powershell
py -3 -m subproyecto3 conjunto entrada_G3_mochila_20_nodos_ejemplo.json --metodo comparar --semilla 42 --iteraciones 100 --salida salidas
```

Resolver un solo método:

```powershell
py -3 -m subproyecto3 conjunto entrada_G3_mochila_20_nodos_ejemplo.json --metodo exacto --salida salidas
py -3 -m subproyecto3 conjunto entrada_G3_mochila_20_nodos_ejemplo.json --metodo recocido_simulado --semilla 42 --iteraciones 300 --salida salidas
```

Evaluar un DAG; la instancia de referencia es una cadena de 20 etapas, por lo
que `--metodo comparar` resuelve el exacto con la mochila:

```powershell
py -3 -m subproyecto3 dag entrada_G3_mochila_20_nodos_ejemplo.json --metodo heuristico --salida salidas
py -3 -m subproyecto3 dag mi_entrada_dag.json --metodo comparar --max-etapas 15 --salida salidas
```

Si `python` no está disponible en Windows, `py -3` invoca el lanzador de
Python. Las salidas se guardan en la carpeta indicada como archivos JSON.

## Resultados de la entrada G3

La entrada contiene 20 etapas, 12 riesgos, 35 variantes de auditoría y
presupuesto conjunto 100. Se ejecutó la comparación con semilla 42 y 100
iteraciones:

| Método | Reducción | Duración | Costo auditoría | Costo aceleración | Costo total | Pérdida vs. exacto | Tiempo medido (s) |
|---|---:|---:|---:|---:|---:|---:|---:|
| DP conjunta exacta | 58 | 443 | 24 | 76 | 100 | 0 | 1.4726 |
| Voraz ponderado + DP | 56 | 445 | 26 | 74 | 100 | 2 | 0.0008 |
| Búsqueda local | 56 | 445 | 26 | 74 | 100 | 2 | 0.0078 |
| Recocido simulado | 56 | 445 | 26 | 74 | 100 | 2 | 0.0191 |

La solución exacta seleccionó `E07:completa`, `E17:completa`,
`E18:completa` y `E19:parcial`, cubriendo R01–R12; aceleró E03, E04, E06, E08,
E12 y E16. Los resultados se exportaron a:

- `salidas/conjunto_entrada_G3_mochila_20_nodos_ejemplo_exacto.json`
- `salidas/conjunto_entrada_G3_mochila_20_nodos_ejemplo_comparar.json`

Para el DAG de referencia, la heurística aceleró E02, E03, E04, E06, E08 y
E12, usó costo 72, obtuvo reducción 55 y ruta crítica/duración 446. Como el
flujo es una cadena, el exacto es la mochila de la Etapa 1 y logra también
reducción 55 (la heurística coincide con el óptimo en esta instancia). Los
resultados quedaron en
`salidas/dag_entrada_G3_mochila_20_nodos_ejemplo_heuristico.json` y
`salidas/dag_entrada_G3_mochila_20_nodos_ejemplo_comparar.json`.

Los tiempos son observaciones de una ejecución local, no garantías de
rendimiento. La prueba de DAG pequeña verifica el contraejemplo anterior.

## Pruebas y documentación actualizada

`tests/test_stage3.py` cubre la optimalidad conjunta frente a enumeración
exhaustiva en una entrada pequeña, falta de solución bajo presupuesto,
factibilidad y reproducibilidad de las heurísticas, comparación, ruta crítica,
caso no óptimo, límite del exacto DAG y exportación CLI. También se prueba el
rechazo de ciclos al cargar G3.

Ejecutar toda la suite desde la raíz:

```powershell
py -3 -m pytest -q
```

Se actualizaron `01-entrada-datos.md`, `02-requisitos.md`, `03-diseno.md`,
`04-tareas.md`, `05-pruebas.md`, `README.md` y `subproyecto3_contexto.md`.
