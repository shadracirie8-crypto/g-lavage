document.addEventListener("DOMContentLoaded", async () => {
    const queue = document.querySelector(".django-alert-queue");
    if (!queue || !window.Swal) return;

    const titleFor = level => ({
        success: "Succès",
        error: "Une erreur est survenue",
        warning: "Attention",
        info: "Information",
    }[level] || "Information");

    for (const item of queue.children) {
        const tags = (item.dataset.level || "").split(/\s+/);
        const level = ["success", "error", "warning", "info"].find(tag => tags.includes(tag)) || "info";
        await window.Swal.fire({
            icon: level,
            title: titleFor(level),
            text: item.textContent.trim(),
            confirmButtonText: "Compris",
        });
    }
});
