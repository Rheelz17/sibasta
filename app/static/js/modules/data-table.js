
import { getTransactions } from "../api.js";

import {
    state,
    $,
    escapeHtml,
    formatInteger,
    formatWeight,
    formatPrice,
    formatDate,
    dateRangeFromPeriod,
    showAlert,
    errorMessages
} from "./data-state.js";

// =====================================================
// FILTER COMBOBOX NASABAH
// =====================================================

function setupCustomerFilter() {
    const wrapper = $("cbCustFilter");
    const input = wrapper?.querySelector("input");
    const list = wrapper?.querySelector(".combo-list");

    if (!wrapper || !input || !list) return null;

    let selectedCode = "";

    function renderOptions(keyword = "") {
        const term = keyword.trim().toLocaleLowerCase("id-ID");

        const matches = state.customers.filter((customer) => {
            const searchable = `${customer.kode} ${customer.nama}`
                .toLocaleLowerCase("id-ID");

            return searchable.includes(term);
        });

        const allOption = term
            ? ""
            : '<div class="combo-opt" data-customer-code="">Semua nasabah</div>';

        const customerOptions = matches.map((customer) => `
            <div class="combo-opt"
                 data-customer-code="${escapeHtml(customer.kode)}">
                <span>${escapeHtml(customer.kode)} — ${escapeHtml(customer.nama)}</span>
                <small>${escapeHtml(customer.status || "Aktif")}</small>
            </div>
        `).join("");

        list.innerHTML = (allOption + customerOptions) ||
            '<div class="combo-empty">Nasabah tidak ditemukan.</div>';

        list.hidden = false;
        input.setAttribute("aria-expanded", "true");
    }

    function setAll() {
        selectedCode = "";
        input.value = "Semua nasabah";
        input.dataset.selectedCode = "";
        list.hidden = true;
        input.setAttribute("aria-expanded", "false");
    }

    input.addEventListener("focus", () => {
        renderOptions("");
    });

    input.addEventListener("input", () => {
        selectedCode = "";
        input.dataset.selectedCode = "";
        renderOptions(input.value);
    });

    list.addEventListener("click", (event) => {
        const option = event.target.closest("[data-customer-code]");
        if (!option) return;

        selectedCode = option.dataset.customerCode || "";

        if (!selectedCode) {
            setAll();
        } else {
            const customer = state.customers.find(
                (item) => item.kode === selectedCode
            );

            input.value = customer
                ? `${customer.kode} — ${customer.nama}`
                : selectedCode;

            input.dataset.selectedCode = selectedCode;
            list.hidden = true;
            input.setAttribute("aria-expanded", "false");
        }

        applyFilterControls();
    });

    input.addEventListener("keydown", (event) => {
        if (event.key === "Escape") {
            list.hidden = true;
            input.setAttribute("aria-expanded", "false");
        }

        if (event.key === "Enter" && !list.hidden) {
            const firstOption = list.querySelector("[data-customer-code]");
            if (firstOption) {
                event.preventDefault();
                firstOption.click();
            }
        }
    });

    document.addEventListener("click", (event) => {
        if (!wrapper.contains(event.target)) {
            list.hidden = true;
            input.setAttribute("aria-expanded", "false");
        }
    });

    setAll();

    return {
        getCode: () => selectedCode,
        setAll
    };
}

let customerFilter = null;

// =====================================================
// MEMUAT DATA TRANSAKSI
// =====================================================

export async function loadTransactions() {
    if ($("dataTable")) {
        $("dataTable").innerHTML =
            '<div class="empty-state">Memuat data setoran...</div>';
    }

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
        detail_total: Number(result.pagination?.detail_total || 0),
        total_berat_kg: Number(result.pagination?.total_berat_kg || 0)
    };

    renderTable();
    renderPagination();
    renderSummary();
}

export async function refreshGlobalCounter() {
    const result = await getTransactions({
        page: 1,
        per_page: 1, include_periods: 1
    });

    state.latestDate = result.items[0]?.tanggal;
    const period = $("tablePeriodFilter");
    const value = period.value;
    period.querySelector("optgroup")?.remove();
    if (result.months?.length) {
        const group = document.createElement("optgroup");
        group.label = "Berdasarkan bulan";
        for (const month of result.months) {
            const label = new Date(month + "-01T12:00:00").toLocaleDateString("id-ID", {month:"long",year:"numeric"});
            group.append(new Option(label, "month:" + month));
        }
        period.append(group);
    }
    if (Array.from(period.options).some(o => o.value === value)) period.value = value;
    const pagination = result.pagination || {};

    state.globalCounts.transactions = Number(pagination.total || 0);
    state.globalCounts.details = Number(pagination.detail_total || 0);

    if ($("datasetLabel")) {
        $("datasetLabel").textContent =
            `${formatInteger(state.globalCounts.details)} baris tercatat`;
    }

    if ($("navRowCount")) {
        $("navRowCount").textContent =
            formatInteger(state.globalCounts.details);
    }
}

// =====================================================
// TABEL DATA SETORAN
// =====================================================

function flattenRows() {
    return state.transactions.flatMap((transaction) => (
        (transaction.details || [])
            .filter(detail => !state.filters.category_id || state.filters.category_id === "all" ||
                              detail.kategori_id === Number(state.filters.category_id))
            .map((detail) => ({
            transaction,
            detail
        }))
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
                <div style="margin-top:5px">
                    Tambahkan transaksi untuk mulai mencatat data setoran.
                </div>
            </div>`;
        return;
    }

    const body = rows.map(({ transaction, detail }) => {
        const safeColor = /^#[0-9a-f]{6}$/i.test(detail.warna || "")
            ? detail.warna
            : "#89968e";

        return `
            <tr>
                <td>${formatDate(transaction.tanggal)}</td>

                <td>
                    <strong>${escapeHtml(transaction.id_transaksi)}</strong>
                </td>

                <td>
                    ${escapeHtml(transaction.nama_nasabah || "—")}
                    <div class="small muted">
                        ${escapeHtml(transaction.kode_nasabah || "—")}
                    </div>
                </td>

                <td>
                    <span class="cat-dot"
                          style="background:${safeColor}"></span>
                    ${escapeHtml(detail.kategori_sampah || "—")}

                    ${detail.catatan ? `
                        <div class="small muted transaction-note">
                            ${escapeHtml(detail.catatan)}
                        </div>
                    ` : ""}
                </td>

                <td class="num">
                    ${formatWeight(detail.berat_kg)}
                </td>

                <td class="num">
                    ${formatPrice(detail.harga_per_kg)}
                </td>

                <td class="num">
                    <strong>${formatPrice(detail.nilai_setoran)}</strong>
                </td>

                <td>
                    <div class="icon-actions">
                        <button type="button"
                                class="icon-btn"
                                data-action="edit"
                                data-id="${Number(transaction.id)}"
                                title="Ubah transaksi"
                                aria-label="Ubah transaksi">
                            <svg class="i" aria-hidden="true">
                                <use href="#i-edit"></use>
                            </svg>
                        </button>

                        <button type="button"
                                class="icon-btn del"
                                data-action="delete"
                                data-id="${Number(transaction.id)}"
                                title="Hapus transaksi"
                                aria-label="Hapus transaksi">
                            <svg class="i" aria-hidden="true">
                                <use href="#i-trash"></use>
                            </svg>
                        </button>
                    </div>
                </td>
            </tr>
        `;
    }).join("");

    container.innerHTML = `
        <div class="table-wrap">
            <table>
                <thead>
                    <tr>
                        <th>Tanggal</th>
                        <th>Nomor transaksi</th>
                        <th>Nasabah</th>
                        <th>Jenis sampah</th>
                        <th class="num">Berat</th>
                        <th class="num">Harga/kg</th>
                        <th class="num">Nilai</th>
                        <th>Aksi</th>
                    </tr>
                </thead>
                <tbody>${body}</tbody>
            </table>
        </div>
    `;
}

// =====================================================
// PAGINATION DAN RINGKASAN FILTER
// =====================================================

function renderPagination() {
    const container = $("dataPagination");
    if (!container) return;

    const { page, pages, total } = state.pagination;

    if (!total || !pages) {
        container.innerHTML =
            "<span>Belum ada halaman untuk ditampilkan.</span>";
        return;
    }

    container.innerHTML = `
        <span>
            Halaman ${page} dari ${pages} ·
            ${formatInteger(total)} transaksi
        </span>

        <div class="toolbar">
            <button type="button"
                    class="btn btn-xs"
                    data-page="${page - 1}"
                    ${page <= 1 ? "disabled" : ""}>
                ← Sebelumnya
            </button>

            <button type="button"
                    class="btn btn-xs"
                    data-page="${page + 1}"
                    ${page >= pages ? "disabled" : ""}>
                Berikutnya →
            </button>
        </div>
    `;
}

function renderSummary() {
    const { total, detail_total } = state.pagination;

    const hasFilter = Boolean(
        state.filters.q ||
        state.filters.start_date ||
        state.filters.end_date ||
        state.filters.category_id ||
        state.filters.kode_nasabah
    );

    const label = hasFilter
        ? "Hasil sesuai filter"
        : "Seluruh data tersimpan";

    if ($("filterSummaryStrip")) {
        $("filterSummaryStrip").innerHTML = `
            <span>${label}</span>

            <div class="filter-badges">
                <span>Total berat: <strong>${formatWeight(state.pagination.total_berat_kg)}</strong></span>
                <span>
                    Transaksi:
                    <strong>${formatInteger(total)}</strong>
                </span>

                <span>
                    Rincian:
                    <strong>${formatInteger(detail_total)}</strong>
                </span>
            </div>
        `;
    }

    if ($("dataTableNote")) {
        $("dataTableNote").textContent =
            `Menampilkan ${formatInteger(detail_total)} rincian ` +
            `dari ${formatInteger(total)} transaksi`;
    }

    if ($("dataTableFooter")) {
        $("dataTableFooter").textContent =
            "Satu transaksi dapat memiliki beberapa jenis sampah. " +
            "Tombol ubah dan hapus berlaku untuk satu transaksi beserta seluruh rinciannya.";
    }

    if ($("resetTableFilters")) {
        $("resetTableFilters").style.display =
            hasFilter ? "inline-flex" : "none";
    }
}

// =====================================================
// FILTER DAN PENCARIAN
// =====================================================

function applyFilterControls() {
    const range = dateRangeFromPeriod(
        $("tablePeriodFilter")?.value || "all"
    );

    state.filters = {
        q: $("tableSearch")?.value.trim() || "",
        ...range,
        category_id: $("tableCatFilter")?.value || "",
        kode_nasabah: customerFilter?.getCode() || ""
    };

    state.pagination.page = 1;

    loadTransactions().catch(handleLoadError);
}

function handleLoadError(error) {
    console.error("Gagal memuat transaksi:", error);

    showAlert(
        "globalDataAlert",
        errorMessages(error),
        "error"
    );

    if ($("dataTable")) {
        $("dataTable").innerHTML = `
            <div class="empty-state">
                Data tidak dapat dimuat. Periksa koneksi server,
                lalu coba kembali.
            </div>
        `;
    }
}

function resetFilters() {
    if ($("tableSearch")) $("tableSearch").value = "";
    if ($("tablePeriodFilter")) $("tablePeriodFilter").value = "all";
    if ($("tableCatFilter")) $("tableCatFilter").value = "all";

    customerFilter?.setAll();

    applyFilterControls();
}

// =====================================================
// INISIALISASI EVENT
// =====================================================

export function initDataTable() {
    customerFilter = setupCustomerFilter();

    $("dataTable")?.addEventListener("click", (event) => {
        const button = event.target.closest("[data-action]");
        if (!button) return;

        const id = Number(button.dataset.id);
        if (!id) return;

        if (button.dataset.action === "edit") {
            window.dispatchEvent(
                new CustomEvent("sibasta:edit-transaction", {
                    detail: { id }
                })
            );
        }

        if (button.dataset.action === "delete") {
            window.dispatchEvent(
                new CustomEvent("sibasta:delete-transaction", {
                    detail: { id }
                })
            );
        }
    });

    $("dataPagination")?.addEventListener("click", (event) => {
        const button = event.target.closest("[data-page]");
        if (!button || button.disabled) return;

        const page = Number(button.dataset.page);

        if (
            !Number.isInteger(page) ||
            page < 1 ||
            page > state.pagination.pages
        ) {
            return;
        }

        state.pagination.page = page;
        loadTransactions().catch(handleLoadError);
    });

    $("tableSearch")?.addEventListener("input", () => {
        window.clearTimeout(state.searchTimer);

        state.searchTimer = window.setTimeout(
            applyFilterControls,
            350
        );
    });

    $("tablePeriodFilter")?.addEventListener(
        "change",
        applyFilterControls
    );

    $("tableCatFilter")?.addEventListener(
        "change",
        applyFilterControls
    );

    $("resetTableFilters")?.addEventListener(
        "click",
        resetFilters
    );
}
