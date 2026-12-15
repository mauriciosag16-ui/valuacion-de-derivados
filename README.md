# Valuación de Derivados

Aplicación en Python y Streamlit para presentar un ejercicio de valuación y riesgo de mercado. Puedes modificar el contrato y los datos de mercado, revisar sensibilidades y descargar resultados en CSV. Los cinco instrumentos abren con un caso sintético precargado.

La interfaz usa comas para los miles y un punto decimal, por ejemplo, **51,157.71 USD**. Los campos de importe admiten entradas con o sin comas de miles. Los CSV usan números sin separadores de miles para facilitar su importación.

## Cómo abrirla

En Windows, descomprime el ZIP completo y abre `Abrir_calculadora.cmd`. Si tienes Anaconda y las dependencias instaladas, el script usa ese entorno. Si creaste un entorno local `.venv`, el script lo usa primero. Mantén abierta la consola mientras usas la app.

Para instalar las dependencias en otro equipo, abre una terminal en la carpeta del proyecto con Python 3.11 o posterior.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Si el comando `python` abre Microsoft Store y ya tienes Anaconda, ejecuta la instalación desde **Anaconda Prompt**. Una vez instaladas las dependencias, la app funciona localmente sin conexión. Detén el servidor con **Ctrl+C**.

## Monte Carlo, árboles y XVA

Elige **Opción USD/MXN** u **Opción sobre futuro WTI** y abre **Monte Carlo, árboles y XVA**.

- **Monte Carlo** estima el VP con pagos terminales simulados bajo la medida de valuación. Muestra trayectorias, convergencia, error estándar e intervalo de confianza aproximado. La semilla permite repetir una prueba.
- **Árbol binomial** aplica Cox–Ross–Rubinstein sobre el forward. Compara con el precio analítico y dibuja los seis niveles iniciales del árbol usado. Pasa el cursor por un nodo para ver su precio, valor y probabilidad.
- **Árbol con XVA** estima la exposición esperada desde los valores limpios por nodo y aplica CVA y DVA con primer default. Cambia entre larga y corta para ver cómo cambia el lado de crédito relevante. Bajo los supuestos de la demo, una opción larga con prima liquidada tiene DVA cero; una corta tiene CVA cero.

En cada método, abre el panel de fórmulas debajo de los gráficos. El ajuste bilateral supone intensidades constantes, ausencia de colateral e independencia entre el default de las partes y el mercado. El ejercicio cubre CVA y DVA.

`metodos.py` contiene los cálculos numéricos y `panel_metodos.py` sus controles, gráficas y notas. NumPy se instala junto con las demás dependencias del proyecto. Si ya tienes la primera versión, ejecuta esta desde su propia carpeta.

## Instrumentos y convenciones

| Instrumento | Modelo y entradas | Resultado |
| --- | --- | --- |
| Forward USD/MXN | Paridad cubierta con spot y tasas cero de MXN y USD | Forward teórico y valor presente firmado en MXN |
| Opción USD/MXN | Call o put europea por Garman–Kohlhagen | Prima unitaria, valor firmado, delta, gamma y cambios por tasa y volatilidad |
| Forward WTI | Precio forward del vencimiento ingresado y descuento en USD | Valor presente firmado, sensibilidad al forward y a la tasa |
| Opción sobre futuro WTI | Call o put europea con prima descontada por Black–76 | Prima unitaria, valor firmado y sensibilidades al futuro, tasa y volatilidad |
| Swap de tasas MXN | Fijo contra flotante con una curva cero editable de proyección y descuento | Valor por pata, tasa par, DV01 firmado y flujos por cupón |

Para forwards y opciones el tiempo se calcula en ACT/365F. Las tasas cero se expresan con capitalización continua. Para el swap, los períodos son regulares, con fracciones de cupón de meses/12. El DV01 firmado es la diferencia de valor al subir toda la curva 1 pb, incluida la proyección de cupones. El gráfico de escenarios muestra el cambio de valor contra el caso base mediante revaluación completa.

El modelo usa datos sintéticos, opciones europeas con volatilidad constante y curvas ingresadas manualmente. Una extensión para una mesa real requeriría especificaciones del contrato, curvas calibradas, calendarios de pago, fixings y convenciones de colateral. Las referencias WTI son ilustrativas y se ingresan por barril.

## Demo de entrevista

1. Abre **Forward USD/MXN**. Usa el caso de una empresa que debe pagar USD 1 millón en 182 días. La posición larga representa la compra de dólares a un tipo pactado. Cambia el precio pactado al forward teórico para ver el valor presente aproximarse a cero. Cambia el spot y muestra el efecto sobre el contrato.
2. Abre **Opción sobre futuro WTI** y elige **Put**. Describe el caso de un productor que busca un piso de precio. Reduce simultáneamente el futuro y aumenta la volatilidad en **Escenarios** para mostrar cómo cambia la protección. El gráfico muestra el cambio de VP de la opción sola.
3. Abre **Swap de tasas MXN** con **Pago fijo**. Compara la tasa fija con la tasa par, revisa los dos valores por pata y muestra el cambio de VP al subir la curva 100 pb en el gráfico. Descarga los flujos que sustentan el resultado.

El motor está en `valuacion.py`, separado de los controles y gráficos de `app.py`. La pestaña **Metodología** muestra las ecuaciones y las variables con sus unidades para cada instrumento. El **tipo de cambio forward teórico** es el tipo de cambio al vencimiento implícito en el spot y las tasas cero de MXN y USD, calculado por paridad cubierta.

## Referencias

- [CME Group — Covered Interest Parity](https://www.cmegroup.com/articles/whitepapers/covered-interest-parity-implied-forward-foreign-exchange-swaps-cross-currency-basis-and-cme-estr-futures.html)
- [Deutsche Bundesbank — Garman–Kohlhagen](https://www.bundesbank.de/resource/blob/706052/e26f19b2a67f532cf1ae2cb0bbe4b7d3/472B63F073F071307366337C94F8C870/2001-10-monthly-report-data.pdf#page=44)
- [Fischer Black — The pricing of commodity contracts](https://doi.org/10.1016/0304-405X(76)90024-6)
- [ACI Financial Markets Association — Swap Pricing](https://acifma.com/sites/default/files/inline-files/ACI%20Formulae%20Sheet%20December%202025_Final.pdf#page=13)
