(() => {
    const sidebar = document.querySelector(".sidebar");
    const toggle = sidebar?.querySelector(".sidebar-toggle");
    if (!sidebar || !toggle) return;

    const mobileMenu = window.matchMedia("(max-width: 760px)");

    const setOpen = (open) => {
        sidebar.classList.toggle("menu-open", open);
        toggle.setAttribute("aria-expanded", String(open));
        toggle.setAttribute("aria-label", open ? "Fermer le menu" : "Ouvrir le menu");
    };

    toggle.addEventListener("click", () => setOpen(!sidebar.classList.contains("menu-open")));
    sidebar.querySelectorAll(".navigation a").forEach((link) => {
        link.addEventListener("click", () => setOpen(false));
    });
    document.addEventListener("keydown", (event) => {
        if (event.key === "Escape") setOpen(false);
    });
    mobileMenu.addEventListener("change", (event) => {
        if (!event.matches) setOpen(false);
    });
})();
