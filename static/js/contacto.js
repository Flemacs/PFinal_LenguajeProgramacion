/* Autor: Emerson Flores Calsina.
   Contacto: «Enviar por WhatsApp» arma un mensaje con lo escrito en el formulario y abre
   WhatsApp. El botón «Enviar mensaje» guarda la consulta en el sistema como siempre. */
(function () {
    "use strict";
    var formulario = document.getElementById("form-contacto");
    var boton = document.getElementById("enviar-whatsapp");
    if (!formulario || !boton) {
        return;
    }
    boton.addEventListener("click", function () {
        var campo = function (nombre) {
            var elemento = formulario.elements[nombre];
            if (!elemento) { return ""; }
            return elemento.tagName === "SELECT" ? elemento.options[elemento.selectedIndex].text : elemento.value.trim();
        };
        if (!campo("nombre") || !campo("asunto")) {
            formulario.reportValidity();
            return;
        }
        var texto = "Hola, soy " + campo("nombre") + ". Motivo: " + campo("motivo") + ".\n" + campo("asunto");
        window.open("https://wa.me/" + formulario.dataset.whatsapp + "?text=" + encodeURIComponent(texto), "_blank", "noopener");
    });
})();
