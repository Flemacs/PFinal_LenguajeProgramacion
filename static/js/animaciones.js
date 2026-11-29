/* Autor: Emerson Flores Calsina.
   Animaciones de las vistas del cliente con anime.js (static/vendor/anime, licencia MIT).
   - Entrada de la portada: el texto y la foto aparecen en una sola secuencia al cargar.
   - Aparición al desplazarse: tarjetas, pasos, categorías y galería entran en cascada.
   - Respuestas a acciones: el contador del carrito «salta» al agregar un producto y la
     línea de tiempo del pedido se dibuja paso a paso.
   Si el visitante pidió reducir el movimiento, o si anime.js no cargó, no se anima nada
   y todo el contenido queda visible igual. */
(function () {
    "use strict";
    var anime = window.anime;
    var reducir = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    window.Mistianos = window.Mistianos || {};
    // Función compartida con otros scripts: anima un número (precio) de un valor a otro.
    window.Mistianos.animarNumero = function (elemento, desde, hasta, formato) {
        if (!anime || reducir) {
            elemento.textContent = formato(hasta);
            return;
        }
        var estado = { valor: desde };
        anime({
            targets: estado, valor: hasta, duration: 450, easing: "easeOutCubic",
            update: function () { elemento.textContent = formato(estado.valor); }
        });
        anime({ targets: elemento, scale: [1.06, 1], duration: 450, easing: "easeOutBack" });
    };
    if (!anime || reducir) {
        return;
    }

    // 1) Portada: una sola secuencia orquestada.
    var portada = document.querySelector(".landing .hero, .ficha-producto");
    if (portada) {
        var texto = portada.querySelectorAll(".hero-texto > *, .ficha-texto > .eyebrow, .ficha-texto > h1, .ficha-texto > .hero-descripcion");
        var foto = portada.querySelector(".hero-foto img, .ficha-foto img");
        anime.timeline({ easing: "easeOutCubic" })
            .add({ targets: texto, opacity: [0, 1], translateY: [18, 0], duration: 650, delay: anime.stagger(80) })
            .add({ targets: foto, opacity: [0, 1], scale: [0.96, 1], duration: 800 }, 120);
    }

    // 2) Aparición en cascada al entrar en pantalla.
    var selector = ".tarjeta, .pasos li, .categoria-landing, .galeria-item, .servicio > div, .canal, .preguntas details, .solicitud-cliente";
    var elementos = Array.prototype.slice.call(document.querySelectorAll(selector));
    if ("IntersectionObserver" in window && elementos.length) {
        var pendientes = [];
        var programado = null;
        var observador = new IntersectionObserver(function (entradas) {
            entradas.forEach(function (entrada) {
                if (entrada.isIntersecting) {
                    observador.unobserve(entrada.target);
                    pendientes.push(entrada.target);
                }
            });
            // Se agrupan los que entran juntos para animarlos en cascada.
            if (pendientes.length && !programado) {
                programado = requestAnimationFrame(function () {
                    anime({ targets: pendientes.splice(0), opacity: [0, 1], translateY: [24, 0],
                            duration: 600, easing: "easeOutCubic", delay: anime.stagger(70) });
                    programado = null;
                });
            }
        }, { rootMargin: "0px 0px -8% 0px" });
        elementos.forEach(function (elemento) {
            var caja = elemento.getBoundingClientRect();
            if (caja.top > window.innerHeight) {  // solo los que aún no se ven: sin parpadeo
                elemento.style.opacity = 0;
                observador.observe(elemento);
            }
        });
    }

    // 3) El contador del carrito salta cuando se acaba de agregar un producto.
    var mensaje = document.querySelector(".mensaje");
    var contador = document.querySelector(".nav-carrito .contador");
    if (mensaje && contador && /carrito/i.test(mensaje.textContent)) {
        anime({ targets: contador, scale: [1, 1.6, 1], backgroundColor: ["#742e40", "#eee3d4"],
                color: ["#ffffff", "#352620"], duration: 900, easing: "easeOutElastic(1, .5)" });
    }

    // 4) Línea de tiempo del pedido: los estados aparecen en orden.
    var pasos = document.querySelectorAll(".linea-tiempo li");
    if (pasos.length) {
        anime({ targets: pasos, opacity: [0, 1], translateX: [-14, 0], duration: 500,
                easing: "easeOutCubic", delay: anime.stagger(120, { start: 200 }) });
    }
})();
