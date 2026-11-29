/* Autor: Emerson Flores Calsina.
   Tortas personalizadas:
   1) Precio estimado en vivo: suma el tamaño y las opciones con las mismas tablas de precios
      que usa el servidor (se envían como JSON); el servidor vuelve a calcularlo al guardar.
   2) Filtro de la galería por ocasión, con una transición suave de anime.js.
   3) «Cotizar algo similar» elige la ocasión en el formulario. */
(function () {
    "use strict";
    var anime = window.anime;
    var reducir = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    var soles = function (valor) { return "S/ " + Number(valor).toFixed(2); };

    // 1) Cotizador.
    var datos = document.getElementById("precios-personalizada");
    var formulario = document.getElementById("form-personalizada");
    var monto = document.getElementById("estimado-monto");
    var detalle = document.getElementById("estimado-detalle");
    if (datos && formulario && monto) {
        var precios = JSON.parse(datos.textContent);
        var actual = 0;
        var texto = function (campo) {
            var elegido = formulario.querySelector("[name=" + campo + "]:checked") || formulario.querySelector("select[name=" + campo + "]");
            if (!elegido) { return ""; }
            if (elegido.tagName === "SELECT") { return elegido.options[elegido.selectedIndex].text; }
            return elegido.parentNode.textContent.trim();
        };
        var valor = function (campo) {
            var elegido = formulario.querySelector("[name=" + campo + "]:checked") || formulario.querySelector("select[name=" + campo + "]");
            return elegido ? elegido.value : "";
        };
        var recalcular = function () {
            var filas = [];
            var total = 0;
            ["tamano", "bizcocho", "relleno", "cobertura"].forEach(function (campo) {
                var precio = precios[campo][valor(campo)] || 0;
                total += precio;
                filas.push([texto(campo), precio]);
            });
            formulario.querySelectorAll("[name=extras]:checked").forEach(function (extra) {
                var precio = precios.extras[extra.value] || 0;
                total += precio;
                filas.push([extra.parentNode.textContent.trim(), precio]);
            });
            detalle.innerHTML = "";
            filas.forEach(function (fila) {
                var li = document.createElement("li");
                var nombre = document.createElement("span");
                nombre.textContent = fila[0];
                var importe = document.createElement("span");
                importe.className = "importe";
                importe.textContent = fila[1] ? "+ " + soles(fila[1]) : "Incluido";
                li.appendChild(nombre);
                li.appendChild(importe);
                detalle.appendChild(li);
            });
            var animar = window.Mistianos && window.Mistianos.animarNumero;
            if (animar) { animar(monto, actual, total, soles); } else { monto.textContent = soles(total); }
            actual = total;
        };
        formulario.addEventListener("change", recalcular);
        recalcular();
    }

    // 2) Galería con filtro por ocasión.
    var chips = document.querySelectorAll(".filtro-galeria .chip");
    var items = document.querySelectorAll(".galeria-item");
    chips.forEach(function (chip) {
        chip.addEventListener("click", function () {
            chips.forEach(function (otro) { otro.classList.toggle("activo", otro === chip); });
            var filtro = chip.dataset.filtro;
            var visibles = [];
            items.forEach(function (item) {
                var mostrar = filtro === "todas" || item.dataset.ocasion === filtro;
                item.hidden = !mostrar;
                if (mostrar) { visibles.push(item); }
            });
            if (anime && !reducir) {
                anime({ targets: visibles, opacity: [0, 1], scale: [0.96, 1], duration: 400,
                        easing: "easeOutCubic", delay: anime.stagger(60) });
            }
        });
    });

    // 3) Cotizar algo similar: preselecciona la ocasión.
    document.querySelectorAll("[data-ocasion-elegir]").forEach(function (enlace) {
        enlace.addEventListener("click", function () {
            var ocasion = formulario && formulario.querySelector("[name=ocasion]");
            if (ocasion) { ocasion.value = enlace.dataset.ocasionElegir; }
        });
    });
})();
