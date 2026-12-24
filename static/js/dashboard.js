const API = "/api/v1";

async function getData(path) {
    const response = await fetch(API + path);
    return response.json();
}

function emptyRow(columns, message) {
    return `<tr><td colspan="${columns}" class="empty">${message}</td></tr>`;
}

async function loadDashboard() {
    const products = await getData("/products");
    const batches = await getData("/batches");
    const orders = await getData("/orders");
    const nearExpiry = await getData("/expiry/warnings");
    const reorder = await getData("/reports/reorder");
    const cases = await getData("/discrepancies");

    // product id -> name, so tables can show names instead of ids
    const names = {};
    products.forEach(p => names[p.product_id] = p.name);

    const usableBatches = batches.filter(b =>
        (b.status === "available" || b.status === "near_expiry") && b.quantity_on_hand > 0
    );
    const activeOrders = orders.filter(o => o.status === "active");
    const openCases = cases.filter(c => c.status === "open");

    document.getElementById("total-products").textContent = products.length;
    document.getElementById("total-batches").textContent = usableBatches.length;
    document.getElementById("active-orders").textContent = activeOrders.length;
    document.getElementById("near-expiry-count").textContent = nearExpiry.length;
    document.getElementById("open-cases-count").textContent = openCases.length;

    let rows = "";
    nearExpiry.forEach(b => {
        rows += `<tr>
            <td>${names[b.product_id]}</td>
            <td>${b.lot_number}</td>
            <td>${b.location}</td>
            <td>${b.quantity_on_hand}</td>
            <td>${b.expiry_date}</td>
        </tr>`;
    });
    document.getElementById("near-expiry-table").innerHTML =
        rows || emptyRow(5, "No batches near expiry");

    rows = "";
    reorder.forEach(r => {
        rows += `<tr>
            <td>${r.name}</td>
            <td class="negative">${r.on_hand}</td>
            <td>${r.reorder_level}</td>
        </tr>`;
    });
    document.getElementById("reorder-table").innerHTML =
        rows || emptyRow(3, "Stock levels are fine");

    rows = "";
    openCases.forEach(c => {
        const style = c.variance < 0 ? "negative" : "positive";
        rows += `<tr>
            <td>${names[c.product_id]}</td>
            <td>${c.location}</td>
            <td>${c.expected}</td>
            <td>${c.counted}</td>
            <td class="${style}">${c.variance > 0 ? "+" : ""}${c.variance}</td>
        </tr>`;
    });
    document.getElementById("cases-table").innerHTML =
        rows || emptyRow(5, "No open discrepancies");
}

loadDashboard();