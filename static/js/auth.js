(() => {
    const layout = document.querySelector(".auth-layout");
    if (!layout) return;

    const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const links = [...layout.querySelectorAll(".auth-tab")];

    if (!reducedMotion) {
        layout.classList.add("is-animated");
        requestAnimationFrame(() => {
            requestAnimationFrame(() => layout.classList.add("is-ready"));
        });
    }

    links.forEach((link) => {
        link.addEventListener("click", (event) => {
            const target = new URL(link.href, window.location.href);
            if (target.origin !== window.location.origin || target.pathname === window.location.pathname) return;

            event.preventDefault();
            if (reducedMotion) {
                window.location.assign(target.href);
                return;
            }

            layout.classList.add("is-leaving");
            window.setTimeout(() => window.location.assign(target.href), 360);
        });
    });
})();
