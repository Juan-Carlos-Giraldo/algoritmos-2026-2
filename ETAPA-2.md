# Etapa 2: cobertura mínima de riesgos de auditoría

## Objetivo y alcance

La Etapa 2 implementa la Parte II del proyecto: seleccionar variantes de
auditoría que cubran todos los riesgos declarados. La solución respeta que las
variantes de una misma etapa son excluyentes, y ofrece dos objetivos:

- **No ponderado:** minimizar la cantidad de variantes.
- **Ponderado:** minimizar la suma de costos de auditoría.

Esta etapa no consume el presupuesto conjunto de aceleración y auditoría; esa
integración pertenece a la Etapa 3.

## Cambios realizados

- Se añadió `grupo_exclusivo` a `Interaccion`. El cargador G3 asigna el ID de la
  etapa a cada candidata `etapa:variante`; candidatas del formato legado sin
  grupo permanecen independientes.
- Se creó `subproyecto3/cobertura.py` con:
  - voraz no ponderado, que elige la candidata con más riesgos nuevos;
  - voraz ponderado, que minimiza costo por riesgo nuevo;
  - desempate determinista por ID;
  - comprobación de que la decisión voraz todavía permite completar la
    cobertura;
  - DP exacta por máscaras, permitiendo omitir una etapa o elegir una sola de
    sus variantes;
  - fuerza bruta de hasta 20 candidatas como oráculo para instancias pequeñas;
  - comparación de los resultados, la razón voraz/óptimo y `H(d)`.
- Se añadió el comando `cobertura`, opciones ponderada y fuerza bruta, e
  instalación opcional de la respuesta en JSON, con nombres distintos por
  objetivo y método exacto.
- Se amplió el informe HTML con ambas coberturas, comparación DP/voraz y
  reconstrucción de variantes; `generar-informe` crea el mismo reporte para una
  entrada G3 específica.
- Se agregaron pruebas unitarias e integración de exclusividad, exactitud,
  límite del oráculo y exportación CLI.
- Se actualizaron los documentos de requisitos, diseño, tareas, pruebas,
  contexto, entrada y uso en README.

## Algoritmos

### Voraces

En cada iteración se consideran solo candidatas que no comparten un grupo de
exclusividad con una selección previa y que cubren al menos un riesgo nuevo.
El voraz no ponderado maximiza la cantidad de riesgos nuevos; el ponderado
minimiza

\[
\frac{\text{costo de auditoría}}{\text{cantidad de riesgos nuevos}}.
\]

Los empates se resuelven por ID lexicográfico. La factibilidad restante se
verifica antes de aceptar una candidata. Para grupos con más de una opción, el
voraz requiere una candidata que cubra la unión del grupo; en G3 esa función la
cumple la variante `completa`.

### Solución exacta por máscaras de riesgos

Se codifican los \(r\) riesgos en máscaras de bits. Para cada grupo de
exclusividad se procesa cada variante posible (o no elegir variante), y cada
estado conserva el menor objetivo conocido para una máscara:

\[
DP_i[M] = \text{menor cantidad o costo que produce la máscara }M
\]

Para cada opción \(v\) del grupo \(i\), la transición es

\[
DP_i[M \cup C_v] =
\min(DP_i[M \cup C_v],\ DP_{i-1}[M] + w_v),
\]

donde \(C_v\) es la máscara de riesgos cubiertos y \(w_v=1\) para el objetivo
no ponderado o el costo de auditoría para el ponderado. El estado inicial es
\(DP_0[0]=0\); la respuesta es el estado de máscara completa. Como cada grupo
se procesa una sola vez, nunca se seleccionan dos variantes de la misma etapa.

La fuerza bruta enumera todos los subconjuntos, descarta los que violan
exclusividad y elige el de menor objetivo. Está limitada a 20 candidatas; por
eso no se ejecuta ingenuamente sobre las 35 opciones de G3.

## Análisis de eficiencia

Sean \(r\) el número de riesgos, \(m\) el número de candidatas, \(g\) el número
de grupos y \(q_i\) la cantidad de opciones del grupo \(i\):

- **DP exacta:** \(O(2^r \sum_i q_i)=O(2^r m)\) tiempo y \(O(2^r)\) espacio.
- **Fuerza bruta:** \(O(m2^m)\) tiempo y \(O(m)\) espacio auxiliar.
- **Voraz:** como cada selección añade al menos un riesgo, realiza a lo sumo
  \(\min(g,r)\) selecciones. Al revisar candidatas y factibilidad por grupos,
  su cota es \(O(\min(g,r)(m+g)r)\), usando conjuntos/máscaras de hasta \(r\)
  riesgos.

En el problema estándar de Set Cover sin exclusividad, el análisis clásico
acota el algoritmo voraz por \(H(d)=\sum_{j=1}^d 1/j\), donde \(d\) es el
tamaño máximo de un conjunto. G3 impone elegir como máximo una variante por
etapa, una restricción de grupos que altera ese modelo. Por ello, el programa
informa `H(d)` y la razón medida, pero no presenta `H(d)` como una garantía
teórica para esta instancia.

### Reducción formal desde Cobertura de Vértices

Dada una instancia \(G=(V,E)\), se toma \(U=E\) y se crea un conjunto
\(S_v=\{e\in E:e\text{ incide en }v\}\) para cada vértice. Esta construcción
cuesta tiempo polinomial, \(O(|V|+|E|)\) con listas de adyacencia.

Si \(C\subseteq V\) es una cobertura de vértices, cada arista tiene un extremo
en \(C\), luego pertenece al conjunto correspondiente y los \(S_v\) para
\(v\in C\) cubren \(U\). Recíprocamente, si una familia de conjuntos cubre
\(U\), los vértices asociados inciden en cada arista y forman una cobertura
de vértices de igual tamaño. Así,
\[
\operatorname{VC}(G)\le k
\iff
\operatorname{SetCover}(U,\{S_v:v\in V\})\le k.
\]
La reducción prueba NP-dificultad del Set Cover estándar. No introduce la
exclusividad entre variantes que modela G3.

### Deducción de la complejidad voraz

Sea \(n\) la cantidad de candidatas y \(r\) la cantidad de riesgos. En una
iteración se recorren las \(n\) candidatas; calcular cuántos riesgos nuevos
cubre cada una cuesta hasta \(O(r)\), así que la selección cuesta \(O(nr)\).
Cada iteración incorpora al menos un riesgo nuevo, por lo que hay como máximo
\(r\) iteraciones. De aquí:
\[
T(n,r)\le r\cdot O(nr)=O(nr^2).
\]
El análisis de la implementación con grupos exclusivos, con \(m\) candidatas
y \(g\) grupos, es \(O(\min(g,r)(m+g)r)\). En Set Cover estándar,
\(m=g=n\), por lo que se obtiene
\(O(nr\min(n,r))\subseteq O(nr^2)\). La primera expresión contempla el costo
de filtrar decisiones que impedirían terminar la cobertura; la segunda es la
cota simplificada solicitada para \(n\) candidatos y \(r\) riesgos.

## Validación empírica de \(H_r\)

El experimento separado del caso G3 generó 100 instancias sin exclusividad
para cada \(r=4,\ldots,12\) (900 en total) y calculó el óptimo con la DP por
máscaras. La máxima razón voraz/óptimo fue 1.5; la mayor fracción
razón/\(H_r\) fue 0.72; no hubo violaciones. Esto contrasta empíricamente, no
demuestra, la garantía universal.

La garantía se formula para el Set Cover estándar. Si \(d\) es el máximo
tamaño de una candidata, la cota más ajustada es \(H_d\), y \(d\le r\)
implica \(H_d\le H_r\). La prueba de cargos armónicos y el protocolo
reproducible están en `informe_tecnico_etapa1.md`. Las instancias G3 con exclusividad
siguen siendo comparaciones empíricas y no heredan automáticamente esa
garantía.

Los tiempos, los datos completos y las figuras generadas se guardan bajo
`salidas/validacion_experimental/`.

## Ejecución y resultado de la instancia G3

Desde la raíz del proyecto:

```powershell
py -3 -m subproyecto3 cobertura entrada_G3_mochila_20_nodos_ejemplo.json
py -3 -m subproyecto3 cobertura entrada_G3_mochila_20_nodos_ejemplo.json --ponderado
py -3 -m subproyecto3 cobertura entrada_G3_mochila_20_nodos_ejemplo.json --ponderado --salida salidas
```

La entrada declara 12 riesgos, 20 etapas y 35 candidatas. La DP exacta se
ejecutó por máscaras; la fuerza bruta devuelve el error de límite por superar
las 20 candidatas.

| Método | Variantes seleccionadas | Objetivo | Razón vs. óptimo | H(4) |
|---|---|---:|---:|---:|
| Exacto, no ponderado | E01:completa, E03:completa, E05:completa, E10:completa | 4 variantes | 1.0000 | 2.0833 |
| Voraz, no ponderado | E01:completa, E03:completa, E06:completa, E16:completa | 4 variantes | 1.0000 | 2.0833 |
| Exacto, ponderado | E01:parcial, E18:completa, E19:completa, E20:completa | costo 24 | 1.0000 | 2.0833 |
| Voraz, ponderado | E01:completa, E03:parcial, E06:completa, E16:completa | costo 26 | 1.0833 | 2.0833 |

Ambos métodos cubren R01–R12, y cada selección contiene como máximo una
variante por etapa. Los resultados satisfacen la comparación empírica con
`H(4)` en esta entrada; esto no constituye una prueba de garantía general para
G3.

## Pruebas y documentación

`tests/test_stage2.py` comprueba la coincidencia entre DP y fuerza bruta en una
instancia pequeña, la exclusividad, la cobertura completa, la comparación de
ambos voraces, el rechazo por límite en G3 y la salida JSON del CLI.

Ejecutar todas las pruebas:

```powershell
py -3 -m pytest -q
```

Para generar `salidas/informe.html` con una entrada G3 específica:

```powershell
py -3 -m subproyecto3 generar-informe entrada_G3_mochila_20_nodos_ejemplo.json --salida salidas
```

## Referencias

- Chvátal, V. (1979). “A greedy heuristic for the set-covering problem”.
  *Mathematics of Operations Research*, 4(3), 233–235.
- Johnson, D. S. (1974). “Approximation algorithms for combinatorial problems”.
  *Journal of Computer and System Sciences*, 9(3), 256–278.
- Karp, R. M. (1972). “Reducibility among combinatorial problems”. En
  *Complexity of Computer Computations*, 85–103.
