const API_BASE = "/api/v1";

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

    if (!result) {
        throw new ApiError(
            "Server tidak mengembalikan JSON yang diharapkan.",
            response.status,
            "INVALID_RESPONSE"
        );
    }

    return result;
}

function buildQuery(params = {}) {
    const query = new URLSearchParams();

    Object.entries(params).forEach(([key, value]) => {
        if (value !== null && value !== undefined && value !== "" && value !== "all") {
            query.set(key, String(value));
        }
    });

    const value = query.toString();
    return value ? `?${value}` : "";
}

// Kategori aktif untuk dropdown form dan filter.
export async function getCategories() {
    const response = await request("/categories");
    return response.data || [];
}

// Daftar transaksi beserta seluruh rincian.
export async function getTransactions(params = {}) {
    const response = await request(`/transactions${buildQuery(params)}`);
    return response.data;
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

// Upload CSV menggunakan multipart/form-data.
export async function importCSV(file, mode, confirmReplace = false) {
    if (!(file instanceof File)) {
        throw new ApiError("Pilih file CSV terlebih dahulu.", 400, "FILE_REQUIRED");
    }

    if (!file.name.toLowerCase().endsWith(".csv")) {
        throw new ApiError("File harus memiliki ekstensi .csv.", 400, "INVALID_FILE_TYPE");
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
    if (mode === "replace") formData.append("confirm_replace", "true");

    const response = await request("/import/csv", {
        method: "POST",
        body: formData
    });
    return response.data;
}

// Unduh CSV dari backend; filter yang didukung: tanggal dan kategori.
export async function exportCSV(filters = {}) {
    const url = `${API_BASE}/export/csv${buildQuery(filters)}`;
    let response;

    try {
        response = await fetch(url, {
            headers: { Accept: "text/csv, application/json" }
        });
    } catch {
        throw new ApiError("Tidak dapat terhubung ke server SIBASTA.", 0, "NETWORK_ERROR");
    }

    if (!response.ok) {
        const result = await parseJsonResponse(response).catch(() => null);
        const error = result?.error || {};
        throw new ApiError(
            error.message || `Ekspor CSV gagal (HTTP ${response.status}).`,
            response.status,
            error.code || "EXPORT_ERROR",
            error.details || []
        );
    }

    const blob = await response.blob();
    const disposition = response.headers.get("Content-Disposition") || "";
    const filenameMatch = disposition.match(/filename\*?=(?:UTF-8''|\")?([^\";]+)/i);
    const filename = filenameMatch
        ? decodeURIComponent(filenameMatch[1].replace(/"/g, ""))
        : "sibasta_export.csv";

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

export async function getDescriptiveStats(params = {}) {
    const response = await request(`/analytics/descriptive${buildQuery(params)}`);
    return response.data;
}

export async function getTargetProbability(params = {}) {
    const response = await request(`/analytics/probability/target${buildQuery(params)}`);
    return response.data;
}

export async function getConditionalProbability(params = {}) {
    const response = await request(`/analytics/probability/conditional${buildQuery(params)}`);
    return response.data;
}

export async function getBinomialProbability(params = {}) {
    const response = await request(`/analytics/probability/binomial${buildQuery(params)}`);
    return response.data;
}

export async function getReportSummary(params = {}) {
    const response = await request(`/reports/summary${buildQuery(params)}`);
    return response.data;
}