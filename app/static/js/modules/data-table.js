import { getTransactions } from "../api.js";
import {
    state, $, escapeHtml, formatInteger, formatWeight, formatPrice, formatDate,
    dateRangeFromPeriod, showAlert, errorMessages
} from "./data-state.js";

export async function loadTransactions() {
    if ($("dataTable")) $("dataTable").innerHTML = '<div class="empty-state">Memuat data setoran...</div>';

    const result = await getTransactions({
        ...state.filters,
        page: state.pagination.page,
        per_page: state.pagination.per_page
    });

    state.transactions = result.items || [];
    state.pagination = {
        page: Number(result.pagination?.page || 1),
        per_page: Number(result.pagination?.per_page || 10),
        total: Number(result.pagination?.total || 0),
        pages: Number(result.pagination?.pages || 0),
        detail_total: Number(result.pagination?.detail_total || 0)
    };

    renderTable();
    renderPagination();
    renderSummary();
}

export async function refreshGlobalCounter() {
    const result = await getTransactions({ page: 1, per_page: 1 });
    const pagination = result.pagination || {};
    state.globalCounts.transactions = Number(pagination.total || 0);
    state.globalCounts.details = Number(pagination.detail_total || 0);

    $("datasetLabel") && ($("datasetLabel").textContent = `${formatInteger(state.globalCounts.details)} baris tercatat`);
    $("navRowCount") && ($("navRowCount").textContent = formatInteger(state.globalCounts.details));
}

function flattenRows() {
    return state.transactions.flatMap((transaction) => (
        (transaction.details || []).map((detail) => ({ transaction, detail }))
    ));
}

function renderTable() {
    const container = $("dataTable");
    if (!container) return;
    const rows = flattenRows();

    if (!rows.length) {
        container.innerHTML = `
            <div class="empty-state">
                <div style="font-size:28px;margin-bottom:8px">▤</div>
                <strong>Belum ada data setoran</strong>
                <div style="margin-top:5px">Tambahkan transaksi atau impor dataset CSV untuk mulai mencatat.</div>
            </div>`;
        return;
    }

    const body = rows.map(({ transaction, detail }) => `
        <tr>
            <td>${formatDate(transaction.tanggal)}</td>
            <td><strong>${escapeHtml(transaction.id_transaksi)}</strong><div class="small muted">${({csv: "CSV", excel: "Excel", contoh: "Contoh", manual: "Manual"})[transaction.sumber]}</div></td>
            <td>${escapeHtml(transaction.nama_nasabah || "—")}<div class="small muted">${escapeHtml(transaction.kode_nasabah)}</div></td>
            <td><span class="cat-dot" style="background:${/^#[0-9a-f]{6}$/i.test(detail.warna) ? detail.warna : "#89968e"}"></span>${escapeHtml(detail.kategori_sampah)}
                ${detail.catatan ? `<div class="small muted transaction-note">${escapeHtml(detail.catatan)}</div>` : ""}</td>
            <td class="num">${formatWeight(detail.berat_kg)}${detail.jumlah_unit ? `<div class="small muted">${formatInteger(detail.jumlah_unit)} unit</div>` : ""}</td>
            <td class="num">${formatPrice(detail.harga_per_kg)}</td>
            <td class="num"><strong>${formatPrice(detail.harga_per_kg == null ? null : detail.berat_kg * detail.harga_per_kg)}</strong></td>
            <td>
                <div class="icon-actions">
                    <button type="button" class="icon-btn" data-action="edit" data-id="${Number(transaction.id)}" title="Ubah transaksi" aria-label="Ubah transaksi"><svg class="i" aria-hidden="true"><use href="#i-edit"/></svg></button>
                    <button type="button" class="icon-btn del" data-action="delete" data-id="${Number(transaction.id)}" title="Hapus transaksi" aria-label="Hapus transaksi"><svg class="i" aria-hidden="true"><use href="#i-trash"/></svg></button>
                </div>
            </td>
        </tr>`).join("");

    container.innerHTML = `
        <div class="table-wrap">
            <table>
                <thead><tr>
                    <th>Tanggal</th><th>Nomor transaksi</th><th>Nasabah</th><th>Jenis sampah</th>
                    <th class="num">Berat</th><th class="num">Harga/kg</th><th class="num">Nilai</th><th>Aksi</th>
                </tr></thead>
                <tbody>${body}</tbody>
            </table>
        </div>`;
}

function renderPagination() {
    const container = $("dataPagination");
    if (!container) return;
    const { page, pages, total } = state.pagination;

    if (!total || !pages) {
        container.innerHTML = "<span>Belum ada halaman untuk ditampilkan.</span>";
        return;
    }

    container.innerHTML = `
        <span>Halaman ${page} dari ${pages} · ${formatInteger(total)} transaksi</span>
        <div class="toolbar">
            <button type="button" class="btn btn-xs" data-page="${page - 1}" ${page <= 1 ? "disabled" : ""}>← Sebelumnya</button>
            <button type="button" class="btn btn-xs" data-page="${page + 1}" ${page >= pages ? "disabled" : ""}>Berikutnya →</button>
        </div>`;
}

function renderSummary() {
    const { total, detail_total } = state.pagination;
    const hasFilter = Boolean(state.filters.q || state.filters.start_date || state.filters.end_date || state.filters.category_id);
    const label = hasFilter ? "Hasil sesuai filter" : "Seluruh data tersimpan";

    if ($("filterSummaryStrip")) {
        $("filterSummaryStrip").innerHTML = `
            <span>${label}</span>
            <div class="filter-badges">
                <span>Transaksi: <strong>${formatInteger(total)}</strong></span>
                <span>Baris rincian: <strong>${formatInteger(detail_total)}</strong></span>
            </div>`;
    }
    if ($("dataTableNote")) {
        $("dataTableNote").textContent = `Menampilkan ${formatInteger(detail_total)} baris rincian dari ${formatInteger(total)} transaksi`;
    }
    if ($("dataTableFooter")) {
        $("dataTableFooter").textContent = "Satu transaksi dapat memiliki beberapa rincian kategori. Tombol ubah dan hapus berlaku untuk satu transaksi beserta seluruh rinciannya.";
    }
    if ($("resetTableFilters")) {
        $("resetTableFilters").style.display = hasFilter ? "inline-flex" : "none";
    }
}

function applyFilterControls() {
    const range = dateRangeFromPeriod($("tablePeriodFilter")?.value || "all");
    state.filters = {
        q: $("tableSearch")?.value.trim() || "",
        ...range,
        category_id: $("tableCatFilter")?.value || ""
    };
    state.pagination.page = 1;
    loadTransactions().catch(handleLoadError);
}

function handleLoadError(error) {
    console.error("Gagal memuat transaksi:", error);
    showAlert("globalDataAlert", errorMessages(error), "error");
    if ($("dataTable")) {
        $("dataTable").innerHTML = '<div class="empty-state">Data tidak dapat dimuat. Periksa koneksi server, lalu coba kembali.</div>';
    }
}

function resetFilters() {
    if ($("tableSearch")) $("tableSearch").value = "";
    if ($("tablePeriodFilter")) $("tablePeriodFilter").value = "all";
    if ($("tableCatFilter")) $("tableCatFilter").value = "all";
    applyFilterControls();
}

export function initDataTable() {
    $("dataTable")?.addEventListener("click", (event) => {
        const button = event.target.closest("[data-action]");
        if (!button) return;
        const id = Number(button.dataset.id);
        if (!id) return;
        if (button.dataset.action === "edit") {
            window.dispatchEvent(new CustomEvent("sibasta:edit-transaction", { detail: { id } }));
        }
        if (button.dataset.action === "delete") {
            window.dispatchEvent(new CustomEvent("sibasta:delete-transaction", { detail: { id } }));
        }
    });

    $("dataPagination")?.addEventListener("click", (event) => {
        const button = event.target.closest("[data-page]");
        if (!button || button.disabled) return;
        const page = Number(button.dataset.page);
        if (!Number.isInteger(page) || page < 1 || page > state.pagination.pages) return;
        state.pagination.page = page;
        loadTransactions().catch(handleLoadError);
    });

    $("tableSearch")?.addEventListener("input", () => {
        window.clearTimeout(state.searchTimer);
        state.searchTimer = window.setTimeout(applyFilterControls, 350);
    });
    $("tablePeriodFilter")?.addEventListener("change", applyFilterControls);
    $("tableCatFilter")?.addEventListener("change", applyFilterControls);
    $("resetTableFilters")?.addEventListener("click", resetFilters);
}
