import { importCSV, exportCSV, getNextTransactionCode} from "../api.js";
import {
    state, $, escapeHtml, formatInteger, localDateString, setBusy,
    showAlert, clearAlert, errorMessages, askConfirmation, notify
} from "./data-state.js";

const MAX_FILE_SIZE = 5 * 1024 * 1024;
const REQUIRED_HEADERS = ["tanggal", "id_transaksi", "kategori_sampah", "berat_kg"];

function parseCsv(text) {
    const rows = [];
    let row = [];
    let field = "";
    let quoted = false;

    for (let i = 0; i < text.length; i += 1) {
        const char = text[i];
        if (quoted) {
            if (char === '"' && text[i + 1] === '"') {
                field += '"';
                i += 1;
            } else if (char === '"') quoted = false;
            else field += char;
        } else if (char === '"') quoted = true;
        else if (char === ",") {
            row.push(field);
            field = "";
        } else if (char === "\n" || char === "\r") {
            if (char === "\r" && text[i + 1] === "\n") i += 1;
            row.push(field);
            rows.push(row);
            row = [];
            field = "";
        } else field += char;
    }

    if (quoted) throw new Error("Tanda kutip pada file CSV tidak berpasangan.");
    if (field.length || row.length) {
        row.push(field);
        rows.push(row);
    }
    return rows.filter((values) => values.some((value) => String(value).trim() !== ""));
}

function previewFile(file, parsed) {
    const container = $("csvUploadedArea");
    if (!container) return;

    const missing = REQUIRED_HEADERS.filter((header) => !parsed.headers.includes(header));
    const mode = document.querySelector('input[name="importMode"]:checked')?.value || "append";
    const previewRows = parsed.rows.slice(0, 5);

    container.style.display = "block";
    container.innerHTML = `
        <div class="uploaded-summary-card">
            <div>
                <span class="pill pill-green" style="margin-bottom:6px">Preview file CSV</span>
                <h4 style="margin:4px 0 2px;font-size:14px;color:#143e2a">${escapeHtml(file.name)}</h4>
                <div class="small muted">${(file.size / 1024).toFixed(1)} KB · ${formatInteger(parsed.rows.length)} baris data · Mode ${mode}</div>
            </div>
            <div class="small muted" style="margin-top:10px">Preview ini hanya memeriksa struktur awal. Validasi seluruh isi file tetap dilakukan oleh backend.</div>
            ${missing.length ? `<div class="alert alert-error"><strong>Kolom wajib belum tersedia:</strong> ${escapeHtml(missing.join(", "))}</div>` : ""}
            ${previewRows.length ? `
                <div class="table-wrap" style="margin-top:12px"><table>
                    <thead><tr>${parsed.headers.slice(0, 6).map((header) => `<th>${escapeHtml(header)}</th>`).join("")}</tr></thead>
                    <tbody>${previewRows.map((values) => `<tr>${parsed.headers.slice(0, 6).map((_, index) => `<td>${escapeHtml(values[index] || "—")}</td>`).join("")}</tr>`).join("")}</tbody>
                </table></div>
                <div class="small muted" style="margin-top:6px">Menampilkan maksimal 5 baris pertama.</div>` : ""}
            <div class="toolbar" style="margin-top:12px;justify-content:flex-end">
                <button type="button" class="btn btn-small" data-action="discard-csv">Pilih File Lain</button>
                <button type="button" class="btn btn-primary btn-small" data-action="import-csv" ${missing.length || !parsed.rows.length ? "disabled" : ""}>Proses Impor</button>
            </div>
        </div>`;

    if (missing.length) showAlert("uploadMessage", `Kolom wajib tidak ditemukan: ${missing.join(", ")}.`, "error");
    else clearAlert("uploadMessage");
}

async function handleFile(file) {
    if (!file) return;
    clearSelectedFile();

    if (!file.name.toLowerCase().endsWith(".csv")) return showAlert("uploadMessage", "File harus berformat .csv.");
    if (file.size > MAX_FILE_SIZE) return showAlert("uploadMessage", "Ukuran file melebihi batas 5 MB.");
    if (!file.size) return showAlert("uploadMessage", "File CSV kosong.");

    try {
        const rows = parseCsv(await file.text());
        if (!rows.length) throw new Error("File CSV tidak memiliki isi.");
        const headers = rows[0].map((value) => String(value).replace(/^\uFEFF/, "").trim().toLowerCase());
        if (new Set(headers).size !== headers.length) throw new Error("Terdapat nama kolom CSV yang duplikat.");

        state.selectedFile = file;
        state.preview = { headers, rows: rows.slice(1) };
        previewFile(file, state.preview);
    } catch (error) {
        showAlert("uploadMessage", error.message || "File CSV tidak dapat dibaca.");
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
    if (!state.selectedFile) return showAlert("uploadMessage", "Pilih file CSV terlebih dahulu.");
    const mode = document.querySelector('input[name="importMode"]:checked')?.value || "append";

    if (mode === "replace") {
        const accepted = await askConfirmation({
            title: "Konfirmasi Replace Dataset",
            message: `Mode replace akan mengganti seluruh transaksi saat ini dengan isi file ${state.selectedFile.name}. Pastikan file sudah benar dan data lama sudah dicadangkan. Lanjutkan?`,
            confirmText: "Ya, Ganti Seluruh Data"
        });
        if (!accepted) return;
    }

    const file = state.selectedFile;
    const button = $("csvUploadedArea")?.querySelector('[data-action="import-csv"]');
    try {
        setBusy(button, true, "Mengimpor...");
        const result = await importCSV(file, mode, mode === "replace");
        clearSelectedFile();
        showAlert("uploadMessage", [
            `Impor ${mode} berhasil.`,
            `${formatInteger(result.transactions_created)} transaksi dibuat.`,
            `${formatInteger(result.details_created)} rincian dibuat.`
        ], "success");
        await refresh();
        notify("Impor CSV berhasil.");
    } catch (error) {
        showAlert("uploadMessage", errorMessages(error), "error");
    } finally {
        if (button) {
            button.disabled = false;
            button.textContent = "Proses Impor";
        }
    }
}

function csvEscape(value) {
    const text = String(value ?? "");
    return /[",\r\n]/.test(text) ? `"${text.replace(/"/g, '""')}"` : text;
}


async function downloadTemplate() {
    const headers = [
        "tanggal",
        "id_transaksi",
        "kode_nasabah",
        "kategori_sampah",
        "berat_kg",
        "jumlah_unit",
        "harga_per_kg",
        "catatan"
    ];

    const categories = state.categories.slice(0, 2);

    // Meminta ID terbaru dari backend.
    const id = await getNextTransactionCode();

    const rows = categories.map((category, index) => [
        localDateString(),
        id,
        "NS001",
        category.nama,
        index === 0 ? "2.5" : "1.5",
        "",
        "",
        "Contoh rincian — sesuaikan sebelum impor"
    ]);

    const csv = [headers, ...rows]
        .map(row => row.map(csvEscape).join(","))
        .join("\r\n");

    const blob = new Blob(
        ["\uFEFF", csv],
        { type: "text/csv;charset=utf-8" }
    );

    const url = URL.createObjectURL(blob);

    const link = document.createElement("a");
    link.href = url;
    link.download = "template_data_setoran_sibasta.csv";

    document.body.appendChild(link);
    link.click();
    link.remove();

    window.setTimeout(
        () => URL.revokeObjectURL(url),
        1000
    );
}


async function runExport() {
    const params = {
        start_date: state.filters.start_date,
        end_date: state.filters.end_date,
        category_id: state.filters.category_id
    };
    if (state.filters.q) notify("Ekspor mengikuti filter periode dan kategori. Pencarian teks tidak tersedia pada endpoint ekspor.");

    const button = $("exportData");
    try {
        setBusy(button, true, "Mengekspor...");
        const filename = await exportCSV(params);
        notify(`File ${filename} berhasil diunduh.`);
    } catch (error) {
        notify(error.message || "Ekspor CSV gagal.");
    } finally {
        setBusy(button, false);
    }
}

export function initCsv({ refresh }) {
    $("chooseFile")?.addEventListener("click", () => $("pageFile")?.click());
    $("pageFile")?.addEventListener("change", (event) => {
        const file = event.target.files?.[0];
        handleFile(file);
        event.target.value = "";
    });

    const dropZone = $("dropZone");
    dropZone?.addEventListener("dragover", (event) => {
        event.preventDefault();
        dropZone.classList.add("drag");
    });
    dropZone?.addEventListener("dragleave", () => dropZone.classList.remove("drag"));
    dropZone?.addEventListener("drop", (event) => {
        event.preventDefault();
        dropZone.classList.remove("drag");
        handleFile(event.dataTransfer?.files?.[0]);
    });

    $("csvUploadedArea")?.addEventListener("click", (event) => {
        const button = event.target.closest("[data-action]");
        if (button?.dataset.action === "import-csv") processImport(refresh);
        if (button?.dataset.action === "discard-csv") clearSelectedFile();
    });

    document.querySelectorAll('input[name="importMode"]').forEach((radio) => {
        radio.addEventListener("change", () => {
            if (state.selectedFile && state.preview) previewFile(state.selectedFile, state.preview);
        });
    });

    $("downloadTemplate")?.addEventListener("click", async () => {
        const button = $("downloadTemplate");

        try {
            setBusy(button, true, "Menyiapkan template...");

            await downloadTemplate();

            notify("Template CSV berhasil diunduh.");

        } catch (error) {
            notify(error.message || "Gagal membuat template CSV.");

        } finally {
            setBusy(button, false);
        }
    });
    $("exportData")?.addEventListener("click", runExport);
}
