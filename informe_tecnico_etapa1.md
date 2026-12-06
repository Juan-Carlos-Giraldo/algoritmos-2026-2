# Informe técnico: análisis y validación de las partes 1, 2 y 3

## 1. Resumen

Este informe reúne el análisis algorítmico y la validación experimental de las
tres partes del subproyecto:

1. aceleración de una cadena, modelada como Mochila 0/1;
2. cobertura de riesgos, como Set Cover estándar y como variantes con
   exclusividad por etapa;
3. optimización conjunta y aceleración sobre flujos DAG.

La Etapa 2 está implementada. Este documento consolida los resultados técnicos
de todas las partes; el README actualizado contiene el manual de uso y enlaza
el informe, el ejecutor de experimentos y sus resultados.

## 2. Reducción formal de Cobertura de Vértices a Set Cover

### 2.1 Construcción

Sea una instancia de Cobertura de Vértices \(G=(V,E)\) y un entero \(k\).
Construimos una instancia de Set Cover:

- universo \(U=E\), es decir, cada arista del grafo es un elemento que debe
  quedar cubierto;
- por cada vértice \(v\in V\), creamos el conjunto
  \(S_v=\{e\in E:e\text{ es incidente a }v\}\);
- límite de conjuntos \(k\).

La construcción requiere tiempo polinomial: enumerar vértices y aristas y
construir sus incidencias cuesta \(O(|V|+|E|)\) con listas de adyacencia.

### 2.2 Prueba de corrección

**Si existe una cobertura de vértices \(C\subseteq V\), entonces existe una
cobertura de conjuntos de tamaño \(|C|\).** Por definición, cada arista
\(e\in E\) tiene al menos uno de sus extremos en \(C\). Para ese extremo \(v\),
\(e\in S_v\). Por tanto, los conjuntos \(\{S_v:v\in C\}\) cubren todo \(U=E\),
y su cantidad es \(|C|\).

**Si existe una cobertura de conjuntos \(\mathcal{S}'\) que cubre \(U\),
entonces existe una cobertura de vértices del mismo tamaño.** Cada conjunto
de la familia construida corresponde a un vértice. Como los conjuntos de
\(\mathcal{S}'\) cubren cada elemento \(e\in U\), al menos uno de los
vértices correspondientes es incidente a \(e\). Los vértices asociados a
\(\mathcal{S}'\) cubren todas las aristas y forman una cobertura de vértices
de tamaño \(|\mathcal{S}'|\).

Así,
\[
\operatorname{VC}(G)\le k
\quad\Longleftrightarrow\quad
\operatorname{SetCover}(U,\{S_v\})\le k.
\]
La reducción conserva el umbral y es polinomial; por ello Set Cover es
NP-difícil. Este argumento se refiere al Set Cover sin restricciones
adicionales. La exclusividad de variantes G3 es una restricción distinta y no
se obtiene ni se analiza con esta reducción.

## 3. Voraz de Set Cover: deducción de \(T(n,r)\)

Sea \(n\) la cantidad de conjuntos candidatos y \(r=|U|\) la cantidad de
elementos/riesgos. En cada iteración, el voraz escoge el conjunto que cubre
más elementos todavía no cubiertos.

1. Una iteración examina los \(n\) candidatos.
2. En la representación por conjuntos, contar los elementos nuevos de cada
   candidato cuesta \(O(r)\) en el peor caso.
3. Por tanto, seleccionar el mejor candidato cuesta \(O(nr)\) por iteración.
4. Cada iteración cubre al menos un elemento nuevo; como hay \(r\) elementos,
   se ejecutan a lo sumo \(r\) iteraciones.

Luego:
\[
T(n,r)\le r\cdot O(nr)=O(nr^2).
\]
La inicialización de las coberturas cuesta \(O(nr)\), que queda dominada por
la cota anterior para \(r\ge1\). El espacio para una matriz explícita de
incidencia es \(O(nr)\); la implementación almacena coberturas como máscaras
de bits, lo que acelera las operaciones prácticas, pero no cambia la cota
abstracta anterior si se cobra el costo de recorrer \(r\) elementos.

### 3.1 Relación con la cota de la implementación G3

En G3, las alternativas de una etapa son mutuamente excluyentes. Si \(m\) es
el número de candidatos y \(g\) el número de grupos, la implementación que
comprueba la factibilidad restante tiene la cota:
\[
O(\min(g,r)(m+g)r).
\]
Cada selección añade al menos un riesgo y consume como máximo un grupo, de ahí
\(\min(g,r)\). En Set Cover estándar sin exclusividad, cada conjunto es un
grupo independiente: \(g=m=n\). Entonces:
\[
O(\min(n,r)(n+n)r)
=O(nr\min(n,r))
\subseteq O(nr^2).
\]
Si \(n\ge r\), la expresión es \(O(nr^2)\); si \(n<r\), es \(O(n^2r)\), que
también está acotada por \(O(nr^2)\). Por tanto, la expresión del análisis de
G3 y la del enunciado coinciden como cota superior en la notación \(n,r\).

La validación de \(H_r\) de este informe usa instancias estándar sin grupos.
Para el caso G3 con exclusividad solo se conservan comparaciones empíricas:
no se afirma que la garantía clásica se aplique a ese modelo.

## 4. Garantía armónica y prueba de \(H_r\)

Sea \(d\) el tamaño máximo de un conjunto candidato; necesariamente \(d\le r\).
El algoritmo voraz de Set Cover estándar satisface la razón de aproximación
\(H_d=\sum_{j=1}^{d}1/j\), y por monotonía \(H_d\le H_r\).

Una forma de probarlo es asignar a cada elemento cubierto en una iteración un
cargo igual a \(1/k\), donde \(k\) es la cantidad de elementos nuevos que
cubre el conjunto elegido en esa iteración. Cada conjunto elegido recibe un
cargo total de \(k(1/k)=1\), así que la suma de cargos de todos los elementos
es exactamente la cantidad de conjuntos de la solución voraz.

Considérese un conjunto \(S\) de una solución óptima y ordenemos sus elementos
según cuándo los cubre el voraz. Cuando se cubre el elemento \(j\), quedan al
menos \(|S|-j+1\) elementos de \(S\) sin cubrir. Como \(S\) era una opción
disponible, la elección voraz cubre al menos esa cantidad de elementos nuevos.
El cargo del elemento es entonces como máximo
\(1/(|S|-j+1)\). Sumando los cargos asignados a los elementos de \(S\), se
obtiene como máximo \(H_{|S|}\le H_d\). Asignando cada elemento a uno de los
conjuntos de una solución óptima y sumando sobre esos conjuntos, el costo
voraz total es a lo sumo \(H_d\cdot OPT\le H_r\cdot OPT\).

Este análisis es el resultado clásico para Set Cover sin exclusividad,
asociado a Johnson (1974) y Chvátal (1979). La prueba anterior explica el
argumento armónico; la revisión bibliográfica y el modelo deben citarse junto
con la demostración, no reemplazarse por la experimentación.

## 5. DP de cobertura por máscaras

Los \(r\) riesgos se codifican con máscaras. Para cada máscara \(M\), la DP
guarda la menor cantidad de conjuntos que cubre exactamente/al menos los
riesgos representados por \(M\). Al procesar cada uno de los \(n\) candidatos,
se mantiene la opción de no seleccionarlo o agregarlo:
\[
DP_i[M\cup C_i]=\min(DP_i[M\cup C_i],DP_{i-1}[M]+1).
\]
Hay como máximo \(2^r\) máscaras; por candidato se recorre el conjunto de
estados alcanzables. El costo de las transiciones es \(O(n2^r)\) y la tabla
de objetivos usa \(O(2^r)\) espacio. La versión agrupada de G3 procesa cada
grupo con sus variantes y conserva como máximo una opción por grupo; su tiempo
es \(O(2^r\sum_i q_i)\), con \(q_i\) opciones en el grupo \(i\).

La medición se hizo sobre Set Cover estándar y se registró la DP exacta por
máscaras para universos de tamaño \(r=4,\ldots,12\). Las mediciones reales
incluyen los detalles de desempate y reconstrucción del código Python; las
cotas anteriores describen el número de estados y transiciones.

## 6. Parte 3: algoritmos medidos

- **Conjunto exacto:** DP de máscara de riesgos y presupuesto conjunto,
  maximizando la reducción de aceleración y reconstruyendo auditorías y
  aceleraciones.
- **Voraz + DP:** cobertura ponderada y DP de cadena con el presupuesto
  restante.
- **Búsqueda local y recocido:** vecinos de adición/retiro/intercambio de
  candidatas, y DP de aceleración para cada vecino factible.
- **DAG exacto:** enumeración de selecciones de aceleración; hasta
  \(O(2^n(n+m))\).
- **DAG heurístico:** recalcula la ruta crítica y elige una aceleración
  elegible; hasta \(O(n(n+m))\).

Las mediciones conjuntas varían \(n\) con \(r=6\) fijo. Las del DAG incluyen
grafos acíclicos dirigidos con aristas de avance, y se mide el exacto hasta
12 nodos y el heurístico hasta 256 nodos. Son mediciones de implementación,
no pruebas de las cotas asintóticas.

## 7. Validación experimental reproducible

### 7.1 Protocolo

- Plataforma observada: Python 3.12.10, Windows 11 de 64 bits.
- Semilla pseudoaleatoria: `20261206`.
- Tiempo: `time.perf_counter`; cada punto reporta la mediana de 3 ejecuciones.
- Voraz y DP de máscaras: universos aleatorios de riesgos y candidatos, con
  cobertura total garantizada y sin grupos de exclusividad.
- Contraste de \(H_r\): 100 instancias independientes para cada
  \(r=4,\ldots,12\), 900 instancias en total; para cada instancia, el óptimo
  se obtiene con la DP exacta.
- Set Cover escalamiento \(T(n,r)\): medición con \(r\) fijo y \(n\) variable,
  y un caso de cobertura singleton con \(n=r\) que fuerza \(r\) rondas voraces.
- DP de máscaras: \(n=\max(8,2r)\).
- Conjunto y DAG: generadores sintéticos deterministas; se registran los
  parámetros \(n,r,m,B\), las muestras individuales y sus medianas en CSV/JSON.

Las instancias aleatorias se generan con conjuntos independientes, con
probabilidad de inclusión 0.32 por riesgo; se añade cualquier riesgo que
hubiera quedado sin cobertura a un candidato aleatorio. Cada candidata queda
en un grupo distinto (`grupo_exclusivo = None`), por lo que este experimento
sí corresponde al Set Cover estándar.

### 7.2 Resultados de \(H_r\)

| \(r\) | Instancias | \(H_r\) | Máxima razón voraz/óptimo | Promedio de razón | Violaciones |
|---:|---:|---:|---:|---:|---:|
| 4 | 100 | 2.0833 | 1.5000 | 1.0200 | 0 |
| 5 | 100 | 2.2833 | 1.5000 | 1.0283 | 0 |
| 6 | 100 | 2.4500 | 1.5000 | 1.0300 | 0 |
| 7 | 100 | 2.5929 | 1.5000 | 1.0383 | 0 |
| 8 | 100 | 2.7179 | 1.5000 | 1.0358 | 0 |
| 9 | 100 | 2.8290 | 1.5000 | 1.0467 | 0 |
| 10 | 100 | 2.9290 | 1.5000 | 1.0583 | 0 |
| 11 | 100 | 3.0199 | 1.5000 | 1.0375 | 0 |
| 12 | 100 | 3.1032 | 1.3333 | 1.0600 | 0 |

En las 900 instancias, la máxima razón observada fue 1.5; la mayor fracción
razón/\(H_r\) fue 0.72. No hubo violaciones de \(H_r\). Esto es evidencia
experimental compatible con la garantía para estas instancias generadas; no
es una prueba universal ni se extrapola al Set Cover con exclusividad G3.

![Razón observada frente a H_r](salidas/validacion_experimental/razon_voraz_vs_Hr.png)

### 7.3 Tiempos representativos

Tiempos en segundos; cada valor es la mediana de tres ejecuciones de la misma
instancia.

**Voraz y número de candidatos** (\(r=12\) fijo):

| \(n\) | 8 | 16 | 32 | 64 | 128 | 256 |
|---|---:|---:|---:|---:|---:|---:|
| Tiempo | 0.0000694 | 0.0000988 | 0.0001750 | 0.0003408 | 0.0003896 | 0.0006652 |

Con \(r\) fijo, \(O(nr^2)\) se reduce a crecimiento lineal en \(n\); la curva
de referencia \(nr^2\) está superpuesta en el gráfico. El barrido singleton
fuerza hasta \(r\) iteraciones y contrasta el crecimiento simultáneo de \(n\)
y \(r\):

| \(n=r\) | 4 | 8 | 16 | 32 | 64 | 128 | 256 |
|---:|---:|---:|---:|---:|---:|---:|---:|
| Tiempo (s) | 0.0000203 | 0.0000420 | 0.0001166 | 0.0003812 | 0.0022917 | 0.0064156 | 0.0225668 |

La gráfica superpone \(nr^2\) normalizada al último dato; se presenta para
contrastar la forma del crecimiento y no como ajuste de una constante. La
implementación usa máscaras de bits (enteros de precisión arbitraria) y las
instancias finitas incluyen costos fijos de Python; por eso los puntos medidos
no tienen que coincidir con la curva abstracta de peor caso.

**DP por máscaras** (\(n=2r\), salvo \(r=4\), \(n=8\)):

| \(r\) | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Tiempo | 0.0000367 | 0.0000362 | 0.0000538 | 0.0000908 | 0.0001824 | 0.0005595 | 0.0007779 | 0.0013759 | 0.0021821 |

La pequeña inversión observada entre \(r=9\) y \(r=10\) ilustra el ruido de
mediciones cortas; la escala general crece junto con el espacio de máscaras.

**Conjunto exacto** (\(r=6\) fijo):

| \(n\) etapas | 6 | 8 | 10 | 12 | 16 | 20 | 24 |
|---:|---:|---:|---:|---:|---:|---:|---:|
| Tiempo (s) | 0.000560 | 0.001676 | 0.003457 | 0.005967 | 0.011478 | 0.019241 | 0.030503 |

**DAG exacto y heurístico**:

| \(n\) | Exacto (s) | Heurístico (s) |
|---:|---:|---:|
| 4 | 0.000279 | — |
| 6 | 0.000810 | — |
| 8 | 0.003010 | 0.000137 |
| 10 | 0.014951 | — |
| 12 | 0.074574 | — |
| 16 | — | 0.000400 |
| 32 | — | 0.001457 |
| 64 | — | 0.006507 |
| 128 | — | 0.027903 |
| 256 | — | 0.138358 |

![Tiempo contra n para los algoritmos medidos](salidas/validacion_experimental/tiempo_vs_n.png)

![Escalamiento conjunto n,r del voraz](salidas/validacion_experimental/voraz_complejidad_nr2.png)

## 8. Ejecución y archivos generados

Desde la raíz del proyecto:

```powershell
py -3 -m pip install -r requirements.txt
py -3 medir_complejidad.py --salida salidas/validacion_experimental --semilla 20261206 --repeticiones 3 --instancias-cota 100
```

El programa `medir_complejidad.py` produce:

- `mediciones_complejidad.csv`: cada algoritmo, tamaño, muestra y mediana;
- `resultados_complejidad.json`: configuración, entorno y todas las
  mediciones;
- `verificacion_cota_Hr.json`: resultados completos de las 900 instancias;
- `tiempo_vs_n.png`: tiempos para las partes 1, 2 y 3 y sus escalas;
- `voraz_complejidad_nr2.png`: barrido conjunto del voraz en \(n,r\);
- `razon_voraz_vs_Hr.png`: razón máxima observada comparada con \(H_r\).

La dependencia de gráficas está declarada en `requirements.txt`. Las salidas
se conservan en `salidas/validacion_experimental/`.

## 9. Referencias

- Chvátal, V. (1979). “A greedy heuristic for the set-covering problem”.
  *Mathematics of Operations Research*, 4(3), 233–235.
- Johnson, D. S. (1974). “Approximation algorithms for combinatorial problems”.
  *Journal of Computer and System Sciences*, 9(3), 256–278.
- Karp, R. M. (1972). “Reducibility among combinatorial problems”. En
  *Complexity of Computer Computations*, 85–103.
