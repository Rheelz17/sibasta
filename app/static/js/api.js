const API_BASE = "/api/v1";

function redirectToLogin(response) {
    if (response.status !== 401 || typeof document === "undefined") return;
    const loginUrl = document.querySelector('meta[name="login-url"]')?.content;
    if (loginUrl) window.location.replace(loginUrl);
}

export class ApiError extends Error {
    constructor(message, status = 0, code = "API_ERROR", details = []) {
        super(message);
        this.name = "ApiError";
        this.status = status;
        this.code = code;
        this.details = Array.isArray(details) ? details : [];
    }
}

async function parseJsonResponse(response) {
    const contentType = response.headers.get("content-type") || "";
    if (!contentType.includes("application/json")) return null;

    try {
        return await response.json();
    } catch {
        throw new ApiError(
            "Respons server tidak dapat dibaca.",
            response.status,
            "INVALID_RESPONSE"
        );
    }
}

async function request(endpoint, options = {}) {
    const isFormData = options.body instanceof FormData;
    const headers = new Headers(options.headers || {});
    headers.set("Accept", "application/json");
    if (!["GET", "HEAD", "OPTIONS"].includes((options.method || "GET").toUpperCase())
        && typeof document !== "undefined") {
        const token = document.querySelector('meta[name="csrf-token"]')?.content;
        if (token) headers.set("X-CSRF-Token", token);
    }

    if (options.body && !isFormData) {
        headers.set("Content-Type", "application/json");
    }

    let response;
    try {
        response = await fetch(`${API_BASE}${endpoint}`, {
            ...options,
            headers
        });
    } catch {
        throw new ApiError(
            "Tidak dapat terhubung ke server SIBASTA.",
            0,
            "NETWORK_ERROR"
        );
    }

    redirectToLogin(response);
    const result = await parseJsonResponse(response);

    if (!response.ok || result?.success === false) {
        const error = result?.error || {};
        throw new ApiError(
            error.message || `Permintaan gagal (HTTP ${response.status}).`,
            response.status,
            error.code || "API_ERROR",
            error.details || []
        );
    }

    if (result?.success !== true) {
        throw new ApiError(
            "Server tidak mengembalikan JSON yang diharapkan.",
            response.status,
            "INVALID_RESPONSE"
        );
    }

    return result;
}

function buildQuery(params = {}, includeAllKeys = []) {
    const query = new URLSearchParams();

    Object.entries(params).forEach(([key, value]) => {
        const keepAll = includeAllKeys.includes(key);

        if (
            value !== null &&
            value !== undefined &&
            value !== "" &&
            (value !== "all" || keepAll)
        ) {
            query.set(key, String(value));
        }
    });

    const value = query.toString();
    return value ? `?${value}` : "";
}


export async function getCategories(params = {}) {
    if (typeof params === "string") {
        params = { status: params };
    }

    const response = await request(
        `/categories${buildQuery(params, ["status"])}`
    );

    return response.data || [];
}

export async function getCustomers(params = {}) {
    if (typeof params === "string") {
        params = { status: params };
    }

    const response = await request(
        `/customers${buildQuery(params, ["status"])}`
    );

    return response.data || [];
}

export async function getNextCustomerCode() {
    const response = await request("/customers/next-code");
    return response.data.kode;
}

export async function getCustomerByCode(code) {
    const response = await request(
        `/customers/${encodeURIComponent(code)}`
    );
    return response.data;
}

export async function createCustomer(payload) {
    const response = await request("/customers", {
        method: "POST",
        body: JSON.stringify(payload)
    });
    return response.data;
}

export async function updateCustomer(code, payload) {
    const response = await request(
        `/customers/${encodeURIComponent(code)}`,
        {
            method: "PUT",
            body: JSON.stringify(payload)
        }
    );
    return response.data;
}

export async function getCustomerHistory(code) {
    const response = await request(
        `/customers/${encodeURIComponent(code)}/riwayat`
    );
    return response.data;
}

export async function deleteCustomer(code) {
    const response = await request(
        `/customers/${encodeURIComponent(code)}`,
        { method: "DELETE" }
    );
    return response.data;
}

export async function getCategoryById(id) {
    const response = await request(
        `/categories/${encodeURIComponent(id)}`
    );
    return response.data;
}

export async function createCategory(payload) {
    const response = await request("/categories", {
        method: "POST",
        body: JSON.stringify(payload)
    });
    return response.data;
}

export async function updateCategory(id, payload) {
    const response = await request(
        `/categories/${encodeURIComponent(id)}`,
        {
            method: "PUT",
            body: JSON.stringify(payload)
        }
    );
    return response.data;
}

export async function deleteCategory(id) {
    const response = await request(
        `/categories/${encodeURIComponent(id)}`,
        { method: "DELETE" }
    );
    return response.data;
}


export async function getAnalytics(page, filters, signal) {
    return (await request(`/${page}${buildQuery(filters)}`, {signal})).data;
}

// Statistik deskriptif: unit weekly, transaction, atau item.
export async function getDescriptiveStats(params = {}, signal) {
    const response = await request(`/analytics/descriptive${buildQuery(params)}`, {signal});
    return response.data;
}

export async function getProbability(params = {}, signal) {
    return (await request(`/analytics/probability${buildQuery(params)}`, {signal})).data;
}

export async function getActualAchievement(weekStart) {
    return (await request(`/weekly-targets/achievement${buildQuery({week_start: weekStart})}`)).data;
}

export async function saveWeeklyTargets(targets) {
    return (await request("/weekly-targets", {
        method: "PUT", body: JSON.stringify({targets}),
    })).data;
}

// Ringkasan laporan dari data aktif, statistik mingguan, dan probabilitas.
export async function getReportSummary(params = {}, signal) {
    const response = await request(`/reports/summary${buildQuery(params)}`, {signal});
    return response.data;
}

// Daftar transaksi beserta seluruh rincian.
export async function getTransactions(params = {}) {
    const response = await request(`/transactions${buildQuery(params)}`);
    return response.data;
}

export async function getCapital() {
    const response = await request("/modal");
    return response.data;
}

export async function updateCapital(jumlah) {
    const response = await request("/modal", {
        method: "PUT",
        body: JSON.stringify({ jumlah })
    });
    return response.data;
}

export async function replaceDataset(action) {
    return request("/transactions/dataset", {
        method: "POST", body: JSON.stringify({action, confirm: true})
    });
}

// Saran ID transaksi berikutnya, misalnya TR041.
export async function getNextTransactionCode() {
    const response = await request("/transactions/next-code");
    return response.data.id_transaksi;
}

// Detail transaksi menggunakan primary key internal SQLite.
export async function getTransactionById(id) {
    const response = await request(`/transactions/${encodeURIComponent(id)}`);
    return response.data;
}

export async function createTransaction(payload) {
    const response = await request("/transactions", {
        method: "POST",
        body: JSON.stringify(payload)
    });
    return response.data;
}

export async function updateTransaction(id, payload) {
    const response = await request(`/transactions/${encodeURIComponent(id)}`, {
        method: "PUT",
        body: JSON.stringify(payload)
    });
    return response.data;
}

export async function deleteTransaction(id) {
    const response = await request(`/transactions/${encodeURIComponent(id)}`, {
        method: "DELETE"
    });
    return response.data;
}


// =====================================================
// IMPOR DAN EKSPOR EXCEL
// =====================================================

const EXCEL_MIME =
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet";

const MAX_EXCEL_SIZE = 5 * 1024 * 1024;

export async function previewExcel(file) {
    const body = new FormData();
    body.append("file", file);
    return (await request("/preview/excel", {method: "POST", body})).data;
}

export async function importExcel(file, mode, confirmReplace = false) {
    if (!(file instanceof File)) {
        throw new ApiError("Pilih file Excel terlebih dahulu.", 400, "FILE_REQUIRED");
    }

    if (!file.name.toLowerCase().endsWith(".xlsx")) {
        throw new ApiError("File harus memiliki ekstensi .xlsx.", 400, "INVALID_FILE_TYPE");
    }

    if (file.size > MAX_EXCEL_SIZE) {
        throw new ApiError("Ukuran file melebihi batas 5 MB.", 413, "FILE_TOO_LARGE");
    }

    if (!new Set(["append", "replace"]).has(mode)) {
        throw new ApiError("Mode impor tidak valid.", 400, "INVALID_IMPORT_MODE");
    }

    if (mode === "replace" && confirmReplace !== true) {
        throw new ApiError(
            "Mode replace membutuhkan konfirmasi eksplisit.",
            400,
            "CONFIRMATION_REQUIRED"
        );
    }

    const formData = new FormData();
    formData.append("file", file);
    formData.append("mode", mode);

    if (mode === "replace") {
        formData.append("confirm_replace", "true");
    }

    const response = await request("/import/excel", {
        method: "POST",
        body: formData
    });

    return response.data;
}

async function downloadExcelFile(endpoint, filters = {}, fallbackName) {
    const url = `${API_BASE}${endpoint}${buildQuery(filters)}`;
    let response;

    try {
        response = await fetch(url, {
            headers: {
                Accept: `${EXCEL_MIME}, application/json`
            }
        });
    } catch {
        throw new ApiError(
            "Tidak dapat terhubung ke server SIBASTA.",
            0,
            "NETWORK_ERROR"
        );
    }

    if (!response.ok) {
        redirectToLogin(response);
        const result = await parseJsonResponse(response).catch(() => null);
        const error = result?.error || {};

        throw new ApiError(
            error.message || `Unduhan Excel gagal (HTTP ${response.status}).`,
            response.status,
            error.code || "DOWNLOAD_ERROR",
            error.details || []
        );
    }

    const blob = await response.blob();
    const disposition = response.headers.get("Content-Disposition") || "";
    const filenameMatch = disposition.match(
        /filename\*?=(?:UTF-8''|")?([^";]+)/i
    );

    let filename = fallbackName;

    if (filenameMatch?.[1]) {
        try {
            filename = decodeURIComponent(
                filenameMatch[1].replace(/"/g, "").trim()
            );
        } catch {
            filename = filenameMatch[1].replace(/"/g, "").trim();
        }
    }

    const objectUrl = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = objectUrl;
    link.download = filename;
    document.body.appendChild(link);
    link.click();
    link.remove();

    window.setTimeout(() => URL.revokeObjectURL(objectUrl), 1000);

    return filename;
}

export async function exportExcel(filters = {}) {
    return downloadExcelFile(
        "/export/excel",
        filters,
        "sibasta_export.xlsx"
    );
}

export async function downloadExcelTemplate() {
    return downloadExcelFile(
        "/template/excel",
        {},
        "template_setoran_sibasta.xlsx"
    );
}
