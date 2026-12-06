# Informe técnico — Segunda entrega, Grupo 3

**Subproyecto 3: ruta crítica con aceleración bajo presupuesto y cobertura mínima de auditoría**

Universidad de Caldas · Análisis y Diseño de Algoritmos · 2026-B

Integrantes: Mariana García Ramírez · Juan Carlos Giraldo Alzate

Repositorio: <https://github.com/Juan-Carlos-Giraldo/algoritmos-2026-2>

---

## 1. Resumen

Este informe cubre las tres piezas que corresponden al Grupo 3 en la segunda
entrega, implementadas sobre la cadena y la auditoría de la primera entrega:

- **V1.** Auditoría ponderada por costo, con traza de cada elección y la cota
  \(H(d)\).
- **V2.** Un solo presupuesto \(B\) para auditar y acelerar, con la pérdida de
  reducción medida en la última fila de la programación dinámica.
- **V3.** Flujo paralelo sin cruce: ruta más larga en \(O(n+m_e)\), heurística
  con desempate fijo y óptimo exacto; sobre una cadena coincide con la mochila.

Cada sección trae el tamaño de la entrada, la deducción de \(T(n)\), la garantía
citada o el contraejemplo, y la medición contra la teoría.

| Pieza | Algoritmo | \(T\) | Garantía o contraejemplo | Medición (exponente medido / teórico) |
|---|---|---|---|---|
| V1 | Voraz costo/riesgos nuevos con traza; exacto por máscaras | Voraz \(O(\min(g,r)(m+g)r)\); exacto \(O(2^r m)\) | Chvátal: \(\le H(d)\cdot\mathrm{OPT}\) en el modelo estándar. Contraejemplo: el voraz da 14 y el óptimo 13 | 0.93 / 1 |
| V2 | Cobertura mínima y una sola tabla de mochila | \(O(2^r m + nB)\) | Pérdida \(\le F[B-C^*]-F[B-\lfloor H(d)C^*\rfloor]\). Contraejemplo: pérdida 4 | Ajuste de dos términos, error \(\le 7\,\%\) |
| V3 | Ruta crítica por orden topológico; heurística \(d_i/c_i\); exacto | Ruta \(O(n+m_e)\); heurística \(O(n(n+m_e)+n^2\log n)\); exacto \(O(2^n(n+m_e+n\log n))\) | Sin garantía para la heurística; contraejemplo con control \(B=4\). Problema NP-difícil | 1.00 / 1; 1.84 / 2; 2.00 por etapa / 2 |

Resultados sobre los datos de prueba del monitor (sección 7):

| Archivo | Óptimo | Algoritmo entregado |
|---|---|---|
| `variante_1.json` (V1) | costo 13 (E01, E05, E06) | voraz: costo 14 |
| `variante_2.json` (V2), \(B=30\) | cobertura 7; reducción 31 | voraz cubre con 10; reducción 27; **pérdida 4** |
| `variante_3.json` (V3), \(B=20\) | {E01, E02, E07, E10}; duración 48 | heurística {E02, E03, E06, E07}; duración 57 |

---

## 2. Alcance, datos y convenciones

### 2.1 Alcance

El grupo tiene dos integrantes: se implementan las tres variantes de la guía.
La variante del grafo con ramas cruzadas es exclusiva de equipos de tres
integrantes y no se entrega como pieza; el código de DAG admite cualquier DAG,
pero no se afirma ningún resultado sobre esa variante.

La formalización y la reducción de la primera entrega se conservan sin cambios
(`informe_tecnico_etapa1.md`, sección 2: reducción de Cobertura de Vértices a
Set Cover). La solución base sigue ejecutándose con los mismos comandos.

### 2.2 Notación

| Símbolo | Significado |
|---|---|
| \(n\) | número de etapas |
| \(g\) | número de grupos de exclusividad (una variante por etapa; \(g=n\)) |
| \(m\) | número de variantes de auditoría candidatas |
| \(r\) | número de categorías de riesgo |
| \(d\) | tamaño máximo de una candidata, \(d=\max_j \lvert S_j\rvert\le r\) |
| \(B\) | presupuesto |
| \(m_e\) | número de aristas del flujo (la \(m\) de la guía en \(O(n+m)\)) |
| \(t_i, c_i, d_i\) | duración normal, costo de aceleración y reducción de la etapa \(i\) |
| \(H(k)\) | número armónico \(\sum_{j=1}^{k}1/j\) |

Una operación sobre una máscara de \(r\) bits se cuenta como \(O(r)\), igual que en
el informe de la primera entrega; en una máquina con palabras de \(w\) bits cuesta
\(O(\lceil r/w\rceil)\) (sección 8.3).

### 2.3 Entradas usadas

| Entrada | \(n\) | \(r\) | \(m\) | Presupuesto | \(m_e\) | Uso |
|---|---:|---:|---:|---|---:|---|
| `entrada_G3_mochila_20_nodos_ejemplo.json` | 20 | 12 | 35 | \(B_{acel}=72\), conjunto 100 | 19 | V1, V2, V3 sobre cadena |
| `data-segunda-entrega/g3/variante_1.json` | 10 | 8 | 10 | \(B_{acel}=0\) | 9 | V1 |
| `data-segunda-entrega/g3/variante_2.json` | 10 | 6 | 10 | conjunto 30 | 9 | V2 |
| `data-segunda-entrega/g3/variante_3.json` | 10 | 1 | 10 | \(B_{acel}=20\) | 11 | V3 |
| `casos_control/paralelo_sin_cruce_B4.json` | 4 | — | — | \(B=4\) | 4 | control de V3 |

Los archivos `variante_*.json` son los datos de prueba que entregó el monitor.
No traen resultado, así que cada salida se contrastó con un oráculo de fuerza
bruta independiente (sección 9). Cada variante declara un solo presupuesto; el
cargador acepta uno o ambos.

La guía fija para el control de V3 el grafo \(A\to B,\ A\to C,\ B\to C,\ C\to D\),
\(B=4\) y los resultados (heurística \(\{B\}\) con duración 35; óptimo \(\{C\}\) con
duración 28), pero no publica los tiempos ni los costos de las etapas. La
instancia de `casos_control/` es una elección del equipo que reproduce esos
resultados (sección 6.5).

### 2.4 Reproducibilidad

Todos los algoritmos son deterministas; la semilla fija `20261206` gobierna los
generadores de instancias de las mediciones. Cada control guarda resultado,
tiempo y traza en `salidas/segunda_entrega/`. Los comandos están en la sección 10.
`generar-informe` produce además un informe HTML por archivo del monitor
(`salidas/informes_monitor/`), con la traza del voraz de V1, la última fila de la DP
de V2 y la traza de la heurística de V3.

---

## 3. V1 · Auditoría ponderada por costo

### 3.1 Problema y tamaño de la entrada

Dadas \(r\) categorías de riesgo y \(m\) variantes candidatas, cada una con un
conjunto \(S_j\) de riesgos y un costo \(c_j\ge 0\), elegir a lo sumo una variante
por etapa (grupo) de modo que se cubran los \(r\) riesgos con costo mínimo. La
entrada tiene tamaño \(\Theta(n+m+\sum_j\lvert S_j\rvert)\); en los datos del monitor hay una
variante por etapa (\(m=g=n\)); en la entrada G3 de referencia hay 35 variantes
para 20 etapas.

### 3.2 Algoritmos

**Exacto (DP por máscaras).** Sea \(F_k(M)\) el menor costo con que, usando solo las
primeras \(k\) etapas y a lo sumo una variante de cada una, se cubre exactamente la
máscara \(M\). Entonces
\[
F_k(M)=\min\Bigl(F_{k-1}(M),\ \min_{j\in\text{etapa }k}\ \min_{M':\,M'\cup S_j=M}\bigl(F_{k-1}(M')+c_j\bigr)\Bigr),
\]
con \(F_0(\varnothing)=0\). La respuesta es \(F_g(\text{todos})\). La implementación
avanza hacia adelante: por cada estado alcanzado y cada variante de la etapa
propaga el estado resultante (`resolver_cobertura_exacta`).

**Voraz ponderado con traza.** En cada ronda se elige, entre las candidatas de
etapas aún no usadas que aporten riesgos nuevos y que dejen posible completar la
cobertura, la de menor razón \(c_j/\lvert S_j\setminus C\rvert\), donde \(C\) es el conjunto de
riesgos ya cubiertos (`voraz_cobertura`). Cada ronda registra en la traza: la
candidata, su costo, los riesgos nuevos, la razón, los riesgos cubiertos y
pendientes acumulados, el costo acumulado y las tres siguientes mejores candidatas.

### 3.3 Deducción de \(T\)

**Voraz.** Cada ronda cubre al menos un riesgo nuevo y consume un grupo, así que hay
a lo sumo \(\min(g,r)\) rondas. En cada ronda:

1. se calculan las uniones por prefijos y sufijos de los grupos activos, para saber
   si una candidata deja posible la cobertura completa: \(O(g)\) operaciones sobre
   máscaras;
2. para cada una de las \(m\) candidatas se calcula \(\lvert S_j\setminus C\rvert\) y la razón, y se
   comprueba la factibilidad con las uniones del paso 1: \(O(1)\) operaciones sobre
   máscaras por candidata;
3. se ordenan los elegibles, \(O(m\log m)\), que queda dominado por \(O(mr)\) cuando
   \(m\le 2^r\).

Con \(O(r)\) por operación sobre máscaras, una ronda cuesta \(O((m+g)r)\), y
\[
T_{\text{voraz}}(n,r)=O\bigl(\min(g,r)\,(m+g)\,r\bigr).
\]
La traza añade \(O(r)\) por ronda y no cambia el orden. En Set Cover estándar,
sin exclusividad, cada candidata es un grupo (\(g=m=n\)) y la cota se reduce a
\(O(n\,r\min(n,r))\subseteq O(nr^2)\), la del enunciado. Con \(r\) fijo es lineal en
\(n\).

**Exacto.** El algoritmo hace a lo sumo \(2^r\) estados por etapa y \(\sum_k\lvert\text{variantes}_k\rvert=m\)
propagaciones por estado: \(O(2^r m)\) transiciones. La implementación guarda con cada
estado la lista ordenada de ids elegidos, para reconstruir la solución sin tabla de
padres; eso suma \(O(s\log s)\) por transición con \(s\le\min(g,r)\), de modo que el
cómputo real está en \(O(2^r\,m\,r\log r)\). El orden exponencial en \(r\) no cambia, y
el espacio es \(O(2^r s)\).

### 3.4 Garantía: cota \(H(d)\) de Chvátal

**Teorema (Chvátal, 1979; Johnson, 1974 para el caso no ponderado).** En Set Cover
con costos no negativos, el voraz que elige en cada ronda la candidata de menor razón
\(c_j/\lvert S_j\setminus C\rvert\) devuelve un costo a lo sumo \(H(d)\cdot\mathrm{OPT}\), con
\(d=\max_j\lvert S_j\rvert\); y \(H(d)\le H(r)\le 1+\ln r\).

*Demostración.* Al cubrir un riesgo \(e\) en una ronda donde se eligió \(S_j\) se le
asigna el precio \(p_e=c_j/\lvert S_j\setminus C\rvert\). Los \(\lvert S_j\setminus C\rvert\) riesgos nuevos suman \(c_j\), de modo que
el costo del voraz es \(\sum_e p_e\). Sea \(\mathcal{O}\) un óptimo. Todo riesgo está en algún
\(S\in\mathcal{O}\), luego
\[
\sum_{e}p_e\ \le\ \sum_{S\in\mathcal{O}}\ \sum_{e\in S}p_e .
\]
Fijemos \(S\in\mathcal{O}\) con \(k=\lvert S\rvert\) y ordenemos sus riesgos \(e_1,\dots,e_k\) por el
momento en que el voraz los cubre. Cuando se cubre \(e_i\) quedan sin cubrir al menos
\(k-i+1\) riesgos de \(S\) (\(e_i,\dots,e_k\)), así que \(S\) era una candidata disponible
con razón \(\le c_S/(k-i+1)\); como el voraz elige la razón mínima, \(p_{e_i}\le c_S/(k-i+1)\).
Sumando, \(\sum_i p_{e_i}\le c_S\,H(k)\le c_S\,H(d)\). Sumando sobre \(\mathcal{O}\) se obtiene
\(\sum_e p_e\le H(d)\sum_{S\in\mathcal{O}}c_S=H(d)\,\mathrm{OPT}\). \(\blacksquare\)

**Cuándo aplica.** La prueba usa que \(S\) *estaba disponible* en el momento de
cubrir \(e_i\). Con variantes exclusivas por etapa eso puede fallar: si el voraz
eligió otra variante de la misma etapa, \(S\) ya no es elegible y la desigualdad se
rompe. Por eso:

- en los datos del monitor (una variante por etapa) el modelo es el estándar y la
  garantía aplica (`garantia_teorica_h_d_aplicable: true`);
- en la entrada G3 de 20 etapas (variantes `parcial` y `completa` por etapa) la
  garantía clásica no se transfiere y \(H(d)\) se reporta solo como comparación
  empírica (`garantia_teorica_h_d_aplicable: false`).

**Contraejemplo y ajuste de la cota.** El voraz no es óptimo:

- datos del monitor `variante_1.json`: voraz 14, óptimo 13, razón 1.077 frente a
  \(H(3)=1.833\);
- entrada G3: voraz 26, óptimo 24, razón 1.083 frente a \(H(4)=2.083\) (empírico).

La cota logarítmica no se puede mejorar en orden. La familia de peor caso
(`salidas/validacion_experimental/familia_adversaria_voraz.json`) usa dos filas
que cubren todo (óptimo 2) y \(k\) columnas de tamaños \(2^1,\dots,2^k\), con
\(r=2^{k+1}-2\): el voraz elige las \(k\) columnas.

| \(k\) | \(r\) | voraz | óptimo | razón | \(H_r\) |
|---:|---:|---:|---:|---:|---:|
| 2 | 6 | 2 | 2 | 1.0 | 2.45 |
| 3 | 14 | 3 | 2 | 1.5 | 3.25 |
| 4 | 30 | 4 | 2 | 2.0 | 3.99 |
| 5 | 62 | 5 | 2 | 2.5 | 4.71 |
| 6 | 126 | 6 | 2 | 3.0 | 5.42 |
| 7 | 254 | 7 | 2 | 3.5 | 6.12 |

La razón crece como \(k/2=\Theta(\log r)\) sin pasar de \(H_r\). Para \(k=2,3\) el óptimo
se verificó además con la DP exacta.

**Verificación empírica adicional** (semilla `20261206`, 100 instancias por cada
\(r\in\{4,\dots,12\}\)): en 900 instancias estándar no ponderadas la razón máxima fue 1.5
(0.72 de \(H_r\)); en 900 instancias ponderadas la razón máxima fue 1.67 y ninguna
superó \(H(d)\).

### 3.5 Traza del voraz

Datos del monitor, `variante_1.json` (óptimo 13):

| Paso | Elegida | Costo | Riesgos nuevos | Razón | Costo acumulado |
|---:|---|---:|---|---:|---:|
| 1 | E03:completa | 3 | R3, R5, R6 | 1.00 | 3 |
| 2 | E01:completa | 4 | R1, R2 | 2.00 | 7 |
| 3 | E05:completa | 2 | R4 | 2.00 | 9 |
| 4 | E09:completa | 5 | R7, R8 | 2.50 | 14 |

Entrada G3 de 20 etapas (óptimo 24, con E01:parcial, E18, E19 y E20):

| Paso | Elegida | Costo | Riesgos nuevos | Razón | Pendientes tras el paso |
|---:|---|---:|---|---:|---|
| 1 | E01:completa | 6 | R01, R02, R03, R10 | 1.50 | 8 |
| 2 | E16:completa | 7 | R04, R05, R09, R12 | 1.75 | 4 |
| 3 | E06:completa | 8 | R07, R08, R11 | 2.67 | 1 (R06) |
| 4 | E03:parcial | 5 | R06 | 5.00 | 0 |

La traza completa, con las siguientes candidatas de cada paso, está en
`salidas/segunda_entrega/monitor_v1_auditoria_ponderada.json` y
`control_v1_auditoria_ponderada.json`.

### 3.6 Desempate del voraz ponderado

La guía fija el desempate para la heurística del DAG, no para la auditoría. La
implementación elige la menor razón y, a igual razón, el id de candidata
lexicográficamente menor. El costo del voraz **depende** de ese criterio: en
`variante_1.json` ya el primer paso es un empate (E03 y E05, ambos con razón 1.00).
Al explorar todas las formas de desempatar, el voraz puede terminar con costo 13,
14, 16 o 17; con la regla implementada da 14. Todos los resultados respetan
\(H(3)=1.833\) (el peor, \(17/13=1.31\)). En `variante_2.json` el costo es 10 con
cualquier desempate. El control `monitor_v1_auditoria_ponderada.json` guarda esta
sensibilidad en el campo `sensibilidad_al_desempate`.

### 3.7 Medición

Serie `auditoria_ponderada_voraz_con_traza`: \(r=6\) fijo y \(n\) de 8 a 256 (6 tamaños,
\(m\approx 1.3\,n\)). Con \(r\) fijo, \(T\) es lineal en \(n\).

| \(n\) | \(m\) | Mediana (ms) |
|---:|---:|---:|
| 8 | 11 | 0.49 |
| 16 | 22 | 0.99 |
| 32 | 43 | 1.70 |
| 64 | 86 | 3.25 |
| 128 | 171 | 6.63 |
| 256 | 342 | 12.79 |

El exponente medido es 0.93 (rango 0.93–0.97 en tres corridas) frente a 1 teórico. La
figura `segunda_entrega_tiempos.png` superpone la curva \(c\cdot\min(g,r)(m+g)r\)
ajustada en escala logarítmica. La DP exacta se mide en 9 tamaños (\(r=4,\dots,12\));
cada riesgo añadido multiplica el tiempo por 1.69, menos que el 2 teórico porque el
diccionario solo guarda máscaras alcanzables.

---

## 4. V2 · Un solo presupuesto \(B\) para auditar y acelerar

### 4.1 Problema y tamaño de la entrada

Un único presupuesto \(B\) cubre la auditoría y la aceleración. El procedimiento
exigido es: cubrir los riesgos con el menor costo posible, \(C^*\); entregar el resto,
\(B-C^*\), a la mochila de la primera entrega; y medir cuánta reducción de tiempo se
pierde si la cobertura la hace el voraz. La entrada son los \(n\) triples
\((t_i,c_i,d_i)\), las \(m\) variantes de auditoría, \(r\) y \(B\); la tabla de la mochila
ocupa \(\Theta(nB)\).

### 4.2 Algoritmo y la lectura de la última fila

Sea \(F[b]\) la última fila de la tabla de la mochila 0/1 construida **una sola vez**
con presupuesto \(B\): \(F[b]\) es la mayor reducción con presupuesto de aceleración
\(b\), para todo \(0\le b\le B\). Es correcto porque \(\mathrm{dp}[n][b]\) es el óptimo del
subproblema de capacidad \(b\) para cada \(b\) (es la misma recurrencia de la primera
entrega), y el subconjunto de etapas para cualquier \(b\) se reconstruye desde
\((n,b)\).

1. Cobertura exacta de costo mínimo \(C^*\) (V1).
2. Reducción óptima: \(F[B-C^*]\); la tabla da también las etapas aceleradas.
3. Si el voraz hace la cobertura con costo \(C_v\ge C^*\) y \(C_v\le B\): reducción
   \(F[B-C_v]\), y
\[
\text{pérdida}=F[B-C^*]-F[B-C_v]\ \ge 0,
\]
porque \(F\) es no decreciente (un presupuesto mayor admite todo lo que admitía uno
menor) y \(B-C_v\le B-C^*\).

Si \(C_v>B\) el plan voraz no cabe en el presupuesto: se informa
`voraz_factible: false` y la pérdida es la reducción completa.

### 4.3 Deducción de \(T\)

Cobertura exacta \(O(2^r m)\) transiciones; voraz \(O(\min(g,r)(m+g)r)\); tabla de la
mochila \(O(nB)\) en tiempo y espacio; dos reconstrucciones \(O(n)\). Por tanto
\[
T_{V2}=O\bigl(2^r m+nB\bigr),
\]
exponencial en \(r\) y pseudopolinomial en \(B\) (la implementación añade a la
cobertura exacta el factor \(O(r\log r)\) de la sección 3.3). Leer dos celdas de una
misma fila evita construir dos tablas.

### 4.4 Garantía y contraejemplo

**Cota de la pérdida.** Si el modelo es el estándar (una variante por etapa) y
\(B\ge\lfloor H(d)\,C^*\rfloor\), la cota de V1 da \(C_v\le\lfloor H(d)C^*\rfloor\) (los costos
son enteros), y como \(F\) es no decreciente,
\[
\text{pérdida}\ \le\ F[B-C^*]-F\bigl[B-\lfloor H(d)\,C^*\rfloor\bigr].
\]
En `variante_2.json`: \(d=4\), \(H(4)=2.083\), \(C^*=7\), \(\lfloor H(4)\cdot 7\rfloor=14\);
\(F[23]=31\) y \(F[16]=22\), luego la pérdida está acotada por 9; la observada es 4.

**Contraejemplo de "la cobertura voraz sale gratis".** En `variante_2.json` el voraz
cubre con 10 en vez de 7 y la pérdida es 4 unidades de tiempo (31 frente a 27).

**Alcance.** Fijar primero la cobertura mínima no siempre da el óptimo conjunto de la
Etapa 3 (que puede preferir una cobertura más cara si libera una aceleración mejor).
En ambos conjuntos de datos coinciden: la DP conjunta de la Etapa 3 da 31 en
`variante_2.json` y 58 en la entrada G3.

### 4.5 Resultados

| Entrada | \(B\) | \(C^*\) | \(C_v\) | \(F[B-C^*]\) | \(F[B-C_v]\) | Pérdida |
|---|---:|---:|---:|---:|---:|---:|
| `variante_2.json` | 30 | 7 | 10 | 31 | 27 | **4** |
| entrada G3 (20 etapas) | 100 | 24 | 26 | 58 | 56 | **2** |

Datos del monitor: la cobertura mínima es {E01, E02} (costo 7) y deja 23 para
acelerar {E01, E02, E03, E04, E05, E06}, con duración 89 (base 120). El voraz elige
E03 (razón 0.75), E01 (3.00) y E02 (4.00); deja 20 y acelera {E01,…,E05}, con duración
93. En la entrada G3: duración 443 frente a 445.

Última fila para `variante_2.json` (índice = presupuesto de aceleración, 0 a 30):
`0 0 3 4 5 7 8 10 11 12 14 15 16 18 19 20 22 23 24 26 27 28 29 31 32 33 35 36 37 38 40`.

### 4.6 Medición

Serie `presupuesto_unico`: \(r=6\), \(B=2n\), \(n\) de 8 a 128 (5 tamaños). Como \(T\) tiene
dos términos, se ajusta \(a\,2^r m+b\,n(B+1)\) por mínimos cuadrados sobre el error
relativo:

| \(n\) | Medida (ms) | Modelo (ms) | Error |
|---:|---:|---:|---:|
| 8 | 1.127 | 1.206 | +7.0 % |
| 16 | 2.660 | 2.547 | −4.3 % |
| 32 | 5.921 | 5.531 | −6.6 % |
| 64 | 13.134 | 13.225 | +0.7 % |
| 128 | 34.331 | 35.000 | +2.0 % |

El modelo de la teoría explica los cinco puntos con error de a lo sumo 7 %.

---

## 5. V3 · Paralelo sin cruce (DAG)

### 5.1 Problema y tamaño de la entrada

Un flujo es un DAG con \(n\) etapas y \(m_e\) aristas de precedencia. La duración del
proyecto es la longitud del camino más largo, con la duración vigente de cada etapa
(\(t_i\) si no se acelera, \(t_i-d_i\) si se acelera). Se elige un conjunto \(S\) de etapas
a acelerar con \(\sum_{i\in S}c_i\le B\) que minimice esa duración. La entrada ocupa
\(\Theta(n+m_e)\).

### 5.2 Ruta crítica en \(O(n+m_e)\)

Sea \(f[i]\) la longitud del camino más largo que empieza en \(i\):
\[
f[i]=\ell_i+\max_{j\in\mathrm{succ}(i)}f[j],\qquad \max\varnothing=0,
\]
con \(\ell_i\) la duración vigente de \(i\). Se evalúa en orden topológico inverso, de
modo que cada \(f[j]\) está listo antes de usarse. Como las duraciones son no
negativas, todo camino máximo se puede prolongar hacia atrás hasta una fuente, por lo
que la duración del proyecto es \(\max f\) sobre las fuentes.

La ruta crítica **lexicográficamente menor** se reconstruye desde la fuente de menor id
con \(f\) máximo; en cada paso se avanza al sucesor de menor id que conserve la longitud
restante, \(f[j]=f[i]-\ell_i\), y se detiene cuando ese restante es 0.

**Costo.** Evaluar \(f\) recorre cada nodo y cada arista una vez: \(O(n+m_e)\); la
reconstrucción recorre a lo sumo \(n\) nodos y revisa cada lista de sucesores una vez:
\(O(n+m_e)\). El orden topológico (Kahn, \(O(n+m_e)\)) y el orden de los sucesores por id
(\(O(m_e\log m_e)\)) se calculan **una sola vez** al preparar el grafo; después, cada
evaluación cuesta \(O(n+m_e)\), que es lo que usa la heurística en sus iteraciones.

### 5.3 Heurística, exacto y cadena

**Heurística.** Mientras haya una etapa elegible: se recalcula la ruta crítica (la
lexicográficamente menor entre las empatadas); entre sus etapas aún no aceleradas, con
\(d_i>0\) y que quepan en el presupuesto restante, se acelera la de mayor
\(d_i/c_i\); si empatan, la de mayor \(d_i\) y luego la de menor índice (el desempate de
la guía; las etapas de costo 0 van primero). Cada iteración elige una etapa nueva:
a lo sumo \(n\) iteraciones.
\[
T_{\text{heur}}=n\cdot\bigl(O(n+m_e)+O(n\log n)\bigr)=O\bigl(n(n+m_e)+n^2\log n\bigr),
\]
donde \(O(n\log n)\) es ordenar hasta \(n\) elegibles (lo que también deja ordenada la
traza). Si se elige con un mínimo en lugar de ordenar, es \(O(n(n+m_e))\).

**Exacto.** Enumeración de subconjuntos con poda por presupuesto: a lo sumo \(2^n\) hojas,
y cada una evalúa la ruta crítica en \(O(n+m_e)\) y ordena los ids elegidos en
\(O(n\log n)\):
\[
T_{\text{exacto}}=O\bigl(2^n\,(n+m_e+n\log n)\bigr).
\]
Por eso el límite por defecto es 15 etapas (configurable). El desempate entre óptimos
es (duración, costo, ids).

**Sobre una cadena.** La duración es \(\sum_i t_i-\sum_{i\in S}d_i\), la misma función
objetivo que la Mochila 0/1 de la primera entrega, así que el óptimo del DAG es el de
la mochila. En ese caso el exacto no enumera: resuelve la mochila en \(O(nB)\), sin
límite de etapas, y su subconjunto, reducción y duración coinciden con los del comando
`cadena`. En la entrada G3: reducción 55 y duración 446, con
{E02, E03, E04, E06, E08, E12}; tanto el exacto como la heurística llegan a 446.

### 5.4 Dificultad

Una cadena es un caso particular de DAG y su versión de decisión es la Mochila 0/1,
que es NP-completa (Garey y Johnson, 1979). El problema general es, por tanto, al
menos tan difícil; sobre cadenas es pseudopolinomial, \(O(nB)\).

### 5.5 Garantía y contraejemplo

La heurística es un voraz **sin garantía de aproximación**; se entrega con su
contraejemplo.

**Control de la guía, \(B=4\).** Aristas \(A\to B,\ A\to C,\ B\to C,\ C\to D\):

```
      ┌──► B ──┐
A ────┤        ▼
      └──────► C ──► D
```

Instancia del equipo (la guía no publica los datos de las etapas):

| Etapa | \(t\) | \(c\) | \(d\) | \(d/c\) |
|---|---:|---:|---:|---:|
| A | 5 | 4 | 0 | — |
| B | 10 | 1 | 5 | 5.0 |
| C | 20 | 4 | 12 | 3.0 |
| D | 5 | 4 | 0 | — |

La ruta crítica es \(A\to B\to C\to D\) (duración 40). La heurística elige \(B\) (razón
5.0 frente a 3.0), gasta 1 y deja 3, que no alcanza para \(C\) (costo 4): resultado
\(\{B\}\) con duración **35**. El óptimo es \(\{C\}\): pertenece a **todos** los caminos
(\(A\to B\to C\to D\) y \(A\to C\to D\)), cuesta exactamente 4 y da duración **28**. La
razón \(d_i/c_i\) no ve que acelerar una etapa compartida acorta todas las rutas.

**Datos del monitor, `variante_3.json` (\(B=20\)).** E01 abre tres ramas que se juntan en
E10; ninguna arista pasa de una rama a otra.

```
        ┌─ E02 ─ E03 ─ E04 ─┐   rama de 41
E01 ────┼─ E05 ─ E06 ─ E07 ─┼──► E10   rama de 37
        └─ E08 ─ E09 ───────┘   rama de 21
```

Duración base 69 (10 + 41 + 18). El óptimo, {E01, E02, E07, E10} con costo 19, deja
las dos ramas largas en 33 cada una y reduce también E01 y E10, que son comunes:
duración **48**. La heurística acelera E02, luego E07, E03 y E06:

| Paso | Ruta crítica | Duración antes | Elegida | Costo acum. | Duración después |
|---:|---|---:|---|---:|---:|
| 1 | E01-E02-E03-E04-E10 | 69 | E02 | 5 | 65 |
| 2 | E01-E05-E06-E07-E10 | 65 | E07 | 7 | 61 |
| 3 | E01-E02-E03-E04-E10 | 61 | E03 | 10 | 61 |
| 4 | E01-E05-E06-E07-E10 | 61 | E06 | 17 | 57 |

Resultado: duración **57**, 9 unidades por encima del óptimo. Mientras dos ramas están
casi empatadas, acelerar una sola no baja la duración total (paso 3), y la heurística
agota el presupuesto en etapas de buena razón que no son las compartidas.

### 5.6 Medición

Ruta crítica con el grafo ya preparado (\(m_e\approx 4n/3\)), 6 tamaños:

| \(n\) | \(m_e\) | Mediana (ms) |
|---:|---:|---:|
| 256 | 340 | 0.39 |
| 512 | 681 | 0.79 |
| 1024 | 1364 | 1.56 |
| 2048 | 2729 | 3.40 |
| 4096 | 5460 | 6.21 |
| 8192 | 10921 | 12.28 |

Cada duplicación de \(n\) multiplica el tiempo por 1.8 a 2.2: exponente 1.00 frente a 1,
es decir, lineal en \(n+m_e\).

Heurística (6 tamaños, \(m_e\approx 4n/3\), modelo \(n(n+m_e)\)) y exacto por
enumeración (6 tamaños):

| \(n\) | Heurística (ms) | \(n\) | Exacto (ms) |
|---:|---:|---:|---:|
| 8 | 1.15 | 4 | 0.42 |
| 16 | 3.26 | 6 | 1.11 |
| 32 | 13.85 | 8 | 3.97 |
| 64 | 47.53 | 10 | 19.52 |
| 128 | 143.01 | 12 | 99.94 |
| 256 | 702.86 | 14 | 433.30 |

Exponente de la heurística 1.84 frente a 2; el exacto crece por un factor 2.00 por
cada etapa añadida frente a 2 teórico. En cadena (mochila, \(B=3n\), 7 tamaños, de 16
a 1024) el exponente es 1.89 frente a 2; entre los dos tamaños mayores, 2.09.

---

## 6. Casos de control y evidencia

### 6.1 Resumen

`python controles_segunda_entrega.py` ejecuta, sin editar la lógica del paquete,
seis controles y guarda resultado, tiempo (mediana de 5 repeticiones) y traza en
`salidas/segunda_entrega/`. Termina con código 1 si algún total, subconjunto o
duración difiere de lo esperado. Todos cumplen.

| Control | Esperado | Obtenido |
|---|---|---|
| V1, entrada G3 | óptimo 24, voraz 26 | 24 y 26 |
| V2, entrada G3, \(B=100\) | \(C^*=24\), \(C_v=26\), pérdida 2 | 24, 26, 2 (58 frente a 56) |
| V3, control \(B=4\) | heurística \(\{B\}\), 35; óptimo \(\{C\}\), 28 | \(\{B\}\), 35; \(\{C\}\), 28 |
| V3, sobre cadena | coincide con la mochila | subconjunto, reducción 55 y duración 446 idénticos |
| Monitor V1, V2 y V3 | igual al oráculo de fuerza bruta | V1: 13; V2: 7, 31 y pérdida 4; V3: 48 |

### 6.2 Entrada G3 de 20 etapas

Voraz ponderado: costo 26 frente al óptimo 24 (traza en 3.5). Un solo \(B=100\):
cobertura mínima 24 (E01:parcial, E18, E19, E20) con reducción 58 y duración 443;
cobertura voraz 26 con reducción 56 y duración 445.

### 6.3 Datos del monitor

Los tres archivos se ejecutan con los comandos de la sección 10 y se contrastan con
un oráculo que **no importa el paquete**: fuerza bruta sobre los \(2^{10}\)
subconjuntos de etapas para V1 y V3, y una mochila independiente para V2. Del voraz
se repite la traza y se comprueba que cada paso elija una candidata de razón mínima.

### 6.4 Pruebas automatizadas

`python -m pytest -q`: 292 pruebas, 265 de ellas en `tests/test_stage4.py`
(oráculos independientes de rutas máximas, del óptimo conjunto, del voraz de libro,
de los datos del monitor y de los errores de entrada sin traceback).

### 6.5 Instancia del control de V3

La guía da el grafo, \(B=4\) y los dos resultados, pero no los tiempos ni los costos.
Los de `casos_control/paralelo_sin_cruce_B4.json` son una elección del equipo; el
archivo y el control lo declaran en el campo `_nota` y en `origen_instancia`. Los
resultados salen del código sin ajustar el desempate. Cambiar las etapas del archivo
basta para verificar otros datos: `python controles_segunda_entrega.py` vuelve a
comprobar \(\{B\}\), 35 y \(\{C\}\), 28.

---

## 7. Resultados sobre los datos del monitor

### 7.1 V1 · `variante_1.json`

\(n=10\), \(r=8\), \(d=3\), \(H(3)=1.833\). Óptimo: **13** con E01, E05 y E06 (3 variantes).
Voraz: **14** con E03, E01, E05 y E09 (traza en 3.5). Razón 1.077. La garantía
aplica (una variante por etapa). Tiempo de la corrida de control guardada: 0.4 ms.

### 7.2 V2 · `variante_2.json`

\(n=10\), \(r=6\), \(B=30\). Cobertura mínima 7 (E01, E02); voraz 10 (E03, E01, E02), razón
1.43. Reducción 31 con cobertura exacta y 27 con la voraz; **pérdida 4**; duración 89
y 93. Se leen las posiciones 23 y 20 de la última fila de la DP. Tiempo: 0.3 ms.

### 7.3 V3 · `variante_3.json`

\(n=10\), \(m_e=11\), \(B=20\). Duración base 69. Óptimo {E01, E02, E07, E10}, costo 19,
duración **48**; heurística {E02, E03, E06, E07}, costo 17, duración **57** (traza
en 5.5). Tiempo: heurística 0.2 ms, exacto 2.1 ms.

---

## 8. Validación experimental

### 8.1 Protocolo

`python medir_complejidad.py` mide cada pieza nueva en al menos cinco tamaños,
con semilla `20261206` (en una máquina Windows 11 con Python 3.15). Cada punto es la
**mediana** de al menos 5 muestras de `time.perf_counter`, con el recolector de basura
desactivado durante la medición. Si una llamada dura menos de 50 ms se toman más
muestras (hasta 301), siempre de una sola llamada, para que la mediana no dependa de
picos del planificador. Contra la teoría se ajusta una constante en escala
logarítmica; en V2, dos constantes por mínimos cuadrados relativos. Las curvas teóricas
están superpuestas en `segunda_entrega_tiempos.png`.

### 8.2 Exponentes medidos frente a teóricos

El exponente es la pendiente log-log. Se reporta el de la corrida guardada, el rango
de tres corridas completas y la mediana de las pendientes entre tamaños consecutivos
(no se deja engañar por un cambio de régimen de memoria):

| Pieza | Modelo | Teórico | Global (guardada) | Rango, 3 corridas | Mediana local (rango) |
|---|---|---:|---:|---:|---:|
| V1 voraz con traza, \(r=6\) | \(\min(g,r)(m+g)r\) | 1 | 0.93 | 0.93–0.97 | 0.95 (0.95–0.97) |
| V3 ruta crítica | \(n+m_e\) | 1 | 1.00 | 1.00–1.04 | 0.98 (0.98–1.05) |
| V3 heurística | \(n(n+m_e)\) | 2 | 1.84 | 1.84–1.94 | 1.78 (1.78–1.97) |
| V3 exacto en cadena (mochila) | \(nB\), \(B=3n\) | 2 | 1.89 | 1.86–1.89 | 1.90 (1.75–1.91) |
| Mochila de la primera entrega | \(nB\), \(B=3n\) | 2 | 2.03 | 1.98–2.11 | 2.03 (2.03–2.09) |
| Voraz de libro, \(n\) crece (\(r=128\)) | \(nr^2\) | 1 | 1.51 | 1.36–1.51 | 0.98 (0.98–1.38) |
| Voraz de libro, \(n=r/2\) | \(nr^2\) | 3 | 2.64 | 2.64–2.73 | 2.64 (2.64–2.72) |

V2 y el exacto en DAG no tienen un exponente único: V2 se ajusta con dos términos
(sección 4.6) y el exacto crece \(2.00\times\) por etapa. Los tiempos absolutos son los de
una máquina concreta y varían entre corridas (hasta 4–5 veces según la carga del
equipo); lo que se contrasta es la forma del crecimiento.

### 8.3 Lectura de las desviaciones

- **Voraz de libro, \(n\) crece.** Pasa de 4.3 ms a 30 ms entre \(n=128\) y \(n=256\) y
  después vuelve a crecer linealmente (63 ms y 118 ms para 512 y 1024): es un salto de régimen de memoria (el conjunto
  de trabajo deja de caber en caché), no un cambio de complejidad. La mediana de
  pendientes locales, 0.98, recupera el 1 teórico.
- **Voraz con máscaras de bits** (el entregado). Con \(r\) fijo la pendiente global es
  1.1–1.3 y la mediana local 0.91 (el mismo salto de memoria de la viñeta anterior). Con
  \(n=r/2\) la pendiente es 1.96, bien por debajo del 3 de \(r^3\), porque cada operación
  sobre \(r\) bits cuesta \(\lceil r/w\rceil\) palabras y no \(r\). Para medir el análisis
  teórico se mide también el voraz de libro sobre conjuntos explícitos
  (`voraz_cobertura_referencia`), exactamente \(\Theta(nr^2)\) en el peor caso.
- **Heurística DAG, 1.84.** El modelo \(n(n+m_e)\) es el término dominante; el
  término \(n^2\log n\) añade algo más de pendiente en los tamaños mayores, y los costos
  fijos de los tamaños pequeños la bajan. Cada duplicación de \(n\) multiplica el
  tiempo por 2.8 a 4.9: crecimiento cuadrático.

---

## 9. Verificación independiente

Además de las pruebas del paquete, cada resultado se contrastó con código que no
importa `subproyecto3`:

- **V1:** fuerza bruta sobre los \(2^{10}\) subconjuntos de etapas (óptimo 13) y
  exploración de todas las ramas de desempate del voraz (costos {13, 14, 16, 17}).
- **V2:** cobertura mínima por fuerza bruta (7), mochila independiente (última fila
  idéntica) y comprobación de \(F[B-C^*]\) y \(F[B-C_v]\).
- **V3:** duración base por recorrido recursivo del DAG (69), óptimo por enumeración
  de \(2^{10}\) subconjuntos (48, costo 19) y recálculo de la duración del subconjunto
  heurístico (57).

---

## 10. Comandos para reproducir

```powershell
py -3 -m pip install -r requirements.txt
py -3 -m pytest -q

# V1 · auditoría ponderada con traza
py -3 -m subproyecto3 cobertura entrada_G3_mochila_20_nodos_ejemplo.json --ponderado --salida salidas
py -3 -m subproyecto3 cobertura data-segunda-entrega/g3/variante_1.json --ponderado --salida salidas

# V2 · un solo presupuesto B
py -3 -m subproyecto3 presupuesto-unico entrada_G3_mochila_20_nodos_ejemplo.json --salida salidas
py -3 -m subproyecto3 presupuesto-unico data-segunda-entrega/g3/variante_2.json --salida salidas

# V3 · paralelo sin cruce
py -3 -m subproyecto3 dag casos_control/paralelo_sin_cruce_B4.json --metodo comparar --salida salidas
py -3 -m subproyecto3 dag data-segunda-entrega/g3/variante_3.json --metodo comparar --salida salidas
py -3 -m subproyecto3 dag entrada_G3_mochila_20_nodos_ejemplo.json --metodo comparar   # cadena = mochila

# Informe HTML de cada archivo del monitor
py -3 -m subproyecto3 generar-informe data-segunda-entrega/g3/variante_1.json --salida salidas/informes_monitor/variante_1
py -3 -m subproyecto3 generar-informe data-segunda-entrega/g3/variante_2.json --salida salidas/informes_monitor/variante_2
py -3 -m subproyecto3 generar-informe data-segunda-entrega/g3/variante_3.json --salida salidas/informes_monitor/variante_3

# Todos los controles y la evidencia
py -3 controles_segunda_entrega.py

# Mediciones contra T(n) (CSV, JSON y gráficas en salidas/validacion_experimental/)
py -3 medir_complejidad.py
```

---

## 11. Limitaciones

1. **\(H(d)\) con exclusividad.** En la entrada G3 de 20 etapas hay variantes
   exclusivas por etapa y la garantía de Chvátal no se transfiere; \(H(d)\) se reporta
   como comparación empírica.
2. **Desempate de V1.** La guía no lo fija; el costo del voraz en `variante_1.json`
   depende de él (13, 14, 16 o 17; la implementación da 14). Debe declararse al
   usar o comparar este resultado.
3. **Heurística de V3 sin garantía.** Pierde 7 unidades en el control \(B=4\) y 9 en
   `variante_3.json`. Es el comportamiento que pide la guía.
4. **Exacto en DAG exponencial.** Limitado por defecto a 15 etapas (`--max-etapas`);
   sobre cadenas no tiene límite.
5. **V2 fija primero la cobertura mínima.** Es el procedimiento de la guía; el óptimo
   conjunto de la Etapa 3 puede diferir. Si el voraz no cabe en \(B\), la pérdida
   reportada es la reducción completa y debe leerse junto con `voraz_factible`.
6. **Control \(B=4\).** Instancia construida por el equipo a partir del grafo y los
   resultados de la guía.
7. **Tiempos.** Dependen de la máquina y varían entre corridas; se contrasta la forma
   del crecimiento, con rangos de tres corridas.
8. **Variante de tres integrantes.** No aplica a este grupo y no se entrega.

---

## 12. Referencias

- Chvátal, V. (1979). “A greedy heuristic for the set-covering problem”.
  *Mathematics of Operations Research*, 4(3), 233–235.
- Johnson, D. S. (1974). “Approximation algorithms for combinatorial problems”.
  *Journal of Computer and System Sciences*, 9(3), 256–278.
- Cormen, T. H., Leiserson, C. E., Rivest, R. L. y Stein, C. (2009). *Introduction to
  Algorithms* (3.ª ed.). MIT Press. Ordenamiento topológico (§22.4), caminos más cortos
  en DAG (§24.2; el camino más largo se obtiene con pesos negados) y Set Cover voraz
  (§35.3).
- Garey, M. R. y Johnson, D. S. (1979). *Computers and Intractability: A Guide to the
  Theory of NP-Completeness*. W. H. Freeman.
- Karp, R. M. (1972). “Reducibility among combinatorial problems”. En *Complexity of
  Computer Computations*, 85–103.
