import {
    importExcel, previewExcel,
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

function previewFile(file, parsed) {
    const container = $("excelUploadedArea");
    if (!container) return;

    const mode = document.querySelector(
        'input[name="importMode"]:checked'
    )?.value || "append";

    const previewRows = parsed.rows.slice(0, MAX_PREVIEW_ROWS);
    const visibleHeaders = parsed.headers;
    const visibleColumnCount = visibleHeaders.length;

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
                        ${previewRows.map((values) => `
                            <tr>
                                ${values.slice(0, visibleColumnCount).map((value) =>
                                    `<td>${escapeHtml(value ?? "—")}</td>`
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
                    Pratinjau file Excel
                </span>
                <h4 style="margin:4px 0 2px;font-size:14px;color:#143e2a">
                    ${escapeHtml(file.name)}
                </h4>
                <div class="small muted">
                    ${(file.size / 1024).toFixed(1)} KB
                    · ${formatInteger(parsed.row_count)} baris data
                    · Sheet Setoran
                    · Mode ${mode === "append" ? "Tambahkan" : "Ganti seluruh data"}
                </div>
            </div>

            <div class="small muted" style="margin-top:10px">
                Nasabah baru: ${parsed.customers_created}. Jenis sampah baru: ${parsed.categories_created}.
            </div>


            ${previewTable}

            <div class="toolbar" style="margin-top:12px;justify-content:flex-end">
                <button type="button" class="btn btn-small" data-action="discard-excel">
                    Pilih File Lain
                </button>
                <button
                    type="button"
                    class="btn btn-primary btn-small"
                    data-action="import-excel"
                    ${!parsed.rows.length ? "disabled" : ""}
                >
                    Proses Impor
                </button>
            </div>
        </div>
    `;

    clearAlert("uploadMessage");
}

let previewRequest = 0;

async function handleFile(file) {
    if (!file) return;

    clearSelectedFile();
    const requestId = previewRequest;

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
        const parsed = await previewExcel(file);
        if (requestId !== previewRequest) return;

        state.selectedFile = file;
        state.preview = parsed;
        previewFile(file, parsed);
    } catch (error) {
        if (requestId !== previewRequest) return;
        showAlert(
            "uploadMessage",
            errorMessages(error),
            "error"
        );

        if ($("pageFile")) $("pageFile").value = "";
    }
}

function clearSelectedFile() {
    previewRequest++;
    state.selectedFile = null;
    state.preview = null;

    if ($("pageFile")) $("pageFile").value = "";

    if ($("excelUploadedArea")) {
        $("excelUploadedArea").style.display = "none";
        $("excelUploadedArea").innerHTML = "";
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
    const button = $("excelUploadedArea")?.querySelector(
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

export function initExcel({ refresh }) {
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

    $("excelUploadedArea")?.addEventListener("click", (event) => {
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