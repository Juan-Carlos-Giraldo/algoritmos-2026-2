# Subproyecto 3: aceleración de flujo y cobertura de riesgos

## Contexto y entrada de referencia

El formato principal del proyecto es G3 y está ejemplificado por
`entrada_G3_mochila_20_nodos_ejemplo.json`. La instancia contiene:

- 20 etapas identificadas `E01`–`E20`;
- 19 aristas en `flujo`, que enlazan consecutivamente las etapas y forman una
  cadena;
- `presupuesto_aceleracion_B = 72`;
- `presupuesto_conjunto_aceleracion_y_auditoria = 100`;
- 12 categorías de riesgo, identificadas `R01`–`R12`, con nombre e importancia;
- por etapa, una duración normal, un costo y una reducción de tiempo al
  acelerar, además de cobertura completa de riesgos y opciones de auditoría.

La entrada declara dos presupuestos con propósitos distintos. La Etapa 1 usa
solo el presupuesto de aceleración (72). El presupuesto conjunto (100) se
reserva para la integración de aceleración y auditoría en la Etapa 3.

El cargador normaliza `duracion_normal` a `tiempo_ejecucion` y deriva
`duracion_acelerada = duracion_normal - reduccion_tiempo_si_acelera`. Los
riesgos y variantes se conservan en el modelo; las variantes se exponen además
como candidatas de cobertura con ID `etapa:variante`.

El cargador mantiene compatibilidad con la entrada plana anterior, pero G3 es el
esquema de referencia. Para el comando `cadena`, `flujo` debe ser exactamente
la cadena lineal en el orden de `etapas`. Los DAG con ramificaciones se reservan
para la variante V3.

## Parte I: aceleración de la cadena bajo presupuesto

Cada etapa \(i\) tiene:

- \(t_i\): duración normal;
- \(c_i\): costo de aceleración;
- \(d_i\): reducción al acelerar;
- \(t_i^a = t_i-d_i\): duración acelerada.

La aceleración es binaria: cada etapa se acelera o no se acelera. El objetivo es
maximizar la reducción total con costo a lo sumo
\(B_{\text{acc}}=\texttt{presupuesto\_aceleracion\_B}\):

\[
\max \sum_{i \in S} d_i
\quad\text{sujeto a}\quad
\sum_{i \in S} c_i \le B_{\text{acc}}.
\]

Como el flujo de referencia es una cadena, la duración final es
\(\sum_i t_i-\sum_{i\in S}d_i\).

### Reducción desde Mochila 0/1

Para una instancia de Mochila 0/1 con objetos \((w_i,v_i)\), capacidad \(W\) y
umbral de valor \(V\), se crea una etapa por objeto con:

- \(c_i=w_i\);
- \(d_i=v_i\);
- \(t_i=v_i\);
- \(B_{\text{acc}}=W\).

Así, una solución con valor al menos \(V\) existe si y solo si se pueden
acelerar etapas con reducción total al menos \(V\) y costo total a lo sumo
\(B_{\text{acc}}\). Esto establece la reducción en la dirección Mochila 0/1 →
aceleración.

### Programación dinámica

Sea \(DP[i][b]\) la reducción máxima con las primeras \(i\) etapas y presupuesto
de aceleración a lo sumo \(b\). La fila cero vale cero. Para la etapa \(i\):

\[
DP[i][b] =
\begin{cases}
DP[i-1][b], & c_i>b,\\
\max(DP[i-1][b],DP[i-1][b-c_i]+d_i), & c_i\le b.
\end{cases}
\]

La tabla tiene \((n+1)(B_{\text{acc}}+1)\) celdas; el tiempo y memoria con tabla
completa son \(O(nB_{\text{acc}})\), y la reconstrucción recorre las filas hacia
atrás en \(O(n)\). La DP es pseudo-polinomial: depende del valor de
\(B_{\text{acc}}\), no de su longitud binaria. Esto es compatible con la
NP-dificultad débil de Mochila.

## Parte II: cobertura de riesgos de auditoría

El universo es `categorias_riesgo[].id`. Cada etapa tiene
`riesgos_cubiertos_auditoria_completa` y una lista `variaciones_auditoria`; cada
variante contiene un costo y los riesgos que cubre. La variante `completa` debe
coincidir con la cobertura completa declarada. Las demás opciones no pueden
cubrir riesgos fuera de esa cobertura.

La unión de las coberturas completas debe abarcar todas las categorías de
riesgo. Una etapa puede ofrecer opción parcial, completa o solo completa. Como
las opciones pertenecen a una etapa, una solución de auditoría no debe escoger
dos variantes incompatibles de la misma etapa, a menos que una extensión del
modelo defina esa posibilidad explícitamente.

El objetivo de cobertura no ponderada es seleccionar el menor número de
candidatas que cubra todos los riesgos. En la variante ponderada se minimiza la
suma de costos de auditoría.

### Reducción desde Cobertura de Vértices

Para una instancia de Cobertura de Vértices, cada arista se representa como una
categoría de riesgo y cada vértice como una candidata que cubre sus aristas
incidentes. Hay una cobertura de vértices de tamaño a lo sumo \(k\) si y solo
si existe una selección de a lo sumo \(k\) candidatas que cubre todos los
riesgos. Esta es la construcción estándar asociada a la Proposición 4.3.1 y
Karp (1972).

### Algoritmo voraz y cota

El voraz no ponderado selecciona en cada iteración la candidata que cubre más
riesgos aún no cubiertos. Si \(d\) es el máximo número de riesgos cubiertos por
una candidata, la cota de aproximación es el número armónico
\(H(d)=\sum_{j=1}^{d}1/j\), conforme al análisis de Set Cover de Johnson (1974)
y Chvátal (1979). En el modelo estándar de revisión de candidatas por riesgo,
su costo se analiza como \(O(\min(n,r)\,n\,r)\).

En cobertura ponderada se escoge la menor razón entre costo y cantidad de
riesgos nuevos cubiertos. El algoritmo exacto de fuerza bruta sirve como
referencia para instancias pequeñas; las cotas se verifican experimentalmente
contra ese óptimo.

## Caso conjunto y presupuesto compartido

La Etapa 3 usa
\(B_{\text{conjunto}}=\texttt{presupuesto\_conjunto\_aceleracion\_y\_auditoria}\).
La cobertura de riesgos es obligatoria y el presupuesto restante puede
destinarse a aceleración.

La formulación exacta debe respetar las alternativas de auditoría por etapa,
cubrir cada riesgo y limitar el costo combinado al presupuesto conjunto. Una
vez fijada una selección de auditoría de costo \(a\), la DP de aceleración usa
un máximo de \(B_{\text{conjunto}}-a\), sujeto a los costos y la factibilidad.
El uso de cobertura voraz será heurístico y se comparará contra búsqueda exacta
en instancias pequeñas.

## Variante V3: flujo DAG general

La instancia G3 de referencia es lineal; un flujo con ramificaciones requiere
la variante DAG. Para un DAG de \(n\) etapas y \(m\) aristas, la duración de la
ruta más larga se obtiene en orden topológico en \(O(n+m)\). La selección de
aceleraciones cambia qué camino es crítico, por lo que la DP de Mochila de la
Parte I no resuelve directamente esa variante.

- Enumeración exacta de subconjuntos: \(O(2^n(n+m))\).
- Heurística: recalcular la ruta crítica y acelerar una etapa elegible de esa
  ruta según su razón reducción/costo.
- Comparar ambos métodos y documentar una instancia donde la heurística no es
  óptima.

El compromiso discreto tiempo-costo con precedencias generales es fuertemente
NP-difícil; la DP pseudo-polinomial de la cadena no elimina esa dificultad.
La atribución teórica indicada en el planteamiento es De et al. (1997).

## Etapas del proyecto

### Etapa 1: aceleración de la cadena

- Cargar G3 y validar sus parámetros, etapas, riesgos y flujo lineal.
- Resolver la mochila 0/1 usando exclusivamente `presupuesto_aceleracion_B`.
- Reconstruir aceleraciones, duración final y tabla DP.
- Comparar con fuerza bruta en instancias pequeñas.

### Etapa 2: cobertura de auditoría

- Usar riesgos y variantes de auditoría G3 como candidatas de cobertura.
- Validar factibilidad, respetar la exclusividad de variantes por etapa y
  comparar voraces contra el óptimo en instancias pequeñas.
- Documentar las reducciones y cotas teóricas.

### Etapa 3: presupuesto conjunto y DAG

- Combinar la cobertura con aceleración bajo el presupuesto conjunto.
- Comparar método exacto, voraz y mejoras heurísticas.
- Implementar el DAG general y comparar enumeración exacta con heurística.
- Reportar calidad y tiempo de ejecución.

## Referencias teóricas indicadas por el proyecto

- Karp (1972): reducciones clásicas de NP-completitud y Cobertura de Vértices.
- Johnson (1974) y Chvátal (1979): análisis del algoritmo voraz de Set Cover.
- De et al. (1997): complejidad del problema discreto tiempo-costo con
  precedencias generales.

Toda afirmación de complejidad o aproximación debe mantenerse asociada al
modelo y las hipótesis correspondientes; los resultados empíricos en una
instancia G3 no sustituyen una demostración teórica.
