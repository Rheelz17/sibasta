
import {
    createTransaction,
    getTransactionById,
    updateTransaction,
    deleteTransaction,
    getNextTransactionCode
} from "../api.js";

import {
    state,
    $,
    escapeHtml,
    formatWeight,
    formatPrice,
    localDateString,
    categoryById,
    categoryOptions,
    notify,
    setBusy,
    showAlert,
    clearAlert,
    errorMessages,
    askConfirmation
} from "./data-state.js";
import { applyCapitalToCreateForm, refreshCapital } from "./capital.js";

// =====================================================
// COMBOBOX NASABAH
// =====================================================

function setupCustomerCombo(containerId, { activeOnly = false } = {}) {
    const wrapper = $(containerId);
    const input = wrapper?.querySelector("input");
    const list = wrapper?.querySelector(".combo-list");

    if (!wrapper || !input || !list) return null;

    let preservedInactiveCode = "";

    function availableCustomers() {
        return state.customers.filter((customer) => (
            customer.status === "Aktif" ||
            (!activeOnly && customer.kode === preservedInactiveCode)
        ));
    }

    function renderOptions(keyword = "") {
        const term = keyword.trim().toLocaleLowerCase("id-ID");

        const matches = availableCustomers().filter((customer) => {
            const searchable = `${customer.kode} ${customer.nama}`
                .toLocaleLowerCase("id-ID");

            return searchable.includes(term);
        });

        if (!matches.length) {
            list.innerHTML = '<div class="combo-empty">Nasabah tidak ditemukan.</div>';
        } else {
            list.innerHTML = matches.map((customer) => `
                <div class="combo-opt"
                     data-customer-code="${escapeHtml(customer.kode)}">
                    <span>${escapeHtml(customer.kode)} — ${escapeHtml(customer.nama)}</span>
                    <small>${escapeHtml(customer.status || "Aktif")}</small>
                </div>
            `).join("");
        }

        list.hidden = false;
        input.setAttribute("aria-expanded", "true");
    }

    function setSelected(code) {
        const customer = state.customers.find(
            (item) => item.kode === code
        );

        preservedInactiveCode = (
            customer && customer.status !== "Aktif"
        ) ? code : "";

        input.value = customer
            ? `${customer.kode} — ${customer.nama}`
            : (code || "");

        input.dataset.selectedCode = code || "";
        list.hidden = true;
        input.setAttribute("aria-expanded", "false");
    }

    function clear() {
        preservedInactiveCode = "";
        input.value = "";
        input.dataset.selectedCode = "";
        list.hidden = true;
        input.setAttribute("aria-expanded", "false");
    }

    input.addEventListener("focus", () => {
        renderOptions("");
    });

    input.addEventListener("input", () => {
        // Ketika teks diubah, pilihan sebelumnya tidak lagi dianggap valid.
        input.dataset.selectedCode = "";
        renderOptions(input.value);
    });

    list.addEventListener("click", (event) => {
        const option = event.target.closest("[data-customer-code]");
        if (!option) return;

        setSelected(option.dataset.customerCode);
    });

    input.addEventListener("keydown", (event) => {
        if (event.key === "Escape") {
            list.hidden = true;
            input.setAttribute("aria-expanded", "false");
            return;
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

    return {
        getCode: () => input.dataset.selectedCode || "",
        setSelected,
        clear
    };
}

let createCustomerCombo = null;
let editCustomerCombo = null;

// =====================================================
// KATEGORI DAN RINCIAN TRANSAKSI
// =====================================================

function categoryOptionsForItem(item = {}) {
    const selectedId = Number(item.kategori_id || 0);

    const isActiveCategory = state.categories.some(
        (category) => Number(category.id) === selectedId
    );

    // Transaksi lama masih boleh mempertahankan kategori nonaktif.
    if (selectedId && !isActiveCategory) {
        const categoryName = item.kategori_sampah || `Kategori #${selectedId}`;

        return `
            <option value="${selectedId}" selected disabled>
                ${escapeHtml(categoryName)} (Nonaktif)
            </option>
            ${categoryOptions("")}
        `;
    }

    return categoryOptions(selectedId || "");
}

function createItemMarkup() {
    return `
        <div class="line" data-transaction-item>
            <div class="form-group">
                <label>Jenis sampah *</label>
                <select class="select" data-field="kategori_id">
                    ${categoryOptions("")}
                </select>
            </div>

            <div class="form-group">
                <label>Berat (kg) *</label>
                <input class="field" type="number"
                       min="0.01" max="10000" step="0.01"
                       data-field="berat_kg"
                       placeholder="Contoh: 2.5">
            </div>

            <div class="form-group">
                <label>Harga/kg (Rp)</label>
                <input class="field" type="number"
                       min="0" max="10000000" step="1"
                       data-field="harga_per_kg"
                       placeholder="Gunakan harga default">
            </div>

            <button type="button"
                    class="icon-btn del"
                    data-action="remove-transaction-item"
                    title="Hapus rincian"
                    aria-label="Hapus rincian">
                ✕
            </button>
        </div>
    `;
}

function editItemMarkup(item = {}) {
    return `
        <div class="cart-box"
             data-transaction-item
             style="margin-bottom:10px">

            <div class="form-grid">
                <div class="form-group">
                    <label>Jenis sampah *</label>
                    <select class="select" data-field="kategori_id">
                        ${categoryOptionsForItem(item)}
                    </select>
                </div>

                <div class="form-group">
                    <label>Berat (kg) *</label>
                    <input class="field" type="number"
                           min="0.01" max="10000" step="0.01"
                           data-field="berat_kg"
                           value="${escapeHtml(item.berat_kg ?? "")}">
                </div>

                <div class="form-group">
                    <label>Harga/kg (Rp)</label>
                    <input class="field" type="number"
                           min="0" max="10000000" step="1"
                           data-field="harga_per_kg"
                           value="${escapeHtml(item.harga_per_kg ?? "")}">
                </div>
            </div>

            <div style="display:flex;justify-content:flex-end;margin-top:8px">
                <button type="button"
                        class="btn btn-xs btn-soft"
                        data-action="remove-transaction-item">
                    Hapus rincian
                </button>
            </div>
        </div>
    `;
}

function renderEditItems(items) {
    const container = $("editItemsContainer");
    if (!container) return;

    container.innerHTML = (items || [])
        .map(editItemMarkup)
        .join("");
}

function applyDefaultPrice(row) {
    const categoryId = Number(
        row.querySelector('[data-field="kategori_id"]')?.value || 0
    );

    const category = categoryById(categoryId);
    const priceInput = row.querySelector('[data-field="harga_per_kg"]');

    if (!priceInput) return;

    priceInput.value = category?.harga_default_per_kg != null
        ? String(category.harga_default_per_kg)
        : "";
}

function collectTransactionItems(containerId, note, { allowHistoricalCategory = false } = {}) {
    const rows = [
        ...document.querySelectorAll(`#${containerId} [data-transaction-item]`)
    ];

    const items = [];
    const errors = [];
    const usedCategories = new Set();

    rows.forEach((row, index) => {
        const get = (field) => (
            row.querySelector(`[data-field="${field}"]`)?.value.trim() || ""
        );

        const categoryId = Number(get("kategori_id"));
        const rawWeight = get("berat_kg");
        const rawPrice = get("harga_per_kg");

        const weight = Number(rawWeight);
        const price = rawPrice === "" ? null : Number(rawPrice);
        const label = `Rincian ${index + 1}`;

        if (!categoryId) {
            errors.push(`${label}: pilih jenis sampah.`);
        } else if (
            !allowHistoricalCategory &&
            !categoryById(categoryId)
        ) {
            errors.push(`${label}: jenis sampah tidak tersedia atau tidak aktif.`);
        }

        if (usedCategories.has(categoryId)) {
            errors.push(`${label}: jenis sampah yang sama tidak boleh berulang.`);
        }
        usedCategories.add(categoryId);

        if (
            rawWeight === "" ||
            !Number.isFinite(weight) ||
            weight <= 0 ||
            weight > 10000
        ) {
            errors.push(`${label}: berat harus lebih dari 0 dan maksimal 10.000 kg.`);
        }

        if (
            price !== null &&
            (
                !Number.isInteger(price) ||
                price < 0 ||
                price > 10000000
            )
        ) {
            errors.push(`${label}: harga harus berupa bilangan bulat 0–10.000.000.`);
        }

        items.push({
            kategori_id: categoryId,
            berat_kg: weight,
            harga_per_kg: price,
            catatan: note
        });
    });

    if (!rows.length) {
        errors.push("Transaksi harus memiliki minimal satu rincian jenis sampah.");
    }

    if (note.length > 120) {
        errors.push("Catatan maksimal 120 karakter.");
    }

    return { items, errors };
}

// =====================================================
// FORM TAMBAH TRANSAKSI
// =====================================================

function resetCreateForm() {
    $("createForm")?.reset();
    clearAlert("createFormError");

    createCustomerCombo?.clear();

    if ($("inDate")) {
        $("inDate").value = localDateString();
        $("inDate").max = localDateString();
    }

    if ($("inTxId")) {
        $("inTxId").value = "";
        $("inTxId").readOnly = true;
        $("inTxId").disabled = false;
    }

    if ($("lineList")) {
        $("lineList").innerHTML = createItemMarkup();
    }
}

async function openCreateModal(event = null) {
    resetCreateForm();
    try {
        await refreshCapital();
    } catch (error) {
        applyCapitalToCreateForm();
    }

    const preselectedCustomer =
        event?.detail?.kode_nasabah || "";

    if (preselectedCustomer) {
        createCustomerCombo?.setSelected(preselectedCustomer);
    }

    const modal = $("createModal");
    const idInput = $("inTxId");

    modal?.classList.add("open");

    if (idInput) {
        idInput.value = "Memuat ID...";
        idInput.disabled = true;
    }

    try {
        const nextCode = await getNextTransactionCode();

        if (modal?.classList.contains("open") && idInput) {
            idInput.value = nextCode;
        }
    } catch (error) {
        showAlert("createFormError", errorMessages(error));
    } finally {
        if (idInput) idInput.disabled = false;
    }

    window.setTimeout(() => {
        $("cbCustIn")?.querySelector("input")?.focus();
    }, 80);
}

function closeCreateModal() {
    $("createModal")?.classList.remove("open");
    resetCreateForm();
}

function readCreateHeader() {
    const value = {
        tanggal: $("inDate")?.value || "",
        id_transaksi: $("inTxId")?.value.trim().toUpperCase() || "",
        kode_nasabah: createCustomerCombo?.getCode() || ""
    };

    const errors = [];

    if (
        !value.tanggal ||
        value.tanggal < "2000-01-01" ||
        value.tanggal > localDateString()
    ) {
        errors.push("Tanggal harus antara 1 Januari 2000 dan hari ini.");
    }

    if (!/^[A-Z0-9_-]{2,20}$/.test(value.id_transaksi)) {
        errors.push("Nomor transaksi tidak valid.");
    }

    if (!value.kode_nasabah) {
        errors.push("Pilih nasabah yang sudah terdaftar dan aktif.");
    }

    return { value, errors };
}

async function submitCreateForm(event, refresh) {
    event.preventDefault();
    clearAlert("createFormError");

    const header = readCreateHeader();
    const note = $("inNote")?.value.trim() || "";

    const detailResult = collectTransactionItems(
        "lineList",
        note
    );

    const errors = [...header.errors, ...detailResult.errors];

    if (errors.length) {
        showAlert("createFormError", errors);
        return;
    }

    const button = $("createForm")?.querySelector('button[type="submit"]');

    try {
        setBusy(button, true, "Menyimpan...");

        await createTransaction({
            ...header.value,
            items: detailResult.items
        });

        closeCreateModal();
        await refresh("Transaksi berhasil dicatat.");
    } catch (error) {
        showAlert("createFormError", errorMessages(error));
    } finally {
        setBusy(button, false);
        applyCapitalToCreateForm();
    }
}

// =====================================================
// FORM EDIT TRANSAKSI
// =====================================================

async function openEditModal(id) {
    clearAlert("editFormError");

    try {
        const transaction = await getTransactionById(id);

        state.editTransaction = transaction;

        $("editRowId").value = String(transaction.id);
        $("editDate").value = transaction.tanggal || "";
        $("editDate").max = localDateString();
        $("editTxId").value = transaction.id_transaksi || "";

        editCustomerCombo?.setSelected(
            transaction.kode_nasabah || ""
        );

        const details = transaction.details || [];

        $("editNote").value = details[0]?.catatan || "";

        renderEditItems(details);

        $("editModal")?.classList.add("open");
    } catch (error) {
        notify(error.message || "Detail transaksi gagal dimuat.");
    }
}

function closeEditModal() {
    $("editModal")?.classList.remove("open");
    $("editForm")?.reset();

    state.editTransaction = null;
    clearAlert("editFormError");
    editCustomerCombo?.clear();
}

async function submitEditForm(event, refresh) {
    event.preventDefault();
    clearAlert("editFormError");

    const id = Number($("editRowId")?.value);
    const tanggal = $("editDate")?.value || "";
    const idTransaksi = $("editTxId")?.value.trim().toUpperCase() || "";
    const kodeNasabah = editCustomerCombo?.getCode() || "";
    const note = $("editNote")?.value.trim() || "";

    const errors = [];

    if (!id) errors.push("ID internal transaksi tidak ditemukan.");

    if (
        !tanggal ||
        tanggal < "2000-01-01" ||
        tanggal > localDateString()
    ) {
        errors.push("Tanggal transaksi tidak valid.");
    }

    if (!/^[A-Z0-9_-]{2,20}$/.test(idTransaksi)) {
        errors.push("Nomor transaksi tidak valid.");
    }

    if (!kodeNasabah) {
        errors.push("Pilih nasabah.");
    }

    const detailResult = collectTransactionItems(
        "editItemsContainer",
        note,
        { allowHistoricalCategory: true }
    );

    errors.push(...detailResult.errors);

    if (errors.length) {
        showAlert("editFormError", errors);
        return;
    }

    const button = $("editForm")?.querySelector('button[type="submit"]');

    try {
        setBusy(button, true, "Menyimpan...");

        await updateTransaction(id, {
            tanggal,
            id_transaksi: idTransaksi,
            kode_nasabah: kodeNasabah,
            items: detailResult.items
        });

        closeEditModal();
        await refresh("Transaksi berhasil diperbarui.");
    } catch (error) {
        showAlert("editFormError", errorMessages(error));
    } finally {
        setBusy(button, false);
    }
}

// =====================================================
// HAPUS TRANSAKSI
// =====================================================

async function confirmDelete(id, refresh) {
    const transaction = state.transactions.find(
        (item) => Number(item.id) === Number(id)
    );

    const code = transaction?.id_transaksi || `ID ${id}`;

    const accepted = await askConfirmation({
        title: "Hapus Transaksi",
        message: `Hapus transaksi ${code} beserta seluruh rincian kategorinya? Tindakan ini tidak dapat dibatalkan.`,
        confirmText: "Ya, Hapus Transaksi"
    });

    if (!accepted) return;

    try {
        await deleteTransaction(id);
        await refresh(`Transaksi ${code} berhasil dihapus.`);
    } catch (error) {
        notify(error.message || "Transaksi gagal dihapus.");
    }
}

// =====================================================
// INISIALISASI EVENT
// =====================================================

export function initTransactionForms({ refresh }) {
    createCustomerCombo = setupCustomerCombo(
        "cbCustIn",
        { activeOnly: true }
    );

    editCustomerCombo = setupCustomerCombo(
        "cbCustEdit",
        { activeOnly: false }
    );

    // Tambah transaksi
    $("openCreateModalBtn")?.addEventListener("click", openCreateModal);
    $("closeCreateModal")?.addEventListener("click", closeCreateModal);
    $("cancelCreateBtn")?.addEventListener("click", closeCreateModal);

    $("createModal")?.addEventListener("click", (event) => {
        if (event.target === $("createModal")) closeCreateModal();
    });

    $("createForm")?.addEventListener("submit", (event) => {
        submitCreateForm(event, refresh);
    });

    $("addLineBtn")?.addEventListener("click", () => {
        $("lineList")?.insertAdjacentHTML(
            "beforeend",
            createItemMarkup()
        );
    });

    $("lineList")?.addEventListener("change", (event) => {
        if (event.target.matches('[data-field="kategori_id"]')) {
            applyDefaultPrice(event.target.closest("[data-transaction-item]"));
        }
    });

    $("lineList")?.addEventListener("click", (event) => {
        const button = event.target.closest(
            '[data-action="remove-transaction-item"]'
        );

        if (!button) return;

        button.closest("[data-transaction-item]")?.remove();

        if (!$("lineList")?.querySelector("[data-transaction-item]")) {
            $("lineList")?.insertAdjacentHTML(
                "beforeend",
                createItemMarkup()
            );
        }
    });

    // Edit transaksi
    $("closeEditModal")?.addEventListener("click", closeEditModal);
    $("cancelEditBtn")?.addEventListener("click", closeEditModal);

    $("editModal")?.addEventListener("click", (event) => {
        if (event.target === $("editModal")) closeEditModal();
    });

    $("editForm")?.addEventListener("submit", (event) => {
        submitEditForm(event, refresh);
    });

    $("addEditItemBtn")?.addEventListener("click", () => {
        $("editItemsContainer")?.insertAdjacentHTML(
            "beforeend",
            editItemMarkup()
        );
    });

    $("editItemsContainer")?.addEventListener("click", (event) => {
        const button = event.target.closest(
            '[data-action="remove-transaction-item"]'
        );

        button?.closest("[data-transaction-item]")?.remove();
    });

    // Event dari tabel dan navigasi
    window.addEventListener(
        "sibasta:open-create",
        (event) => openCreateModal(event)
    );
    
    window.addEventListener("sibasta:edit-transaction", (event) => {
        openEditModal(event.detail.id);
    });

    window.addEventListener("sibasta:delete-transaction", (event) => {
        confirmDelete(event.detail.id, refresh);
    });

    document.addEventListener("keydown", (event) => {
        if (event.key !== "Escape") return;

        if ($("editModal")?.classList.contains("open")) {
            closeEditModal();
        }

        if ($("createModal")?.classList.contains("open")) {
            closeCreateModal();
        }
    });
}
