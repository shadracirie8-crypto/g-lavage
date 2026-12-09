(() => {
    const roleSelect = document.querySelector("#id_role");
    const managerFields = document.querySelector("#manager-account-fields");
    const emailInput = document.querySelector("#id_manager_email");
    const passwordInput = document.querySelector("#manager-password-preview");
    const hiddenPassword = document.querySelector("#id_temporary_password");
    const copyButton = document.querySelector("#copy-manager-password");
    if (!roleSelect || !managerFields) return;

    const update = () => {
        const isManager = roleSelect.value === "manager";
        managerFields.hidden = !isManager;
        if (emailInput) emailInput.required = isManager;
        if (passwordInput && hiddenPassword && !passwordInput.value) passwordInput.value = hiddenPassword.value;
    };
    roleSelect.addEventListener("change", update);
    update();

    copyButton?.addEventListener("click", async () => {
        if (!passwordInput) return;
        try {
            await navigator.clipboard.writeText(passwordInput.value);
            copyButton.textContent = "Copié";
            window.setTimeout(() => { copyButton.textContent = "Copier"; }, 1600);
        } catch {
            passwordInput.select();
            document.execCommand("copy");
        }
    });
})();
