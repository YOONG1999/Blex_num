const country = document.querySelector("#country");
const available = document.querySelector("#available");
const mine = document.querySelector("#mine");
const notice = document.querySelector("#notice");
const searchButton = document.querySelector("#search");
const modal = document.querySelector("#confirm");
const confirmNumber = document.querySelector("#confirm-number");
let pendingNumber = null;
let messageTimer = null;

async function api(path, options = {}) {
    const response = await fetch(path, {
        credentials: "same-origin",
        headers: {"Content-Type": "application/json", ...(options.headers || {})},
        ...options
    });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(data.detail || "No se pudo completar la solicitud.");
    return data;
}

function setNotice(message, error = false) {
    notice.textContent = message;
    notice.style.color = error ? "#ff8585" : "";
}

function escapeHtml(value) {
    return String(value ?? "").replace(/[&<>"']/g, char => ({
        "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
    })[char]);
}

async function loadCountries() {
    const items = await api("/api/countries");
    country.innerHTML = items.map(item =>
        `<option value="${escapeHtml(item.code)}">${escapeHtml(item.name)} (${escapeHtml(item.dial_code)})</option>`
    ).join("");
}

async function searchNumbers() {
    searchButton.disabled = true;
    available.className = "empty";
    available.textContent = "Buscando disponibilidad...";
    try {
        const items = await api(`/api/numbers/available?country=${encodeURIComponent(country.value)}`);
        document.querySelector("#count").textContent = `${items.length} DISPONIBLES`;
        if (!items.length) {
            available.className = "empty";
            available.textContent = "No hay números disponibles para este país en este momento.";
            return;
        }
        available.className = "";
        available.innerHTML = items.map(item => {
            const cost = item.price ? `${escapeHtml(item.price)} ${escapeHtml(item.currency || "USD")}` : "Precio no informado";
            return `<div class="number-row"><div><strong>${escapeHtml(item.phone_number)}</strong><small>${cost} · ${escapeHtml(item.number_type || "local")}</small></div><button class="mini reserve" data-number="${escapeHtml(item.phone_number)}">RESERVAR</button></div>`;
        }).join("");
        available.querySelectorAll(".reserve").forEach(button => {
            button.addEventListener("click", () => openConfirmation(button.dataset.number));
        });
        setNotice("El precio mostrado es el informado por Telnyx. La compra puede generar cargos.");
    } catch (error) {
        available.className = "empty";
        available.textContent = error.message;
        setNotice(error.message, true);
    } finally {
        searchButton.disabled = false;
    }
}

function openConfirmation(number) {
    pendingNumber = number;
    confirmNumber.textContent = number;
    modal.classList.remove("hidden");
}

function closeConfirmation() {
    modal.classList.add("hidden");
    pendingNumber = null;
}

async function reserveNumber() {
    if (!pendingNumber) return;
    const button = document.querySelector("#confirm-buy");
    button.disabled = true;
    button.textContent = "RESERVANDO...";
    try {
        await api("/api/numbers/reserve", {
            method: "POST",
            body: JSON.stringify({phone_number: pendingNumber, country: country.value})
        });
        closeConfirmation();
        setNotice("Número reservado. Ya podés copiarlo y consultar los SMS.");
        await loadMine();
    } catch (error) {
        setNotice(error.message, true);
    } finally {
        button.disabled = false;
        button.textContent = "CONFIRMAR Y RESERVAR";
    }
}

async function copyText(value, button) {
    try {
        await navigator.clipboard.writeText(value);
        const previous = button.textContent;
        button.textContent = "COPIADO";
        setTimeout(() => button.textContent = previous, 1200);
    } catch {
        setNotice("No se pudo copiar automáticamente. Seleccioná el número y copialo manualmente.", true);
    }
}

async function loadMessages(numberId, container) {
    try {
        const items = await api(`/api/numbers/${numberId}/messages`);
        container.innerHTML = items.length ? items.map(item => `
            <article class="message">
                <div class="message-head"><span>DE ${escapeHtml(item.sender || "REMITENTE")}</span><span>${new Date(item.received_at).toLocaleString()}</span></div>
                <p>${escapeHtml(item.body)}</p>
                <button class="mini copy-code">COPIAR MENSAJE</button>
            </article>
        `).join("") : `<div class="empty">Esperando SMS...</div>`;
        container.querySelectorAll(".message").forEach((node, index) => {
            node.querySelector(".copy-code").addEventListener("click", event => copyText(items[index].body, event.currentTarget));
        });
    } catch (error) {
        container.textContent = error.message;
    }
}

async function releaseNumber(numberId, button) {
    if (!window.confirm("¿Liberar este número? Telnyx dejará de mantenerlo en tu cuenta.")) return;
    button.disabled = true;
    try {
        await api(`/api/numbers/${numberId}`, {method: "DELETE"});
        setNotice("Número liberado. La facturación futura de ese número debería detenerse según el estado de Telnyx.");
        await loadMine();
    } catch (error) {
        setNotice(error.message, true);
        button.disabled = false;
    }
}

async function loadMine() {
    try {
        const items = await api("/api/numbers/mine");
        if (!items.length) {
            mine.className = "empty";
            mine.textContent = "Todavía no reservaste ningún número.";
            if (messageTimer) clearInterval(messageTimer);
            return;
        }
        mine.className = "";
        mine.innerHTML = items.map(item => `
            <div class="number-row">
                <div><strong>${escapeHtml(item.phone_number)}</strong><small>${escapeHtml(item.country)} · HASTA ${new Date(item.expires_at).toLocaleString()}</small></div>
                <div class="number-actions"><button class="mini copy-number">COPIAR</button><button class="mini show-messages">VER SMS</button><button class="mini release-number">LIBERAR</button></div>
            </div>
            <div class="message-list" id="messages-${item.id}"><div class="empty">Esperando SMS...</div></div>
        `).join("");
        mine.querySelectorAll(".number-row").forEach((row, index) => {
            row.querySelector(".copy-number").addEventListener("click", event => copyText(items[index].phone_number, event.currentTarget));
            row.querySelector(".show-messages").addEventListener("click", () => loadMessages(items[index].id, mine.querySelector(`#messages-${items[index].id}`)));
            row.querySelector(".release-number").addEventListener("click", event => releaseNumber(items[index].id, event.currentTarget));
        });
        if (messageTimer) clearInterval(messageTimer);
        messageTimer = setInterval(() => {
            items.forEach(item => {
                const target = mine.querySelector(`#messages-${item.id}`);
                if (target) loadMessages(item.id, target);
            });
        }, 5000);
    } catch (error) {
        mine.className = "empty";
        mine.textContent = error.message;
    }
}

searchButton.addEventListener("click", searchNumbers);
document.querySelector("#refresh").addEventListener("click", loadMine);
document.querySelector("#confirm-buy").addEventListener("click", reserveNumber);
document.querySelector("#cancel").addEventListener("click", closeConfirmation);
document.querySelector("#close-modal").addEventListener("click", closeConfirmation);
modal.addEventListener("click", event => {
    if (event.target === modal) closeConfirmation();
});

(async function start() {
    try {
        await api("/api/session");
        await loadCountries();
        await loadMine();
    } catch (error) {
        setNotice(error.message, true);
    }
})();
