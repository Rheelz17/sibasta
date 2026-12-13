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

const jakartaCalendar = new Intl.DateTimeFormat("en-CA", {
    timeZone: "Asia/Jakarta", year: "numeric", month: "2-digit", day: "2-digit",
});
const calendarDate = value => new Date(`${value}T00:00:00Z`);

export function formatDate(value, options = {day: "numeric", month: "short", year: "numeric"}) {
    if (!value) return "—";
    const date = calendarDate(value);
    return Number.isNaN(date.getTime()) ? "—" : date.toLocaleDateString("id-ID", {timeZone: "UTC", ...options});
}

export function formatDateRange(start, end) {
    if (!start) return end ? `Sampai ${formatDate(end)}` : "—";
    if (!end) return `Sejak ${formatDate(start)}`;
    if (start === end) return formatDate(start);
    const left = start.slice(0, 4) === end.slice(0, 4)
        ? formatDate(start, {day: "numeric", month: "short"}) : formatDate(start);
    return `${left} – ${formatDate(end)}`;
}

export function shiftCalendarDate(value, days) {
    const date = calendarDate(value);
    date.setUTCDate(date.getUTCDate() + days);
    return date.toISOString().slice(0, 10);
}

export function localDateString(date = new Date()) {
    const parts = Object.fromEntries(jakartaCalendar.formatToParts(date).map(part => [part.type, part.value]));
    return `${parts.year}-${parts.month}-${parts.day}`;
}

export function dateRangeFromPeriod(period) {
    if (period.startsWith("month:")) {
        const month = period.slice(6);
        const [year, index] = month.split("-").map(Number);
        const end = new Date(Date.UTC(year, index, 0)).toISOString().slice(0, 10);
        return {start_date: month + "-01", end_date: end};
    }
    if (period !== "7d" && period !== "30d") return {start_date: "", end_date: ""};
    const end = state.latestDate || localDateString();
    return {start_date: shiftCalendarDate(end, period === "7d" ? -7 : -30), end_date: end};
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
