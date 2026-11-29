/* Autor: Emerson Flores Calsina.
   Comportamientos comunes de la interfaz, sin bibliotecas externas:
   1) Evita el doble envío de formularios POST y muestra «Procesando…» en el botón usado.
   2) Agrega un botón para cerrar los mensajes de confirmación.
   3) Cierra el menú «Más gestión» al hacer clic fuera de él o al pulsar Escape.
   Sin JavaScript, todas las páginas siguen funcionando igual. */
(function () {
    "use strict";

    // 1) Doble envío: el servidor ya lo controla con un token; esto evita la espera confusa.
    document.addEventListener("submit", function (evento) {
        var formulario = evento.target;
        if ((formulario.method || "").toLowerCase() !== "post" || evento.defaultPrevented) {
            return;
        }
        var boton = evento.submitter;
        if (!boton || boton.tagName !== "BUTTON") {
            return;
        }
        // Un botón deshabilitado no envía su nombre; se copia en un campo oculto.
        if (boton.name) {
            var oculto = document.createElement("input");
            oculto.type = "hidden";
            oculto.name = boton.name;
            oculto.value = boton.value;
            formulario.appendChild(oculto);
        }
        // Se deshabilita después del envío para no interrumpirlo.
        setTimeout(function () {
            boton.disabled = true;
            if (!boton.classList.contains("enlace") && !boton.classList.contains("paso")) {
                boton.dataset.texto = boton.textContent;
                boton.textContent = "Procesando…";
            }
        }, 0);
    });

    // Si el navegador vuelve a la página desde su caché, los botones se reactivan.
    window.addEventListener("pageshow", function (evento) {
        if (!evento.persisted) {
            return;
        }
        document.querySelectorAll("button:disabled").forEach(function (boton) {
            boton.disabled = false;
            if (boton.dataset.texto) {
                boton.textContent = boton.dataset.texto;
            }
        });
    });

    // 2) Mensajes con botón de cierre.
    document.querySelectorAll(".mensaje").forEach(function (mensaje) {
        var cerrar = document.createElement("button");
        cerrar.type = "button";
        cerrar.className = "cerrar";
        cerrar.setAttribute("aria-label", "Cerrar mensaje");
        cerrar.textContent = "×";
        cerrar.addEventListener("click", function () {
            mensaje.remove();
        });
        mensaje.appendChild(cerrar);
    });

    // 3) Menú desplegable de gestión.
    var menu = document.querySelector(".menu-gestion");
    if (menu) {
        document.addEventListener("click", function (evento) {
            if (menu.open && !menu.contains(evento.target)) {
                menu.open = false;
            }
        });
        document.addEventListener("keydown", function (evento) {
            if (evento.key === "Escape" && menu.open) {
                menu.open = false;
                menu.querySelector("summary").focus();
            }
        });
    }
})();
