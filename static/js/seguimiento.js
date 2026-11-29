/* Autor: Emerson Flores Calsina.
   CU02, paso 4: consulta cada 15 segundos el estado del pedido (JSON) y recarga la página
   cuando cambia el estado del pedido o de su entrega, así el cliente ve el nuevo estado sin pulsar nada. */
(function () {
    "use strict";
    var lista = document.getElementById("historial");
    if (!lista || lista.dataset.activo !== "1" || !window.fetch) {
        return;
    }
    var firma = lista.dataset.firma;
    var temporizador = setInterval(function () {
        fetch(lista.dataset.url, { headers: { "Accept": "application/json" }, credentials: "same-origin" })
            .then(function (respuesta) { return respuesta.ok ? respuesta.json() : null; })
            .then(function (datos) {
                if (datos && datos.firma !== firma) {
                    clearInterval(temporizador);
                    window.location.reload();
                }
            })
            .catch(function () { /* sin conexión: se intenta en el siguiente ciclo */ });
    }, 15000);
})();
