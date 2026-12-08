# CERAS Quote Tool

Cotizador para CERAS, repostería y servicio de catering. Calcula el precio de cada producto según el costo actual de sus insumos, y arma cotizaciones numeradas que escalan por cantidad de personas o de producto.

- **App en vivo:** https://claude.ai/artifact/Sbhj8Am4jvMQGvu31zSzSA (privada; se comparte desde el menú **Share** de claude.ai)
- **Idioma y moneda:** español, RD$
- **Usuarios:** la dueña o el dueño y su personal. Cada persona del personal se invita como **Contributor** (lee y edita los datos). Viewer y Commenter no ven los datos.

## Cómo está hecha

- Una sola página: `index.html` (HTML, CSS y JavaScript, sin dependencias ni paso de compilación).
- Se publica como un *artifact* de claude.ai. Los datos viven en la base de datos del artifact, no en el código, así que publicar una versión nueva no borra nada.
- Navegación por `#hash`: `#inicio`, `#cotizaciones`, `#nueva-cotizacion`, `#productos`, `#nuevo-producto` (abre Productos con el formulario en blanco), `#insumos`.

## Precios de Supermercados Nacional

- `scripts/nacional_catalogo.py` descarga unos 1,500 productos de las secciones que usa una repostería (repostería, azúcares, aceites, lácteos y huevos, frutas y vegetales, especias, chocolates, frutos secos, desechables y empaques) y escribe `catalogo.json`: código (SKU), nombre, precio, precio regular si está en oferta, presentación leída del nombre y enlace.
- Usa la API de catálogo de la tienda (`POST /graphql`), con pausas entre pedidos. Tarda cerca de 1.5 minutos.
- `catalogo.json` se publica junto con la página. La página no puede conectarse a otros sitios, así que siempre usa el último catálogo publicado.
- En **Insumos**, cada insumo se enlaza a un producto de Nacional (buscador dentro del formulario). El botón **Actualizar precios** pone en todos los insumos enlazados el precio y la presentación del catálogo más reciente.
- Para refrescar el catálogo: botón **Actualizar catálogo** en Insumos (solo dueña/dueño y Editores). Le envía un comentario a Claude, que corre el script, publica `catalogo.json` y responde en el comentario. La barra muestra la fecha de la última actualización y si hay un pedido en curso. También se puede pedir en una sesión de Claude Code abierta sobre este repositorio.
- Aviso: los términos de uso de Nacional prohíben usar su contenido con fines comerciales sin un acuerdo por escrito. La dueña o el dueño decidió usarlo como herramienta interna.

## Modelo de datos

| Colección | Qué guarda | Campos |
|---|---|---|
| `insumos` | Lo que se compra | `name`, `cat`, `qty` (tamaño de la presentación), `unit`, `price` (RD$ por presentación), `brand`, `updatedAt`, `prevPrice`, `updatedBy`, `nac` (enlace a Nacional: `s` SKU, `n` nombre, `u` ruta) |
| `productos` | Producto final, lo que rinde una tanda y su receta | `name`, `cat`, `yield` (`n` unidades, `nombre` de la unidad, `lb` peso total, `pax` porciones), `lines` (lista de `{insumo, qty, unit}`), `notes`, `updatedAt`, `updatedBy` |
| `cotizaciones` | Cotización y sus productos | `num` (COT-0001…), `client` (`name`, `phone`), `eventDate` (AAAA-MM-DD), `status` (Borrador, Enviada, Aceptada, Cancelada), `notes`, `lines` (lista de `{producto, qty, mode, pname, cost}`; `mode` = `tanda`, `u` unidades, `lb`, `pax` personas), `frozenAt`, `compras` (insumos marcados en la lista del súper), `createdAt`, `updatedAt`, `updatedBy` |
| `config/catalogo` | Último pedido de actualización del catálogo | `at`, `by` |

**Cotizaciones.** Cada línea se convierte en tandas: 30 personas de un bizcocho que rinde 12 = 2.5 tandas. Mientras está en Borrador usa los precios de hoy; al marcarla Enviada o Aceptada guarda el costo de cada línea (`cost`) y la fecha (`frozenAt`), para que no cambie sola. "Recalcular con precios de hoy" la actualiza.

**Lista del súper.** Suma cada insumo de todas las recetas de la cotización (ya escaladas), lo muestra en la unidad en que se compra y calcula los paquetes completos a comprar (siempre hacia arriba) y su costo. Se puede marcar lo comprado y copiar la lista como texto.

El precio de cada insumo vive en un solo lugar: si sube la harina, se recalculan todos los productos que la usan.

**Unidades.** Cada unidad se convierte a una base: gramos (peso), mililitros (volumen) o unidades (conteo). Por ejemplo `lb` = 453.592 g, `taza` = 236.588 ml, `cda` = 14.787 ml, `cdta` = 4.929 ml, `cartón` = 30 unidades.

**Equivalencias.** Si la receta usa tazas o unidades y el insumo se compra por peso (o al revés), el insumo necesita `gTaza` (cuánto pesa 1 taza, en gramos) o `gUnidad` (cuánto pesa 1 unidad). La receta las pide en línea y sugiere valores típicos (harina 125 g/taza, azúcar 200, huevo 50 g, etc.).

**Costos de un producto.** Se calculan en vivo con los precios actuales de los insumos (no se guardan), así que si sube un insumo, sube el producto. Se muestran por tanda, por unidad, por libra y por persona. Las líneas sin precio o sin equivalencia se marcan y no se cuentan.

## Plan por pasos

1. **Insumos:** lista con precio, presentación y costo por unidad. ✅ Hecho
   - Enlace con Supermercados Nacional y botón **Actualizar precios**. ✅ Hecho
   - En las cotizaciones (paso 3) se usará el precio del último catálogo al elegir un producto.
2. **Agregar producto:** receta con sus insumos y rendimiento; costo por lb, por persona y por unidad. ✅ Hecho
3. **Cotizaciones:** cotización numerada con productos y cantidades, totales, lista de guardadas. ✅ Hecho
4. **Lista del súper:** total de cada insumo que lleva una cotización y su costo. ✅ Hecho
5. **Más adelante:** mano de obra (monto fijo por producto o cantidad), gastos generales (gas, combustible, electricidad, empaques), imprimir o compartir cotizaciones, datos del cliente, descuentos.

## Decisiones tomadas

- **Precio de venta:** insumos + mano de obra (monto fijo según producto o cantidad) + gastos generales. Por ahora solo se calcula el costo de insumos.
- **Precios del supermercado:** vienen de Supermercados Nacional (catálogo publicado con la página). supermercadosrd.com no sirve: bloquea el acceso automático con la protección contra bots de Cloudflare. También se puede escribir un precio a mano.
- **Datos de ejemplo:** se cargaron 17 insumos comunes sin precio; los tamaños de presentación son aproximados y hay que revisarlos.
