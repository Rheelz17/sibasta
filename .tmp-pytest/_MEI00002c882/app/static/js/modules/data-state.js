export const state = {
    customers: [],
    categories: [],
    transactions: [],
    pagination: { page: 1, per_page: 10, total: 0, pages: 0, detail_total: 0 },
    globalCounts: { transactions: 0, details: 0 },
    filters: { q: "", start_date: "", end_date: "", category_id: "" },
    editTransaction: null,
    selectedFile: null,
    preview: null,
    confirmResolver: null,
    searchTimer: null,
    notify: (message) => console.log(`[SIBASTA] ${message}`)
};

export const $ = (id) => document.getElementById(id);

export function escapeHtml(value) {
    return String(value ?? "").replace(/[&<>"']/g, (char) => ({
        "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
    })[char]);
}

export function formatInteger(value) {
    return Number(value || 0).toLocaleString("id-ID", { maximumFractionDigits: 0 });
}

export function formatWeight(value) {
    return `${Number(value || 0).toLocaleString("id-ID", { maximumFractionDigits: 2 })} kg`;
}

export function formatPrice(value) {
    return value === null || value === undefined || value === ""
        ? "—"
        : `Rp ${formatInteger(value)}`;
}

export function formatDate(value) {
    if (!value) return "—";
    const [year, month, day] = String(value).split("-").map(Number);
    if (!year || !month || !day) return escapeHtml(value);
    return new Date(year, month - 1, day).toLocaleDateString("id-ID", {
        day: "2-digit", month: "short", year: "numeric"
    });
}

export function localDateString(date = new Date()) {
    return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, "0")}-${String(date.getDate()).padStart(2, "0")}`;
}

export function dateRangeFromPeriod(period) {
    if (period.startsWith("month:")) {
        const month = period.slice(6);
        const [year, index] = month.split("-").map(Number);
        return { start_date: month + "-01", end_date: localDateString(new Date(year, index, 0)) };
    }
    if (period !== "7d" && period !== "30d") return { start_date: "", end_date: "" };
    const end = state.latestDate ? new Date(state.latestDate + "T12:00:00") : new Date();
    const start = new Date(end);
    start.setDate(start.getDate() - (period === "7d" ? 7 : 30));
    return { start_date: localDateString(start), end_date: localDateString(end) };
}

export function notify(message) {
    state.notify(message);
}

export function setBusy(button, busy, busyText = "Memproses...") {
    if (!button) return;
    if (busy) {
        button.dataset.originalText = button.textContent;
        button.textContent = busyText;
        button.disabled = true;
    } else {
        button.textContent = button.dataset.originalText || button.textContent;
        button.disabled = false;
        delete button.dataset.originalText;
    }
}

export function showAlert(containerId, messages, type = "error") {
    const container = $(containerId);
    if (!container) return;
    const list = (Array.isArray(messages) ? messages : [messages]).filter(Boolean);
    container.innerHTML = `<div class="alert alert-${type}" role="alert"><ul style="margin:0;padding-left:18px">${list.map((item) => `<li>${escapeHtml(item)}</li>`).join("")}</ul></div>`;
}

export function clearAlert(containerId) {
    if ($(containerId)) $(containerId).innerHTML = "";
}

export function errorMessages(error) {
    if (!error?.details?.length) return [error?.message || "Permintaan gagal."];
    return error.details.map((detail) => {
        const row = detail.row ? `Baris ${detail.row}: ` : "";
        const field = detail.field ? `${detail.field}: ` : "";
        return `${row}${field}${detail.message || JSON.stringify(detail)}`;
    });
}

export function categoryById(id) {
    return state.categories.find((category) => Number(category.id) === Number(id));
}

export function customerByCode(code) {
    return state.customers.find(
        (customer) => customer.kode === code
    );
}

export function activeCustomers() {
    return state.customers.filter(
        (customer) => customer.status === "Aktif"
    );
}

export function categoryOptions(selectedId = "") {
    return '<option value="">Pilih kategori</option>' + state.categories.map((category) => {
        const selected = Number(selectedId) === Number(category.id) ? " selected" : "";
        return `<option value="${Number(category.id)}"${selected}>${escapeHtml(category.nama)}</option>`;
    }).join("");
}

export function bindConfirmModal() {
    const close = (result) => {
        $("confirmModal")?.classList.remove("open");
        const resolve = state.confirmResolver;
        state.confirmResolver = null;
        resolve?.(result);
    };

    $("closeConfirmModal")?.addEventListener("click", () => close(false));
    $("cancelConfirmBtn")?.addEventListener("click", () => close(false));
    $("okConfirmBtn")?.addEventListener("click", () => close(true));
    $("confirmModal")?.addEventListener("click", (event) => {
        if (event.target === $("confirmModal")) close(false);
    });
    document.addEventListener("keydown", (event) => {
        if (event.key === "Escape" && $("confirmModal")?.classList.contains("open")) close(false);
    });
}

export function askConfirmation({ title, message, confirmText = "Ya, Lanjutkan" }) {
    if (!$("confirmModal")) return Promise.resolve(window.confirm(message));
    $("confirmModalTitle").textContent = title;
    $("confirmModalBody").textContent = message;
    $("okConfirmBtn").textContent = confirmText;
    $("confirmModal").classList.add("open");
    return new Promise((resolve) => { state.confirmResolver = resolve; });
}
