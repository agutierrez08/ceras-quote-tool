# CERAS Quote Tool

Cotizador para CERAS, repostería y servicio de catering. Calcula el precio de cada producto según el costo actual de sus insumos, y arma cotizaciones numeradas que escalan por cantidad de personas o de producto.

- **App en vivo:** https://claude.ai/artifact/Sbhj8Am4jvMQGvu31zSzSA (privada; se comparte desde el menú **Share** de claude.ai)
- **Idioma y moneda:** español, RD$
- **Usuarios:** la dueña o el dueño y su personal. Cada persona del personal se invita como **Contributor** (lee y edita los datos). Viewer y Commenter no ven los datos.

## Cómo está hecha

- Una sola página: `index.html` (HTML, CSS y JavaScript, sin dependencias ni paso de compilación).
- Se publica como un *artifact* de claude.ai. Los datos viven en la base de datos del artifact, no en el código, así que publicar una versión nueva no borra nada.
- Navegación por `#hash`: `#inicio`, `#insumos` (más vistas en los próximos pasos).

## Modelo de datos

| Colección | Qué guarda | Campos |
|---|---|---|
| `insumos` | Lo que se compra | `name`, `cat`, `qty` (tamaño de la presentación), `unit`, `price` (RD$ por presentación), `brand`, `updatedAt`, `prevPrice`, `updatedBy` |
| `productos` *(paso 2)* | Producto final y lo que rinde una tanda | nombre, rendimiento (unidades, libras, personas) |
| líneas de receta *(paso 2)* | Qué insumo y cuánto lleva cada producto | insumo, cantidad, unidad |
| `cotizaciones` *(paso 3)* | Número, cliente, fecha, estado | |
| líneas de cotización *(paso 3)* | Producto, cantidad, unidad, precio | |

El precio de cada insumo vive en un solo lugar: si sube la harina, se recalculan todos los productos que la usan.

**Unidades.** Cada unidad se convierte a una base: gramos (peso), mililitros (volumen) o unidades (conteo). Por ejemplo `lb` = 453.592 g, `taza` = 236.588 ml, `cartón` = 30 unidades.

## Plan por pasos

1. **Insumos:** lista con precio, presentación y costo por unidad. ✅ Hecho
2. **Agregar producto:** receta con sus insumos y rendimiento; costo por lb, por persona y por unidad.
3. **Cotizaciones:** cotización numerada con productos y cantidades, totales, lista de guardadas.
4. **Lista del súper:** total de cada insumo que lleva una cotización y su costo.
5. **Más adelante:** mano de obra (monto fijo por producto o cantidad), gastos generales (gas, combustible, electricidad, empaques), imprimir o compartir cotizaciones, datos del cliente, descuentos.

## Decisiones tomadas

- **Precio de venta:** insumos + mano de obra (monto fijo según producto o cantidad) + gastos generales. Por ahora solo se calcula el costo de insumos.
- **Precios del supermercado:** se ingresan a mano. supermercadosrd.com bloquea el acceso automático con la protección contra bots de Cloudflare, así que no se lee de forma automática.
- **Datos de ejemplo:** se cargaron 17 insumos comunes sin precio; los tamaños de presentación son aproximados y hay que revisarlos.
