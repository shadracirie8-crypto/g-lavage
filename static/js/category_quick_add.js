document.addEventListener("DOMContentLoaded", () => {
    const dialog = document.getElementById("quick-category-dialog");
    const openButton = document.getElementById("open-category-dialog");
    const closeButton = document.getElementById("close-category-dialog");
    const form = document.getElementById("quick-category-form");
    const nameField = document.getElementById("quick-category-name");
    const categorySelect = document.getElementById("id_category");
    const feedback = document.getElementById("quick-category-feedback");

    if (!dialog || !openButton || !closeButton || !form || !nameField || !categorySelect || !feedback) return;

    openButton.addEventListener("click", () => {
        feedback.textContent = "";
        nameField.value = "";
        dialog.showModal();
        nameField.focus();
    });

    closeButton.addEventListener("click", () => dialog.close());

    form.addEventListener("submit", async (event) => {
        event.preventDefault();
        feedback.textContent = "Enregistrement…";
        feedback.classList.remove("error");

        try {
            const response = await fetch(form.action, {
                method: "POST",
                headers: { "X-Requested-With": "XMLHttpRequest" },
                body: new URLSearchParams(new FormData(form)),
                credentials: "same-origin",
            });
            const data = await response.json();
            if (!response.ok) throw new Error(data.error || "Impossible d’enregistrer la catégorie.");

            let option = Array.from(categorySelect.options).find((item) => item.value === String(data.id));
            if (!option) {
                option = new Option(data.name, data.id);
                categorySelect.add(option);
            }
            categorySelect.value = String(data.id);
            categorySelect.dispatchEvent(new Event("change", { bubbles: true }));
            dialog.close();
        } catch (error) {
            feedback.textContent = error.message || "Une erreur est survenue. Réessaie.";
            feedback.classList.add("error");
        }
    });
});
