document.addEventListener("DOMContentLoaded", () => {
    const balancesElement = document.getElementById("commission-employee-balances");
    const employeeField = document.getElementById("id_employee");
    const amountField = document.getElementById("id_amount");
    const balanceOutput = document.getElementById("commission-available-balance");

    if (!balancesElement || !employeeField || !amountField || !balanceOutput) return;

    const balances = JSON.parse(balancesElement.textContent);
    const formatter = new Intl.NumberFormat("fr-FR", { maximumFractionDigits: 2 });

    function updateBalance() {
        const balance = balances[employeeField.value];
        if (balance === undefined) {
            balanceOutput.textContent = "Choisis un laveur pour afficher son solde dû.";
            amountField.removeAttribute("max");
            return;
        }
        const amount = Number(balance);
        balanceOutput.textContent = `Solde actuellement dû : ${formatter.format(amount)}`;
        amountField.max = String(amount);
    }

    employeeField.addEventListener("change", updateBalance);
    updateBalance();
});
