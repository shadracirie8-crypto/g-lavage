(() => {
    const icons = {
        success: { symbol: "✓", color: "success" },
        error: { symbol: "×", color: "error" },
        warning: { symbol: "!", color: "warning" },
        info: { symbol: "i", color: "info" },
        question: { symbol: "?", color: "info" },
    };

    function closeAlert(result = { isConfirmed: true }) {
        const overlay = document.querySelector(".swal-overlay");
        if (!overlay) return;
        overlay.classList.add("swal-is-closing");
        window.setTimeout(() => overlay.remove(), 160);
        overlay.dispatchEvent(new CustomEvent("swal:close", { detail: result }));
    }

    window.Swal = {
        fire(options = {}) {
            closeAlert({ isDismissed: true });
            const settings = typeof options === "string" ? { text: options } : options;
            const kind = icons[settings.icon] ? settings.icon : "info";
            const overlay = document.createElement("div");
            overlay.className = "swal-overlay";
            overlay.setAttribute("role", "presentation");

            const dialog = document.createElement("section");
            dialog.className = "swal-dialog";
            dialog.setAttribute("role", settings.icon === "error" ? "alertdialog" : "dialog");
            dialog.setAttribute("aria-modal", "true");

            const icon = document.createElement("div");
            icon.className = `swal-icon swal-icon-${icons[kind].color}`;
            icon.setAttribute("aria-hidden", "true");
            icon.textContent = icons[kind].symbol;
            dialog.append(icon);

            if (settings.title) {
                const title = document.createElement("h2");
                title.className = "swal-title";
                title.id = "swal-title";
                title.textContent = settings.title;
                dialog.setAttribute("aria-labelledby", "swal-title");
                dialog.append(title);
            } else {
                dialog.setAttribute("aria-label", settings.text || "Message");
            }
            if (settings.text) {
                const text = document.createElement("p");
                text.className = "swal-text";
                text.textContent = settings.text;
                dialog.append(text);
            }

            const actions = document.createElement("div");
            actions.className = "swal-actions";
            let resolveAlert;
            const resultPromise = new Promise(resolve => { resolveAlert = resolve; });
            const confirm = document.createElement("button");
            confirm.type = "button";
            confirm.className = "swal-confirm-button";
            confirm.textContent = settings.confirmButtonText || "OK";
            confirm.addEventListener("click", () => {
                resolveAlert({ isConfirmed: true, isDismissed: false });
                closeAlert({ isConfirmed: true });
            });
            actions.append(confirm);

            if (settings.showCancelButton) {
                const cancel = document.createElement("button");
                cancel.type = "button";
                cancel.className = "swal-cancel-button";
                cancel.textContent = settings.cancelButtonText || "Annuler";
                cancel.addEventListener("click", () => {
                    resolveAlert({ isConfirmed: false, isDismissed: true });
                    closeAlert({ isDismissed: true });
                });
                actions.prepend(cancel);
            }
            dialog.append(actions);
            overlay.append(dialog);
            overlay.addEventListener("click", event => {
                if (event.target === overlay && settings.allowOutsideClick !== false) {
                    resolveAlert({ isDismissed: true });
                    closeAlert({ isDismissed: true });
                }
            });
            overlay.addEventListener("keydown", event => {
                if (event.key === "Escape" && settings.allowEscapeKey !== false) {
                    resolveAlert({ isDismissed: true });
                    closeAlert({ isDismissed: true });
                }
            });
            document.body.append(overlay);
            requestAnimationFrame(() => overlay.classList.add("swal-is-open"));
            confirm.focus();
            return resultPromise;
        },
        close: closeAlert,
    };
})();
