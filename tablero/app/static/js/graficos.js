(function (global) {
  "use strict";

  var COLOR = {
    azul: "#22304c",
    terracota: "#b4552f",
    verde: "#2e7d5b",
    gris: "#5c6b85",
    borde: "#e1e6ee",
    bordeSuave: "#edf0f5",
    blanco: "#ffffff",
    azulMedio: "#7a8aa6",
    terracotaSuave: "#d39a83",
    verdeSuave: "#8eb8a6",
    grisClaro: "#b9c2d0"
  };

  var MENSAJE_SIN_DATOS = "Sin datos para los filtros seleccionados.";
  var instancias = {};
  var baseConfigurada = false;

  function formato() {
    return global.OlistFormato || {};
  }

  function fMoneda(valor) {
    return formato().moneda ? formato().moneda(valor) : String(valor);
  }

  function fMonedaEje(valor) {
    return formato().monedaEje ? formato().monedaEje(valor) : String(valor);
  }

  function fEntero(valor) {
    return formato().entero ? formato().entero(valor) : String(valor);
  }

  function fNumero(valor, decimales) {
    if (formato().numero) {
      return formato().numero(valor, decimales);
    }
    return String(valor);
  }

  function fPorcentaje(valor) {
    return formato().porcentaje ? formato().porcentaje(valor) : String(valor) + " %";
  }

  function fPeriodoCorto(anio, mes) {
    return formato().periodoCorto ? formato().periodoCorto(anio, mes) : anio + "-" + mes;
  }

  function fPeriodoLargo(anio, mes) {
    return formato().periodoLargo ? formato().periodoLargo(anio, mes) : anio + "-" + mes;
  }

  function fNombreCategoria(categoria) {
    return formato().nombreCategoria ? formato().nombreCategoria(categoria) : String(categoria);
  }

  function fNombrePago(tipoPago) {
    return formato().nombrePago ? formato().nombrePago(tipoPago) : String(tipoPago);
  }

  function configurarBase() {
    if (!global.Chart || baseConfigurada) {
      return;
    }
    global.Chart.defaults.font.family =
      '"Segoe UI", system-ui, -apple-system, BlinkMacSystemFont, "Helvetica Neue", Arial, sans-serif';
    global.Chart.defaults.font.size = 11;
    global.Chart.defaults.color = COLOR.gris;
    global.Chart.defaults.borderColor = COLOR.bordeSuave;
    baseConfigurada = true;
  }

  function destruir(id) {
    if (instancias[id]) {
      instancias[id].destroy();
      delete instancias[id];
    }
  }

  function quitarMensaje(id) {
    var canvas = document.getElementById(id);
    if (!canvas || !canvas.parentElement) {
      return;
    }
    canvas.hidden = false;
    var aviso = canvas.parentElement.querySelector(".grafico-vacio");
    if (aviso) {
      aviso.hidden = true;
    }
  }

  function ponerMensaje(id, mensaje) {
    var canvas = document.getElementById(id);
    if (!canvas || !canvas.parentElement) {
      return;
    }
    var contenedor = canvas.parentElement;
    canvas.hidden = true;
    var aviso = contenedor.querySelector(".grafico-vacio");
    if (!aviso) {
      aviso = document.createElement("p");
      aviso.className = "grafico-vacio";
      contenedor.appendChild(aviso);
    }
    aviso.textContent = mensaje;
    aviso.hidden = false;
  }

  function mostrarVacio(id, mensaje) {
    destruir(id);
    ponerMensaje(id, mensaje || MENSAJE_SIN_DATOS);
  }

  function preparar(id) {
    if (!global.Chart) {
      destruir(id);
      ponerMensaje(id, "No se pudo cargar la librería de gráficos.");
      return false;
    }
    configurarBase();
    quitarMensaje(id);
    return true;
  }

  function crear(id, configuracion) {
    destruir(id);
    quitarMensaje(id);
    var canvas = document.getElementById(id);
    if (!canvas) {
      return;
    }
    instancias[id] = new global.Chart(canvas, configuracion);
  }

  function opcionesTooltip(callbacks) {
    return {
      backgroundColor: COLOR.azul,
      titleColor: COLOR.blanco,
      bodyColor: COLOR.blanco,
      footerColor: "#e6eaf1",
      borderColor: COLOR.azul,
      borderWidth: 1,
      padding: 10,
      cornerRadius: 4,
      displayColors: true,
      boxWidth: 8,
      boxHeight: 8,
      boxPadding: 4,
      callbacks: callbacks
    };
  }

  function leyendaBase(extra) {
    return Object.assign(
      {
        position: "top",
        align: "end",
        labels: {
          color: COLOR.azul,
          boxWidth: 12,
          boxHeight: 8,
          padding: 12,
          font: { size: 11, weight: 600 }
        }
      },
      extra || {}
    );
  }

  function dibujarVentasMensuales(datos) {
    var id = "grafico-1";
    if (!Array.isArray(datos) || datos.length === 0) {
      mostrarVacio(id);
      return;
    }
    if (!preparar(id)) {
      return;
    }

    var configuracion = {
      type: "line",
      data: {
        labels: datos.map(function (d) {
          return fPeriodoCorto(d.anio, d.mes);
        }),
        datasets: [
          {
            label: "Ventas",
            data: datos.map(function (d) {
              return d.ventas;
            }),
            borderColor: COLOR.azul,
            backgroundColor: COLOR.azul,
            borderWidth: 2,
            pointRadius: 2.5,
            pointHoverRadius: 5,
            pointBackgroundColor: COLOR.azul,
            pointBorderColor: COLOR.blanco,
            pointBorderWidth: 1,
            tension: 0.25,
            fill: false
          }
        ]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        interaction: { mode: "index", intersect: false },
        plugins: {
          legend: leyendaBase({
            labels: {
              color: COLOR.azul,
              boxWidth: 12,
              boxHeight: 2,
              padding: 12,
              font: { size: 11, weight: 600 }
            }
          }),
          tooltip: opcionesTooltip({
            title: function (items) {
              var d = datos[items[0].dataIndex];
              return fPeriodoLargo(d.anio, d.mes);
            },
            label: function (item) {
              return "Ventas: " + fMoneda(item.parsed.y);
            },
            footer: function (items) {
              var d = datos[items[0].dataIndex];
              return "Flete: " + fMoneda(d.flete);
            }
          })
        },
        scales: {
          x: {
            grid: { display: false },
            border: { color: COLOR.borde },
            ticks: {
              color: COLOR.gris,
              maxRotation: 0,
              autoSkip: true,
              maxTicksLimit: 12
            }
          },
          y: {
            beginAtZero: true,
            grid: { color: COLOR.bordeSuave },
            border: { display: false },
            ticks: {
              color: COLOR.gris,
              maxTicksLimit: 6,
              callback: function (valor) {
                return fMonedaEje(valor);
              }
            },
            title: {
              display: true,
              text: "Ventas (R$)",
              color: COLOR.gris,
              font: { size: 11, weight: 600 }
            }
          }
        }
      }
    };

    crear(id, configuracion);
  }

  function dibujarParetoCategorias(categorias) {
    var id = "grafico-2";
    if (!Array.isArray(categorias) || categorias.length === 0) {
      mostrarVacio(id);
      return;
    }
    if (!preparar(id)) {
      return;
    }

    var configuracion = {
      type: "bar",
      data: {
        labels: categorias.map(function (c) {
          return fNombreCategoria(c.categoria);
        }),
        datasets: [
          {
            type: "bar",
            label: "Ventas",
            data: categorias.map(function (c) {
              return c.ventas;
            }),
            backgroundColor: COLOR.azul,
            hoverBackgroundColor: COLOR.azul,
            borderRadius: 4,
            borderSkipped: false,
            barPercentage: 0.68,
            categoryPercentage: 0.82,
            xAxisID: "x",
            yAxisID: "y",
            order: 2
          },
          {
            type: "line",
            label: "% acumulado",
            data: categorias.map(function (c) {
              return c.porcentaje_acumulado;
            }),
            borderColor: COLOR.terracota,
            backgroundColor: COLOR.terracota,
            borderWidth: 2,
            pointRadius: 3.5,
            pointHoverRadius: 5,
            pointBackgroundColor: COLOR.terracota,
            pointBorderColor: COLOR.blanco,
            pointBorderWidth: 1,
            tension: 0.2,
            fill: false,
            xAxisID: "x2",
            yAxisID: "y",
            order: 1
          }
        ]
      },
      options: {
        indexAxis: "y",
        responsive: true,
        maintainAspectRatio: false,
        interaction: { mode: "index", intersect: false },
        plugins: {
          legend: leyendaBase(),
          tooltip: opcionesTooltip({
            title: function (items) {
              var d = categorias[items[0].dataIndex];
              return fNombreCategoria(d.categoria);
            },
            label: function (item) {
              var d = categorias[item.dataIndex];
              if (item.dataset.label === "% acumulado") {
                return "% acumulado: " + fPorcentaje(d.porcentaje_acumulado);
              }
              return (
                "Ventas: " +
                fMoneda(d.ventas) +
                " (" +
                fPorcentaje(d.porcentaje) +
                " del total)"
              );
            }
          })
        },
        scales: {
          x: {
            beginAtZero: true,
            grid: { color: COLOR.bordeSuave },
            border: { display: false },
            ticks: {
              color: COLOR.gris,
              maxTicksLimit: 5,
              callback: function (valor) {
                return fMonedaEje(valor);
              }
            },
            title: {
              display: true,
              text: "Ventas (R$)",
              color: COLOR.gris,
              font: { size: 11, weight: 600 }
            }
          },
          x2: {
            position: "top",
            beginAtZero: true,
            max: 100,
            grid: { drawOnChartArea: false },
            border: { display: false },
            ticks: {
              color: COLOR.terracota,
              callback: function (valor) {
                return valor + " %";
              }
            },
            title: {
              display: true,
              text: "% acumulado",
              color: COLOR.terracota,
              font: { size: 11, weight: 600 }
            }
          },
          y: {
            grid: { display: false },
            border: { display: false },
            ticks: {
              color: COLOR.azul,
              autoSkip: false,
              font: { size: 11 }
            }
          }
        }
      }
    };

    crear(id, configuracion);
  }

  function dibujarEstados(estados) {
    var id = "grafico-3";
    if (!Array.isArray(estados) || estados.length === 0) {
      mostrarVacio(id);
      return;
    }
    if (!preparar(id)) {
      return;
    }

    var configuracion = {
      type: "bar",
      data: {
        labels: estados.map(function (e) {
          return e.estado;
        }),
        datasets: [
          {
            label: "Ventas",
            data: estados.map(function (e) {
              return e.ventas;
            }),
            backgroundColor: estados.map(function (_, indice) {
              return indice === 0 ? COLOR.terracota : COLOR.azul;
            }),
            hoverBackgroundColor: estados.map(function (_, indice) {
              return indice === 0 ? COLOR.terracota : COLOR.azul;
            }),
            borderRadius: 4,
            borderSkipped: false,
            barPercentage: 0.68,
            categoryPercentage: 0.82
          }
        ]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { display: false },
          tooltip: opcionesTooltip({
            title: function (items) {
              return "Estado " + estados[items[0].dataIndex].estado;
            },
            label: function (item) {
              var d = estados[item.dataIndex];
              return [
                "Ventas: " + fMoneda(d.ventas),
                "Clientes: " + fEntero(d.clientes) + " (" + fPorcentaje(d.porcentaje) + ")"
              ];
            }
          })
        },
        scales: {
          x: {
            grid: { display: false },
            border: { color: COLOR.borde },
            ticks: {
              color: COLOR.azul,
              font: { size: 11, weight: 600 }
            }
          },
          y: {
            beginAtZero: true,
            grid: { color: COLOR.bordeSuave },
            border: { display: false },
            ticks: {
              color: COLOR.gris,
              maxTicksLimit: 6,
              callback: function (valor) {
                return fMonedaEje(valor);
              }
            },
            title: {
              display: true,
              text: "Ventas (R$)",
              color: COLOR.gris,
              font: { size: 11, weight: 600 }
            }
          }
        }
      }
    };

    crear(id, configuracion);
  }

  function dibujarPagos(pagos) {
    var id = "grafico-4";
    if (!Array.isArray(pagos) || pagos.length === 0) {
      mostrarVacio(id);
      return;
    }
    if (!preparar(id)) {
      return;
    }

    var colores = [
      COLOR.azul,
      COLOR.terracota,
      COLOR.verde,
      COLOR.gris,
      COLOR.azulMedio,
      COLOR.terracotaSuave,
      COLOR.verdeSuave,
      COLOR.grisClaro
    ];

    var configuracion = {
      type: "doughnut",
      data: {
        labels: pagos.map(function (p) {
          return fNombrePago(p.tipo_pago);
        }),
        datasets: [
          {
            label: "Pedidos",
            data: pagos.map(function (p) {
              return p.porcentaje;
            }),
            backgroundColor: pagos.map(function (_, indice) {
              return colores[indice % colores.length];
            }),
            borderColor: COLOR.blanco,
            borderWidth: 2,
            hoverOffset: 4
          }
        ]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        cutout: "58%",
        layout: { padding: 4 },
        plugins: {
          legend: {
            position: "bottom",
            labels: {
              color: COLOR.azul,
              boxWidth: 10,
              boxHeight: 10,
              padding: 12,
              font: { size: 11, weight: 600 },
              generateLabels: function () {
                return pagos.map(function (pago, indice) {
                  var color = colores[indice % colores.length];
                  return {
                    text: fNombrePago(pago.tipo_pago) + " · " + fPorcentaje(pago.porcentaje),
                    fillStyle: color,
                    strokeStyle: color,
                    lineWidth: 0,
                    index: indice,
                    hidden: false
                  };
                });
              }
            }
          },
          tooltip: opcionesTooltip({
            title: function (items) {
              return pagos[items[0].dataIndex] ? fNombrePago(pagos[items[0].dataIndex].tipo_pago) : "";
            },
            label: function (item) {
              var d = pagos[item.dataIndex];
              return fPorcentaje(d.porcentaje) + " · " + fEntero(d.pedidos) + " pedidos";
            }
          })
        }
      }
    };

    crear(id, configuracion);
  }

  function dibujarEntregaMensual(entrega) {
    var id = "grafico-5";
    if (!Array.isArray(entrega) || entrega.length === 0) {
      mostrarVacio(id);
      return;
    }
    if (!preparar(id)) {
      return;
    }

    var porcentajes = entrega
      .map(function (d) {
        return d.porcentaje_tardio;
      })
      .filter(function (valor) {
        return typeof valor === "number" && isFinite(valor);
      });
    var maximoPorcentaje = porcentajes.length ? Math.max.apply(null, porcentajes) : 0;
    var maximoEje = Math.min(
      100,
      Math.max(10, Math.ceil((maximoPorcentaje * 1.25) / 5) * 5)
    );

    var configuracion = {
      type: "bar",
      data: {
        labels: entrega.map(function (d) {
          return fPeriodoCorto(d.anio, d.mes);
        }),
        datasets: [
          {
            type: "bar",
            label: "Días promedio de entrega",
            data: entrega.map(function (d) {
              return d.dias_promedio;
            }),
            backgroundColor: COLOR.azul,
            hoverBackgroundColor: COLOR.azul,
            borderRadius: 4,
            borderSkipped: false,
            barPercentage: 0.64,
            categoryPercentage: 0.8,
            yAxisID: "y",
            order: 2
          },
          {
            type: "line",
            label: "% entregas tardías",
            data: entrega.map(function (d) {
              return d.porcentaje_tardio;
            }),
            borderColor: COLOR.terracota,
            backgroundColor: COLOR.terracota,
            borderWidth: 2,
            pointRadius: 2.5,
            pointHoverRadius: 5,
            pointBackgroundColor: COLOR.terracota,
            pointBorderColor: COLOR.blanco,
            pointBorderWidth: 1,
            tension: 0.25,
            fill: false,
            yAxisID: "y1",
            order: 1
          }
        ]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        interaction: { mode: "index", intersect: false },
        plugins: {
          legend: leyendaBase(),
          tooltip: opcionesTooltip({
            title: function (items) {
              var d = entrega[items[0].dataIndex];
              return fPeriodoLargo(d.anio, d.mes);
            },
            label: function (item) {
              var d = entrega[item.dataIndex];
              if (item.dataset.label === "Días promedio de entrega") {
                return d.dias_promedio === null
                  ? "Días promedio: sin datos"
                  : "Días promedio: " + fNumero(d.dias_promedio) + " días";
              }
              return d.porcentaje_tardio === null
                ? "Entregas tardías: sin datos"
                : "Entregas tardías: " + fPorcentaje(d.porcentaje_tardio);
            },
            footer: function (items) {
              var d = entrega[items[0].dataIndex];
              return "Pedidos con entrega: " + fEntero(d.pedidos_con_entrega);
            }
          })
        },
        scales: {
          x: {
            grid: { display: false },
            border: { color: COLOR.borde },
            ticks: {
              color: COLOR.gris,
              maxRotation: 0,
              autoSkip: true,
              maxTicksLimit: 12
            }
          },
          y: {
            beginAtZero: true,
            grid: { color: COLOR.bordeSuave },
            border: { display: false },
            ticks: {
              color: COLOR.gris,
              maxTicksLimit: 6,
              callback: function (valor) {
                return fNumero(valor, 0);
              }
            },
            title: {
              display: true,
              text: "Días promedio",
              color: COLOR.gris,
              font: { size: 11, weight: 600 }
            }
          },
          y1: {
            position: "right",
            beginAtZero: true,
            max: maximoEje,
            grid: { drawOnChartArea: false },
            border: { display: false },
            ticks: {
              color: COLOR.terracota,
              callback: function (valor) {
                return valor + " %";
              }
            },
            title: {
              display: true,
              text: "% tardías",
              color: COLOR.terracota,
              font: { size: 11, weight: 600 }
            }
          }
        }
      }
    };

    crear(id, configuracion);
  }

  function dibujarSatisfaccion(satisfaccion) {
    var id = "grafico-6";
    var distribucion =
      satisfaccion && Array.isArray(satisfaccion.distribucion)
        ? satisfaccion.distribucion
        : [];
    var tieneDatos = distribucion.some(function (d) {
      return d.pedidos > 0;
    });

    if (!tieneDatos) {
      mostrarVacio(id);
      return;
    }
    if (!preparar(id)) {
      return;
    }

    var configuracion = {
      type: "bar",
      data: {
        labels: distribucion.map(function (d) {
          return String(d.calificacion);
        }),
        datasets: [
          {
            label: "% de pedidos con reseña",
            data: distribucion.map(function (d) {
              return d.porcentaje;
            }),
            backgroundColor: distribucion.map(function (d) {
              if (d.calificacion <= 2) {
                return COLOR.terracota;
              }
              if (d.calificacion === 3) {
                return COLOR.gris;
              }
              return COLOR.verde;
            }),
            hoverBackgroundColor: distribucion.map(function (d) {
              if (d.calificacion <= 2) {
                return COLOR.terracota;
              }
              if (d.calificacion === 3) {
                return COLOR.gris;
              }
              return COLOR.verde;
            }),
            borderRadius: 4,
            borderSkipped: false,
            barPercentage: 0.62,
            categoryPercentage: 0.8
          }
        ]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { display: false },
          tooltip: opcionesTooltip({
            title: function (items) {
              var d = distribucion[items[0].dataIndex];
              return "Calificación " + d.calificacion + " de 5";
            },
            label: function (item) {
              var d = distribucion[item.dataIndex];
              return (
                fEntero(d.pedidos) +
                " pedidos (" +
                fPorcentaje(d.porcentaje) +
                ")"
              );
            }
          })
        },
        scales: {
          x: {
            grid: { display: false },
            border: { color: COLOR.borde },
            ticks: {
              color: COLOR.azul,
              font: { size: 11, weight: 600 }
            },
            title: {
              display: true,
              text: "Calificación (1 a 5)",
              color: COLOR.gris,
              font: { size: 11, weight: 600 }
            }
          },
          y: {
            beginAtZero: true,
            grid: { color: COLOR.bordeSuave },
            border: { display: false },
            ticks: {
              color: COLOR.gris,
              maxTicksLimit: 6,
              callback: function (valor) {
                return valor + " %";
              }
            },
            title: {
              display: true,
              text: "% de pedidos con reseña",
              color: COLOR.gris,
              font: { size: 11, weight: 600 }
            }
          }
        }
      }
    };

    crear(id, configuracion);
  }

  function destruirTodos() {
    Object.keys(instancias).forEach(destruir);
  }

  global.OlistGraficos = {
    dibujarVentasMensuales: dibujarVentasMensuales,
    dibujarParetoCategorias: dibujarParetoCategorias,
    dibujarEstados: dibujarEstados,
    dibujarPagos: dibujarPagos,
    dibujarEntregaMensual: dibujarEntregaMensual,
    dibujarSatisfaccion: dibujarSatisfaccion,
    destruirTodos: destruirTodos
  };
})(window);
