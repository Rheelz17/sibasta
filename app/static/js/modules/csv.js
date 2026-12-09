import {
    importExcel,
    exportExcel,
    downloadExcelTemplate
} from "../api.js";

import {
    state,
    $,
    escapeHtml,
    formatInteger,
    setBusy,
    showAlert,
    clearAlert,
    errorMessages,
    askConfirmation,
    notify
} from "./data-state.js";

const MAX_FILE_SIZE = 5 * 1024 * 1024;
const MAX_PREVIEW_ROWS = 5;

const HEADER_ALIASES = {
    tanggal: ["tanggal", "date"],
    id_transaksi: [
        "id_transaksi",
        "nomor_transaksi",
        "transaksi_id",
        "transaction_id",
        "id"
    ],
    kode_nasabah: [
        "kode_nasabah",
        "id_nasabah",
        "nasabah_id",
        "customer_id"
    ],
    nama_nasabah: ["nama_nasabah", "nama", "customer_name"],
    kategori_sampah: [
        "kategori_sampah",
        "jenis_sampah",
        "kategori",
        "jenis",
        "category"
    ],
    berat_kg: ["berat_kg", "berat", "weight_kg", "weight"],
    harga_per_kg: [
        "harga_per_kg",
        "harga_per_kg_rp",
        "harga_kg",
        "harga_per_kilogram",
        "price_per_kg"
    ],
    catatan: ["catatan", "keterangan", "note", "notes"]
};

const REQUIRED_HEADERS = [
    "tanggal",
    "id_transaksi",
    "kode_nasabah",
    "kategori_sampah",
    "berat_kg"
];

function normalizeHeader(value) {
    return String(value ?? "")
        .replace(/^\uFEFF/, "")
        .trim()
        .toLowerCase()
        .replace(/[^a-z0-9]+/g, "_")
        .replace(/^_+|_+$/g, "");
}

function canonicalHeader(value) {
    const normalized = normalizeHeader(value);

    for (const [canonical, aliases] of Object.entries(HEADER_ALIASES)) {
        if (aliases.includes(normalized)) return canonical;
    }

    return normalized;
}

function excelCellToText(value) {
    if (value === null || value === undefined) return "";

    if (value instanceof Date) {
        const year = value.getFullYear();
        const month = String(value.getMonth() + 1).padStart(2, "0");
        const day = String(value.getDate()).padStart(2, "0");
        return `${year}-${month}-${day}`;
    }

    if (typeof value === "object") {
        if ("result" in value) return excelCellToText(value.result);
        if (Array.isArray(value.richText)) {
            return value.richText.map((item) => item.text || "").join("");
        }
        if ("text" in value) return excelCellToText(value.text);
        if ("hyperlink" in value) return String(value.text || value.hyperlink);
        return "";
    }

    return String(value).trim();
}

async function parseExcelFile(file) {
    if (!window.ExcelJS) {
        throw new Error(
            "Library pembaca Excel belum termuat. Periksa koneksi internet, lalu muat ulang halaman."
        );
    }

    const workbook = new window.ExcelJS.Workbook();

    try {
        await workbook.xlsx.load(await file.arrayBuffer());
    } catch {
        throw new Error(
            "File Excel tidak dapat dibaca. Pastikan file berformat .xlsx dan tidak rusak."
        );
    }

    const worksheet = workbook.getWorksheet("Setoran");

    if (!worksheet) {
        throw new Error(
            "Sheet 'Setoran' tidak ditemukan. Gunakan template Excel SIBASTA."
        );
    }

    const headerRow = worksheet.getRow(1);
    const headerCount = headerRow.cellCount;
    const headers = [];

    for (let column = 1; column <= headerCount; column += 1) {
        headers.push(excelCellToText(headerRow.getCell(column).value));
    }

    while (headers.length && !headers[headers.length - 1]) {
        headers.pop();
    }

    if (!headers.length) {
        throw new Error("Header pada sheet 'Setoran' tidak ditemukan.");
    }

    const canonicalHeaders = headers.map(canonicalHeader);

    if (canonicalHeaders.some((header) => !header)) {
        throw new Error("Terdapat nama kolom kosong di antara header Excel.");
    }

    if (new Set(canonicalHeaders).size !== canonicalHeaders.length) {
        throw new Error("Terdapat nama kolom Excel yang duplikat.");
    }

    const unsupported = canonicalHeaders.filter(
        (header) => !Object.hasOwn(HEADER_ALIASES, header)
    );

    if (unsupported.length) {
        throw new Error(
            `Kolom tidak dikenal: ${unsupported.join(", ")}. Gunakan template Excel SIBASTA.`
        );
    }

    const missing = REQUIRED_HEADERS.filter(
        (header) => !canonicalHeaders.includes(header)
    );

    const rows = [];
    for (let rowNumber = 2; rowNumber <= worksheet.rowCount; rowNumber += 1) {
        const row = worksheet.getRow(rowNumber);
        const values = headers.map((_, index) =>
            excelCellToText(row.getCell(index + 1).value)
        );

        if (values.every((value) => !String(value).trim())) continue;

        rows.push({
            rowNumber,
            values
        });
    }

    return {
        headers,
        canonicalHeaders,
        missing,
        rows
    };
}

function previewFile(file, parsed) {
    const container = $("csvUploadedArea");
    if (!container) return;

    const mode = document.querySelector(
        'input[name="importMode"]:checked'
    )?.value || "append";

    const previewRows = parsed.rows.slice(0, MAX_PREVIEW_ROWS);
    const visibleHeaders = parsed.headers.slice(0, 7);
    const visibleColumnCount = visibleHeaders.length;

    const missingMessage = parsed.missing.length
        ? `<div class="alert alert-error">
                <strong>Kolom wajib belum tersedia:</strong>
                ${escapeHtml(parsed.missing.join(", "))}
           </div>`
        : "";

    const previewTable = previewRows.length
        ? `
            <div class="table-wrap" style="margin-top:12px">
                <table>
                    <thead>
                        <tr>
                            ${visibleHeaders.map((header) =>
                                `<th>${escapeHtml(header)}</th>`
                            ).join("")}
                        </tr>
                    </thead>
                    <tbody>
                        ${previewRows.map(({ values }) => `
                            <tr>
                                ${values.slice(0, visibleColumnCount).map((value) =>
                                    `<td>${escapeHtml(value || "â€”")}</td>`
                                ).join("")}
                            </tr>
                        `).join("")}
                    </tbody>
                </table>
            </div>
            <div class="small muted" style="margin-top:6px">
                Menampilkan maksimal ${MAX_PREVIEW_ROWS} baris pertama dari sheet Setoran.
            </div>
        `
        : `
            <div class="empty-state" style="margin-top:12px">
                Belum ada baris data pada sheet Setoran.
            </div>
        `;

    container.style.display = "block";
    container.innerHTML = `
        <div class="uploaded-summary-card">
            <div>
                <span class="pill pill-green" style="margin-bottom:6px">
                    Preview file Excel
                </span>
                <h4 style="margin:4px 0 2px;font-size:14px;color:#143e2a">
                    ${escapeHtml(file.name)}
                </h4>
                <div class="small muted">
                    ${(file.size / 1024).toFixed(1)} KB
                    Â· ${formatInteger(parsed.rows.length)} baris data
                    Â· Sheet Setoran
                    Â· Mode ${mode === "append" ? "Tambahkan" : "Ganti seluruh data"}
                </div>
            </div>

            <div class="small muted" style="margin-top:10px">
                Preview hanya menampilkan sebagian isi workbook. Validasi seluruh data
                dan penyimpanan tetap dilakukan oleh server.
            </div>

            ${missingMessage}
            ${previewTable}

            <div class="toolbar" style="margin-top:12px;justify-content:flex-end">
                <button type="button" class="btn btn-small" data-action="discard-excel">
                    Pilih File Lain
                </button>
                <button
                    type="button"
                    class="btn btn-primary btn-small"
                    data-action="import-excel"
                    ${parsed.missing.length || !parsed.rows.length ? "disabled" : ""}
                >
                    Proses Impor
                </button>
            </div>
        </div>
    `;

    if (parsed.missing.length) {
        showAlert(
            "uploadMessage",
            `Kolom wajib tidak ditemukan: ${parsed.missing.join(", ")}.`,
            "error"
        );
    } else if (!parsed.rows.length) {
        showAlert(
            "uploadMessage",
            "Sheet Setoran belum berisi baris data. Isi data mulai dari baris kedua.",
            "warning"
        );
    } else {
        clearAlert("uploadMessage");
    }
}

async function handleFile(file) {
    if (!file) return;

    clearSelectedFile();

    if (!file.name.toLowerCase().endsWith(".xlsx")) {
        showAlert("uploadMessage", "File harus berformat Excel .xlsx.", "error");
        return;
    }

    if (file.size > MAX_FILE_SIZE) {
        showAlert("uploadMessage", "Ukuran file melebihi batas 5 MB.", "error");
        return;
    }

    if (!file.size) {
        showAlert("uploadMessage", "File Excel kosong.", "error");
        return;
    }

    try {
        const parsed = await parseExcelFile(file);

        state.selectedFile = file;
        state.preview = parsed;
        previewFile(file, parsed);
    } catch (error) {
        showAlert(
            "uploadMessage",
            error.message || "File Excel tidak dapat dibaca.",
            "error"
        );

        if ($("pageFile")) $("pageFile").value = "";
    }
}

function clearSelectedFile() {
    state.selectedFile = null;
    state.preview = null;

    if ($("pageFile")) $("pageFile").value = "";

    if ($("csvUploadedArea")) {
        $("csvUploadedArea").style.display = "none";
        $("csvUploadedArea").innerHTML = "";
    }

    clearAlert("uploadMessage");
}

async function processImport(refresh) {
    if (!state.selectedFile) {
        showAlert("uploadMessage", "Pilih file Excel terlebih dahulu.", "warning");
        return;
    }

    const mode = document.querySelector(
        'input[name="importMode"]:checked'
    )?.value || "append";

    if (mode === "replace") {
        const accepted = await askConfirmation({
            title: "Konfirmasi Ganti Seluruh Data",
            message:
                `Mode Ganti seluruh data akan menghapus seluruh transaksi saat ini ` +
                `dan menggantinya dengan isi file ${state.selectedFile.name}. ` +
                "Pastikan file sudah benar dan data lama telah dicadangkan. Lanjutkan?",
            confirmText: "Ya, Ganti Seluruh Data"
        });

        if (!accepted) return;
    }

    const file = state.selectedFile;
    const button = $("csvUploadedArea")?.querySelector(
        '[data-action="import-excel"]'
    );

    try {
        setBusy(button, true, "Mengimpor...");

        const result = await importExcel(
            file,
            mode,
            mode === "replace"
        );

        clearSelectedFile();

        const messages = [
            `Impor ${mode === "append" ? "Tambahkan" : "Ganti seluruh data"} berhasil.`,
            `${formatInteger(result.transactions_created)} transaksi dibuat.`,
            `${formatInteger(result.details_created)} rincian dibuat.`
        ];

        if (result.customers_created) {
            messages.push(`${formatInteger(result.customers_created)} nasabah baru dibuat.`);
        }

        if (result.categories_created) {
            messages.push(`${formatInteger(result.categories_created)} jenis sampah baru dibuat.`);
        }

        showAlert("uploadMessage", messages, "success");

        // Refresh mencakup transaksi, master data, dan penghitung data.
        await refresh();

        notify("Impor Excel berhasil.");
    } catch (error) {
        showAlert("uploadMessage", errorMessages(error), "error");
    } finally {
        if (button) {
            button.disabled = false;
            button.textContent = "Proses Impor";
        }
    }
}

async function runExport() {
    const params = {
        start_date: state.filters.start_date,
        end_date: state.filters.end_date,
        category_id: state.filters.category_id
    };

    if (state.filters.q) {
        notify(
            "Ekspor mengikuti filter periode dan kategori. Pencarian teks tidak tersedia pada endpoint ekspor."
        );
    }

    const button = $("exportData");

    try {
        setBusy(button, true, "Mengekspor...");
        const filename = await exportExcel(params);
        notify(`File ${filename} berhasil diunduh.`);
    } catch (error) {
        notify(error.message || "Ekspor Excel gagal.");
    } finally {
        setBusy(button, false);
    }
}

export function initCsv({ refresh }) {
    $("chooseFile")?.addEventListener("click", () => $("pageFile")?.click());

    $("pageFile")?.addEventListener("change", async (event) => {
        const file = event.target.files?.[0];
        await handleFile(file);
        event.target.value = "";
    });

    const dropZone = $("dropZone");

    dropZone?.addEventListener("dragover", (event) => {
        event.preventDefault();
        dropZone.classList.add("drag");
    });

    dropZone?.addEventListener("dragleave", () => {
        dropZone.classList.remove("drag");
    });

    dropZone?.addEventListener("drop", async (event) => {
        event.preventDefault();
        dropZone.classList.remove("drag");
        await handleFile(event.dataTransfer?.files?.[0]);
    });

    $("csvUploadedArea")?.addEventListener("click", (event) => {
        const button = event.target.closest("[data-action]");
        if (!button) return;

        if (button.dataset.action === "import-excel") {
            processImport(refresh);
        }

        if (button.dataset.action === "discard-excel") {
            clearSelectedFile();
        }
    });

    document.querySelectorAll('input[name="importMode"]').forEach((radio) => {
        radio.addEventListener("change", () => {
            if (state.selectedFile && state.preview) {
                previewFile(state.selectedFile, state.preview);
            }
        });
    });

    $("downloadTemplate")?.addEventListener("click", async () => {
        const button = $("downloadTemplate");

        try {
            setBusy(button, true, "Menyiapkan template...");
            const filename = await downloadExcelTemplate();
            notify(`Template ${filename} berhasil diunduh.`);
        } catch (error) {
            notify(error.message || "Gagal mengunduh template Excel.");
        } finally {
            setBusy(button, false);
        }
    });

    $("exportData")?.addEventListener("click", runExport);
}