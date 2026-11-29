/* Autor: Emerson Flores Calsina.
   Comportamiento de la tienda:
   1) botones − y + de cantidad; 2) en la ficha del producto, el precio según el tamaño
   (animado con anime.js si está disponible) y el botón «Copiar enlace»; 3) en el pago,
   mostrar solo los campos del método y de la entrega elegidos. Sin JavaScript la página sigue funcionando (todos los campos visibles). */
(function () {
    "use strict";

    // 1) Botones de cantidad: respetan los límites min y max del campo.
    document.querySelectorAll(".cantidad").forEach(function (grupo) {
        var campo = grupo.querySelector("input");
        grupo.querySelectorAll(".paso").forEach(function (boton) {
            boton.addEventListener("click", function () {
                var valor = (parseInt(campo.value, 10) || 1) + parseInt(boton.dataset.paso, 10);
                var minimo = parseInt(campo.min, 10) || 1;
                var maximo = parseInt(campo.max, 10) || 99;
                campo.value = Math.min(Math.max(valor, minimo), maximo);
            });
        });
    });

    // 2) Ficha del producto: el precio cambia (animado) según el tamaño elegido.
    var datosPrecios = document.getElementById("precios-tamanos");
    var precioActual = document.getElementById("precio-actual");
    var precioDetalle = document.getElementById("precio-detalle");
    var formProducto = document.getElementById("form-producto");
    if (datosPrecios && precioActual && formProducto) {
        var precios = JSON.parse(datosPrecios.textContent);
        var soles = function (valor) { return "S/ " + Number(valor).toFixed(2); };
        var vigente = parseFloat(precioActual.textContent.replace(/[^0-9.]/g, "")) || 0;
        formProducto.addEventListener("change", function (evento) {
            if (evento.target.name !== "presentacion") {
                return;
            }
            var elegido = precios[evento.target.value];
            if (!elegido) {
                return;
            }
            var animar = window.Mistianos && window.Mistianos.animarNumero;
            if (animar) {
                animar(precioActual, vigente, elegido.precio, soles);
            } else {
                precioActual.textContent = soles(elegido.precio);
            }
            precioDetalle.textContent = elegido.texto;
            vigente = elegido.precio;
        });
    }
    var copiar = document.getElementById("copiar-enlace");
    if (copiar && navigator.clipboard) {
        copiar.addEventListener("click", function () {
            navigator.clipboard.writeText(window.location.href).then(function () {
                copiar.textContent = "Enlace copiado";
            });
        });
    }

    // 3) Formulario de pago.
    var formulario = document.getElementById("form-pago");
    if (!formulario) {
        return;
    }
    function elegido(nombre) {
        var marcado = formulario.querySelector("input[name='" + nombre + "']:checked");
        return marcado ? marcado.value : "";
    }
    function actualizar() {
        var metodo = elegido("metodo_pago");
        formulario.querySelectorAll(".pago").forEach(function (bloque) {
            bloque.hidden = bloque.dataset.metodo.split(" ").indexOf(metodo) === -1;
        });
        formulario.querySelectorAll(".solo-delivery").forEach(function (bloque) {
            bloque.hidden = elegido("tipo_entrega") === "recojo";
        });
    }
    formulario.addEventListener("change", actualizar);
    actualizar();
})();
