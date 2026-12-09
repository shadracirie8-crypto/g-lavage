document.addEventListener("DOMContentLoaded", () => {
    const pricesElement = document.getElementById("wash-service-prices");
    const serviceField = document.getElementById("id_service");
    const commissionField = document.getElementById("id_commission_amount");
    const priceOutput = document.getElementById("wash-service-price");
    const commissionOutput = document.getElementById("wash-commission-preview");
    const netOutput = document.getElementById("wash-net-preview");

    if (!pricesElement || !serviceField || !commissionField) return;

    const prices = JSON.parse(pricesElement.textContent);
    const formatter = new Intl.NumberFormat("fr-FR", { maximumFractionDigits: 2 });

    function toMinorUnits(value) {
        const [whole = "0", fraction = ""] = String(value || "0").replace(",", ".").split(".");
        const cents = (fraction + "00").slice(0, 2);
        return Number(whole || 0) * 100 + Number(cents);
    }

    function formatAmount(minorUnits) {
        return formatter.format(minorUnits / 100);
    }

    function updateAmounts() {
        const servicePrice = prices[serviceField.value];
        const commission = commissionField.value;

        if (!servicePrice) {
            priceOutput.textContent = "—";
            commissionOutput.textContent = commission ? formatAmount(toMinorUnits(commission)) : "—";
            netOutput.textContent = "—";
            return;
        }

        const priceCents = toMinorUnits(servicePrice);
        const commissionCents = toMinorUnits(commission);
        priceOutput.textContent = formatAmount(priceCents);
        commissionOutput.textContent = commission ? formatAmount(commissionCents) : "—";
        netOutput.textContent = formatAmount(priceCents - commissionCents);
    }

    serviceField.addEventListener("change", updateAmounts);
    commissionField.addEventListener("input", updateAmounts);
    updateAmounts();
});
