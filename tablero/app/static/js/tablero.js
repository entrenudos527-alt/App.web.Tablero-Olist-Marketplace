(function () {
  "use strict";

  var MESES_CORTOS = [
    "ene", "feb", "mar", "abr", "may", "jun",
    "jul", "ago", "sept", "oct", "nov", "dic"
  ];
  var MESES_LARGOS = [
    "enero", "febrero", "marzo", "abril", "mayo", "junio",
    "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"
  ];
  var PAGOS_ES = {
    credit_card: "Tarjeta de crédito",
    boleto: "Boleto bancario",
    voucher: "Bono",
    debit_card: "Tarjeta débito"
  };

  var formatos = {};
  var elementos = {};
  var estado = {
    controlador: null,
    cargando: false,
    filtrosListos: false,
    datos: null
  };

  function esNumeroValido(valor) {
    return typeof valor === "number" && isFinite(valor);
  }

  function obtenerFormato(decimales) {
    var llave = String(decimales);
    if (!formatos[llave]) {
      formatos[llave] = new Intl.NumberFormat("es-CO", {
        minimumFractionDigits: decimales,
        maximumFractionDigits: decimales
      });
    }
    return formatos[llave];
  }

  function numero(valor, decimales) {
    if (!esNumeroValido(valor)) {
      return "—";
    }
    var dec = typeof decimales === "number" ? decimales : 2;
    return obtenerFormato(dec).format(valor);
  }

  function entero(valor) {
    if (!esNumeroValido(valor)) {
      return "—";
    }
    return obtenerFormato(0).format(valor);
  }

  function moneda(valor) {
    if (!esNumeroValido(valor)) {
      return "—";
    }
    return "R$ " + obtenerFormato(2).format(valor);
  }

  function monedaEje(valor) {
    if (!esNumeroValido(valor)) {
      return "";
    }
    return "R$ " + obtenerFormato(0).format(valor);
  }

  function porcentaje(valor, decimales) {
    if (!esNumeroValido(valor)) {
      return "—";
    }
    var dec = typeof decimales === "number" ? decimales : 2;
    return obtenerFormato(dec).format(valor) + " %";
  }

  function periodoCorto(anio, mes) {
    var a = Number(anio);
    var m = Number(mes);
    if (!isFinite(a) || !isFinite(m) || m < 1 || m > 12) {
      return String(anio) + "-" + String(mes);
    }
    return MESES_CORTOS[m - 1] + " " + a;
  }

  function periodoLargo(anio, mes) {
    var a = Number(anio);
    var m = Number(mes);
    if (!isFinite(a) || !isFinite(m) || m < 1 || m > 12) {
      return String(anio) + "-" + String(mes);
    }
    return MESES_LARGOS[m - 1] + " de " + a;
  }

  function nombreCategoria(categoria) {
    if (categoria === null || categoria === undefined || categoria === "") {
      return "Sin categoría";
    }
    var texto = String(categoria).replace(/_/g, " ");
    return texto.charAt(0).toUpperCase() + texto.slice(1);
  }

  function nombrePago(tipoPago) {
    if (Object.prototype.hasOwnProperty.call(PAGOS_ES, tipoPago)) {
      return PAGOS_ES[tipoPago];
    }
    var texto = String(tipoPago || "Sin tipo de pago").replace(/_/g, " ");
    return texto.charAt(0).toUpperCase() + texto.slice(1);
  }

  function minusculaInicial(texto) {
    if (!texto) {
      return "";
    }
    return texto.charAt(0).toLowerCase() + texto.slice(1);
  }

  function fechaLarga(fecha) {
    try {
      return new Intl.DateTimeFormat("es-CO", {
        day: "numeric",
        month: "long",
        year: "numeric"
      }).format(fecha);
    } catch (error) {
      return fecha.toLocaleDateString();
    }
  }

  window.OlistFormato = {
    numero: numero,
    entero: entero,
    moneda: moneda,
    monedaEje: monedaEje,
    porcentaje: porcentaje,
    periodoCorto: periodoCorto,
    periodoLargo: periodoLargo,
    nombreCategoria: nombreCategoria,
    nombrePago: nombrePago
  };

  function crearError(mensaje) {
    var error = new Error(mensaje);
    error.controlado = true;
    return error;
  }

  function obtenerElementos() {
    elementos.anio = document.getElementById("filtro-anio");
    elementos.estadoFiltro = document.getElementById("filtro-estado");
    elementos.limpiar = document.getElementById("boton-limpiar");
    elementos.estadoCarga = document.getElementById("estado-carga");
    elementos.resumen = document.getElementById("resumen-filtros");
    elementos.avisoError = document.getElementById("aviso-error");
    elementos.fechaConsulta = document.getElementById("fecha-consulta");

    elementos.ventas = document.getElementById("indicador-ventas");
    elementos.flete = document.getElementById("indicador-flete");
    elementos.pedidos = document.getElementById("indicador-pedidos");
    elementos.ticket = document.getElementById("indicador-ticket");
    elementos.clientes = document.getElementById("indicador-clientes");
    elementos.calificacion = document.getElementById("indicador-calificacion");
    elementos.tardias = document.getElementById("indicador-tardias");

    elementos.promedioATiempo = document.getElementById("promedio-a-tiempo");
    elementos.promedioTardio = document.getElementById("promedio-tardio");
    elementos.cuerpoTabla = document.getElementById("tabla-vendedores-cuerpo");

    elementos.lecturas = [];
    for (var i = 1; i <= 7; i += 1) {
      elementos.lecturas.push(document.getElementById("lectura-" + i));
    }
  }

  function mostrarCargando(visible) {
    if (!elementos.estadoCarga) {
      return;
    }
    elementos.estadoCarga.hidden = !visible;
    elementos.estadoCarga.textContent = "Cargando datos...";
    var principal = document.querySelector("main");
    if (principal) {
      principal.setAttribute("aria-busy", visible ? "true" : "false");
    }
  }

  function mostrarError(mensaje) {
    if (!elementos.avisoError) {
      return;
    }
    elementos.avisoError.textContent = mensaje;
    elementos.avisoError.hidden = false;
  }

  function ocultarError() {
    if (!elementos.avisoError) {
      return;
    }
    elementos.avisoError.hidden = true;
    elementos.avisoError.textContent = "";
  }

  function actualizarFechaConsulta() {
    if (elementos.fechaConsulta) {
      elementos.fechaConsulta.textContent = fechaLarga(new Date());
    }
  }

  function actualizarResumen(filtros) {
    if (!elementos.resumen) {
      return;
    }
    var anio =
      filtros && filtros.anio !== null && filtros.anio !== undefined
        ? String(filtros.anio)
        : "Todos";
    var uf =
      filtros && filtros.estado !== null && filtros.estado !== undefined
        ? String(filtros.estado)
        : "Todos";
    elementos.resumen.textContent =
      "Filtros aplicados: año " + anio + " · estado " + uf;
  }

  function textoLectura(indice, texto) {
    var nodo = elementos.lecturas[indice - 1];
    if (nodo) {
      nodo.textContent = texto;
    }
  }

  function llenarSelect(select, valores) {
    if (!select) {
      return;
    }
    select.innerHTML = "";
    var opcionTodos = document.createElement("option");
    opcionTodos.value = "";
    opcionTodos.textContent = "Todos";
    select.appendChild(opcionTodos);

    (valores || []).forEach(function (valor) {
      var opcion = document.createElement("option");
      opcion.value = String(valor);
      opcion.textContent = String(valor);
      select.appendChild(opcion);
    });
  }

  function leerJson(respuesta) {
    return respuesta
      .json()
      .catch(function () {
        return null;
      })
      .then(function (cuerpo) {
        if (!respuesta.ok) {
          var mensaje =
            cuerpo && typeof cuerpo.error === "string"
              ? cuerpo.error
              : "No se pudieron cargar los datos del tablero.";
          throw crearError(mensaje);
        }
        if (!cuerpo || typeof cuerpo !== "object") {
          throw crearError("La respuesta del servidor no es válida.");
        }
        return cuerpo;
      });
  }

  function cargarFiltros() {
    return fetch("/api/filtros", {
      headers: { Accept: "application/json" },
      cache: "no-store"
    })
      .then(function (respuesta) {
        return leerJson(respuesta);
      })
      .then(function (filtros) {
        llenarSelect(elementos.anio, filtros.anios);
        llenarSelect(elementos.estadoFiltro, filtros.estados);
        if (elementos.anio) {
          elementos.anio.disabled = false;
        }
        if (elementos.estadoFiltro) {
          elementos.estadoFiltro.disabled = false;
        }
        if (elementos.limpiar) {
          elementos.limpiar.disabled = false;
        }
        estado.filtrosListos = true;
        return true;
      })
      .catch(function (error) {
        estado.filtrosListos = false;
        var mensaje =
          error && error.controlado
            ? error.message
            : "No se pudieron cargar los filtros del tablero.";
        mostrarError(mensaje);
        mostrarCargando(false);
        actualizarFechaConsulta();
        return false;
      });
  }

  function agregarCelda(fila, texto, clase) {
    var celda = document.createElement("td");
    if (clase) {
      celda.className = clase;
    }
    celda.textContent = texto;
    fila.appendChild(celda);
  }

  function renderizarPregunta1(datos, indicadores) {
    var ventasMensuales = Array.isArray(datos.ventas_por_mes)
      ? datos.ventas_por_mes
      : [];
    window.OlistGraficos.dibujarVentasMensuales(ventasMensuales);

    if (!ventasMensuales.length) {
      textoLectura(1, "No hay ventas registradas para los filtros seleccionados.");
      return;
    }

    var mejor = ventasMensuales.reduce(function (maximo, actual) {
      return actual.ventas > maximo.ventas ? actual : maximo;
    }, ventasMensuales[0]);

    var frase =
      "Las ventas del periodo suman " +
      moneda(indicadores.ventas) +
      "; el mejor mes fue " +
      periodoLargo(mejor.anio, mejor.mes) +
      " con " +
      moneda(mejor.ventas) +
      ".";
    if (esNumeroValido(indicadores.flete)) {
      frase +=
        " El flete acumulado, mostrado aparte, fue " +
        moneda(indicadores.flete) +
        ".";
    }
    textoLectura(1, frase);
  }

  function renderizarPregunta2(datos) {
    var categorias = Array.isArray(datos.categorias) ? datos.categorias : [];
    window.OlistGraficos.dibujarParetoCategorias(categorias);

    if (!categorias.length) {
      textoLectura(2, "No hay ventas por categoría para los filtros seleccionados.");
      return;
    }

    var lider = categorias[0];
    var ultima = categorias[categorias.length - 1];
    var frase =
      "La categoría " +
      nombreCategoria(lider.categoria) +
      " lidera con " +
      moneda(lider.ventas) +
      " (" +
      porcentaje(lider.porcentaje) +
      " de las ventas); las " +
      categorias.length +
      " categorías mostradas acumulan el " +
      porcentaje(ultima.porcentaje_acumulado) +
      " del total.";
    textoLectura(2, frase);
  }

  function renderizarPregunta3(datos, indicadores) {
    var estados = Array.isArray(datos.estados) ? datos.estados.slice() : [];
    estados.sort(function (a, b) {
      return (
        b.ventas - a.ventas ||
        b.clientes - a.clientes ||
        String(a.estado).localeCompare(String(b.estado))
      );
    });
    window.OlistGraficos.dibujarEstados(estados);

    if (!estados.length) {
      textoLectura(3, "No hay ventas por estado para los filtros seleccionados.");
      return;
    }

    var lider = estados[0];
    var frase = "El estado " + lider.estado + " lidera las ventas con " + moneda(lider.ventas);
    if (esNumeroValido(indicadores.ventas) && indicadores.ventas > 0) {
      var participacion = (lider.ventas * 100) / indicadores.ventas;
      frase += " (" + porcentaje(participacion) + " del total)";
    }
    frase +=
      " y reúne " +
      entero(lider.clientes) +
      " clientes (" +
      porcentaje(lider.porcentaje) +
      " del total).";
    textoLectura(3, frase);
  }

  function renderizarPregunta4(datos) {
    var pagos = Array.isArray(datos.pagos) ? datos.pagos : [];
    window.OlistGraficos.dibujarPagos(pagos);

    if (!pagos.length) {
      textoLectura(4, "No hay información de pagos para los filtros seleccionados.");
      return;
    }

    var primero = pagos[0];
    var frase =
      nombrePago(primero.tipo_pago) +
      " concentra el " +
      porcentaje(primero.porcentaje) +
      " de los pedidos (" +
      entero(primero.pedidos) +
      ")";
    if (pagos.length > 1) {
      var segundo = pagos[1];
      frase +=
        "; le sigue " +
        minusculaInicial(nombrePago(segundo.tipo_pago)) +
        " con el " +
        porcentaje(segundo.porcentaje) +
        " (" +
        entero(segundo.pedidos) +
        " pedidos).";
    } else {
      frase += ".";
    }
    textoLectura(4, frase);
  }

  function renderizarPregunta5(datos, indicadores) {
    var entrega = Array.isArray(datos.entrega_por_mes) ? datos.entrega_por_mes : [];
    window.OlistGraficos.dibujarEntregaMensual(entrega);

    if (!entrega.length) {
      textoLectura(5, "No hay pedidos con datos de entrega para los filtros seleccionados.");
      return;
    }

    var conTardio = entrega.filter(function (d) {
      return esNumeroValido(d.porcentaje_tardio);
    });

    if (!conTardio.length) {
      textoLectura(
        5,
        "Hay " + entrega.length + " meses con datos de entrega, pero sin porcentaje de entregas tardías disponible."
      );
      return;
    }

    var maxTardio = conTardio.reduce(function (maximo, actual) {
      return actual.porcentaje_tardio > maximo.porcentaje_tardio ? actual : maximo;
    }, conTardio[0]);

    var frase = "";
    if (esNumeroValido(indicadores.porcentaje_entrega_tardia)) {
      frase +=
        "En todo el periodo, el " +
        porcentaje(indicadores.porcentaje_entrega_tardia) +
        " de los pedidos con entrega registrada llegó tarde.";
    }

    var cantidadEntrega = esNumeroValido(maxTardio.pedidos_con_entrega)
      ? entero(maxTardio.pedidos_con_entrega)
      : "—";
    var etiquetaEntrega =
      maxTardio.pedidos_con_entrega === 1
        ? " pedido con entrega"
        : " pedidos con entrega";

    if (frase) {
      frase += " ";
    }
    frase +=
      "El mayor porcentaje mensual se registró en " +
      periodoLargo(maxTardio.anio, maxTardio.mes) +
      " (" +
      porcentaje(maxTardio.porcentaje_tardio) +
      " sobre " +
      cantidadEntrega +
      etiquetaEntrega +
      ")";
    if (esNumeroValido(maxTardio.dias_promedio)) {
      frase +=
        ", con un promedio de " +
        numero(maxTardio.dias_promedio, 2) +
        " días";
    }
    frase += ".";
    textoLectura(5, frase);
  }

  function renderizarPregunta6(datos, indicadores) {
    var satisfaccion = datos.satisfaccion || {};
    var distribucion = Array.isArray(satisfaccion.distribucion)
      ? satisfaccion.distribucion
      : [];
    window.OlistGraficos.dibujarSatisfaccion(satisfaccion);

    elementos.promedioATiempo.textContent = numero(satisfaccion.promedio_a_tiempo, 2);
    elementos.promedioTardio.textContent = numero(satisfaccion.promedio_tardio, 2);

    var totalResenas = distribucion.reduce(function (acumulado, d) {
      return acumulado + (esNumeroValido(d.pedidos) ? d.pedidos : 0);
    }, 0);

    if (!totalResenas) {
      textoLectura(6, "No hay reseñas registradas para los filtros seleccionados.");
      return;
    }

    var frase = "La calificación promedio es " + numero(indicadores.calificacion_promedio, 2) + ".";
    if (esNumeroValido(satisfaccion.promedio_a_tiempo) && esNumeroValido(satisfaccion.promedio_tardio)) {
      frase +=
        " Los pedidos entregados a tiempo promedian " +
        numero(satisfaccion.promedio_a_tiempo, 2) +
        " frente a " +
        numero(satisfaccion.promedio_tardio, 2) +
        " cuando la entrega fue tardía.";
    } else if (esNumeroValido(satisfaccion.promedio_a_tiempo)) {
      frase +=
        " Los pedidos entregados a tiempo promedian " +
        numero(satisfaccion.promedio_a_tiempo, 2) +
        ".";
    } else if (esNumeroValido(satisfaccion.promedio_tardio)) {
      frase +=
        " Los pedidos con entrega tardía promedian " +
        numero(satisfaccion.promedio_tardio, 2) +
        ".";
    }

    var cinco = distribucion.filter(function (d) {
      return d.calificacion === 5;
    })[0];
    if (cinco && esNumeroValido(cinco.porcentaje)) {
      frase +=
        " El " + porcentaje(cinco.porcentaje) + " de las reseñas otorgó 5 estrellas.";
    }
    textoLectura(6, frase);
  }

  function renderizarPregunta7(datos) {
    var vendedores = Array.isArray(datos.vendedores) ? datos.vendedores : [];
    elementos.cuerpoTabla.innerHTML = "";

    if (!vendedores.length) {
      var filaVacia = document.createElement("tr");
      var celdaVacia = document.createElement("td");
      celdaVacia.colSpan = 6;
      celdaVacia.className = "tabla-vacia";
      celdaVacia.textContent = "Sin datos para los filtros seleccionados.";
      filaVacia.appendChild(celdaVacia);
      elementos.cuerpoTabla.appendChild(filaVacia);
      textoLectura(7, "No hay vendedores con ventas para los filtros seleccionados.");
      return;
    }

    vendedores.forEach(function (vendedor, indice) {
      var fila = document.createElement("tr");
      if (indice === 0) {
        fila.className = "fila-lider";
      }
      agregarCelda(fila, String(indice + 1), "posicion");
      agregarCelda(fila, String(vendedor.id_vendedor || "").slice(0, 8), "codigo");
      agregarCelda(fila, vendedor.ciudad || "—");
      agregarCelda(fila, vendedor.estado || "—");
      agregarCelda(fila, moneda(vendedor.ventas), "num");
      agregarCelda(fila, entero(vendedor.pedidos), "num");
      elementos.cuerpoTabla.appendChild(fila);
    });

    var lider = vendedores[0];
    var codigo = String(lider.id_vendedor || "").slice(0, 8);
    var frase =
      "El vendedor " +
      codigo +
      ", de " +
      (lider.ciudad || "ciudad no informada") +
      " (" +
      (lider.estado || "sin estado") +
      "), lidera con " +
      moneda(lider.ventas) +
      " en ventas y " +
      entero(lider.pedidos) +
      " pedidos.";
    textoLectura(7, frase);
  }

  function renderizar(datos) {
    var indicadores = datos.indicadores || {};
    actualizarResumen(datos.filtros_aplicados || {});

    elementos.ventas.textContent = moneda(indicadores.ventas);
    elementos.flete.textContent = "Flete: " + moneda(indicadores.flete);
    elementos.pedidos.textContent = entero(indicadores.pedidos);
    elementos.ticket.textContent = moneda(indicadores.ticket_promedio);
    elementos.clientes.textContent = entero(indicadores.clientes);
    elementos.calificacion.textContent = numero(indicadores.calificacion_promedio, 2);
    elementos.tardias.textContent = porcentaje(indicadores.porcentaje_entrega_tardia);

    renderizarPregunta1(datos, indicadores);
    renderizarPregunta2(datos);
    renderizarPregunta3(datos, indicadores);
    renderizarPregunta4(datos);
    renderizarPregunta5(datos, indicadores);
    renderizarPregunta6(datos, indicadores);
    renderizarPregunta7(datos);
  }

  function cargarDatos() {
    if (estado.controlador) {
      estado.controlador.abort();
    }
    var controlador = new AbortController();
    estado.controlador = controlador;
    estado.cargando = true;
    ocultarError();
    mostrarCargando(true);

    var parametros = new URLSearchParams();
    if (elementos.anio && elementos.anio.value) {
      parametros.set("anio", elementos.anio.value);
    }
    if (elementos.estadoFiltro && elementos.estadoFiltro.value) {
      parametros.set("estado", elementos.estadoFiltro.value);
    }
    var consulta = parametros.toString();
    var url = "/api/datos" + (consulta ? "?" + consulta : "");

    return fetch(url, {
      signal: controlador.signal,
      headers: { Accept: "application/json" },
      cache: "no-store"
    })
      .then(function (respuesta) {
        return leerJson(respuesta);
      })
      .then(function (datos) {
        if (controlador !== estado.controlador) {
          return;
        }
        estado.datos = datos;
        renderizar(datos);
        actualizarFechaConsulta();
      })
      .catch(function (error) {
        if (error && error.name === "AbortError") {
          return;
        }
        if (controlador !== estado.controlador) {
          return;
        }
        var mensaje =
          error && error.controlado
            ? error.message
            : "No se pudieron cargar los datos del tablero. Intente nuevamente.";
        mostrarError(mensaje);
        actualizarFechaConsulta();
      })
      .finally(function () {
        if (controlador !== estado.controlador) {
          return;
        }
        estado.cargando = false;
        mostrarCargando(false);
        estado.controlador = null;
      });
  }

  function enlazarEventos() {
    if (elementos.anio) {
      elementos.anio.addEventListener("change", function () {
        cargarDatos();
      });
    }
    if (elementos.estadoFiltro) {
      elementos.estadoFiltro.addEventListener("change", function () {
        cargarDatos();
      });
    }
    if (elementos.limpiar) {
      elementos.limpiar.addEventListener("click", function () {
        if (elementos.anio) {
          elementos.anio.value = "";
        }
        if (elementos.estadoFiltro) {
          elementos.estadoFiltro.value = "";
        }
        cargarDatos();
      });
    }
  }

  function iniciar() {
    obtenerElementos();
    actualizarFechaConsulta();
    enlazarEventos();
    mostrarCargando(true);
    cargarFiltros().then(function (listo) {
      if (listo) {
        return cargarDatos();
      }
      return null;
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", iniciar);
  } else {
    iniciar();
  }
})();
