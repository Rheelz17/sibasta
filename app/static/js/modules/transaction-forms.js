import {
    createTransaction, getTransactionById, updateTransaction, deleteTransaction,
    getNextTransactionCode
} from "../api.js";
import {
    state, $, escapeHtml, formatInteger, formatWeight, formatPrice, localDateString,
    categoryById, categoryOptions, notify, setBusy, showAlert, clearAlert,
    errorMessages, askConfirmation
} from "./data-state.js";

function updateCreatePriceHint() {
    const category = categoryById($("inCategory")?.value);
    if ($("inPrice")) {
        $("inPrice").placeholder = category?.harga_default_per_kg !== null && category?.harga_default_per_kg !== undefined
            ? `Acuan ${formatPrice(category.harga_default_per_kg)} — isi jika disetujui`
            : "Isi jika tersedia";
    }
}

function lockCreateHeader(locked) {
    ["inDate", "inTxId", "inCustomer"].forEach((id) => {
        if ($(id)) $(id).disabled = locked;
    });
}

function clearCreateDetailFields() {
    ["inWeight", "inUnits", "inPrice", "inNote"].forEach((id) => {
        if ($(id)) $(id).value = "";
    });
    if ($("inCategory") && state.categories.length) $("inCategory").value = String(state.categories[0].id);
    updateCreatePriceHint();
}

function resetCreateForm() {
    state.createCart = [];
    state.createHeader = null;
    $("createForm")?.reset();
    lockCreateHeader(false);
    if ($("inDate")) {
        $("inDate").value = localDateString();
        $("inDate").max = localDateString();
    }
    if ($("inTxId")) {
        $("inTxId").value = "";
        $("inTxId").readOnly = true;
    }
    if ($("inCategory") && state.categories.length) $("inCategory").value = String(state.categories[0].id);
    updateCreatePriceHint();
    clearAlert("createFormError");
    renderCreateCart();
}

async function openCreateModal() {
    resetCreateForm();
    const modal = $("createModal");
    const idInput = $("inTxId");
    modal?.classList.add("open");

    if (idInput) {
        idInput.value = "Memuat ID...";
        idInput.readOnly = true;
        idInput.disabled = true;
    }

    try {
        const nextCode = await getNextTransactionCode();
        // Jangan mengubah form jika modal sudah ditutup ketika request berlangsung.
        if (modal?.classList.contains("open") && idInput && !state.createHeader) {
            idInput.value = nextCode;
        }
    } catch (error) {
        if (idInput) {
            idInput.value = "";
            idInput.readOnly = false;
        }
        showAlert("createFormError", errorMessages(error));
    } finally {
        if (idInput) idInput.disabled = false;
    }

    window.setTimeout(() => $("inWeight")?.focus(), 80);
}

function closeCreateModal() {
    $("createModal")?.classList.remove("open");
    resetCreateForm();
}

function readCreateHeader() {
    const value = {
        tanggal: $("inDate")?.value || "",
        id_transaksi: $("inTxId")?.value.trim().toUpperCase() || "",
        kode_nasabah: $("inCustomer")?.value.trim().toUpperCase() || null
    };
    const errors = [];

    if (!value.tanggal || value.tanggal < "2000-01-01" || value.tanggal > localDateString()) {
        errors.push("Tanggal harus antara 1 Januari 2000 dan hari ini.");
    }
    if (!/^[A-Z0-9_-]{2,20}$/.test(value.id_transaksi)) {
        errors.push("ID transaksi harus 2–20 karakter: A–Z, angka, _ atau -.");
    }
    if (value.kode_nasabah && !/^[A-Z0-9_-]{2,20}$/.test(value.kode_nasabah)) {
        errors.push("Kode nasabah harus 2–20 karakter: A–Z, angka, _ atau -.");
    }
    return { value, errors };
}

function readCreateDetail() {
    const value = {
        kategori_id: Number($("inCategory")?.value || 0),
        berat_kg: Number($("inWeight")?.value),
        jumlah_unit: $("inUnits")?.value.trim() ? Number($("inUnits").value) : null,
        harga_per_kg: $("inPrice")?.value.trim() ? Number($("inPrice").value) : null,
        catatan: $("inNote")?.value.trim() || ""
    };
    const errors = [];

    if (!value.kategori_id || !categoryById(value.kategori_id)) errors.push("Pilih kategori sampah.");
    if (!$("inWeight")?.value.trim() || !Number.isFinite(value.berat_kg) || value.berat_kg <= 0 || value.berat_kg > 10000) {
        errors.push("Berat harus lebih dari 0 dan maksimal 10.000 kg.");
    }
    if (value.jumlah_unit !== null && (!Number.isInteger(value.jumlah_unit) || value.jumlah_unit < 1 || value.jumlah_unit > 100000)) {
        errors.push("Jumlah unit harus bilangan bulat 1–100.000.");
    }
    if (value.harga_per_kg !== null && (!Number.isInteger(value.harga_per_kg) || value.harga_per_kg < 0 || value.harga_per_kg > 10000000)) {
        errors.push("Harga per kg harus bilangan bulat 0–10.000.000.");
    }
    if (value.catatan.length > 120) errors.push("Catatan maksimal 120 karakter.");
    return { value, errors };
}

function hasCreateDetailInput() {
    return ["inWeight", "inUnits", "inPrice", "inNote"].some((id) => Boolean($(id)?.value.trim()));
}

function renderCreateCart() {
    const box = $("txCartBox");
    const title = $("txCartTitle");
    const table = $("txCartTable");
    if (!box || !table) return;
    if (!state.createCart.length) {
        box.style.display = "none";
        table.innerHTML = "";
        return;
    }

    box.style.display = "block";
    const totalWeight = state.createCart.reduce((sum, item) => sum + item.berat_kg, 0);
    if (title) title.textContent = `Rincian ${state.createCart.length} kategori · Total ${formatWeight(totalWeight)}`;
    table.innerHTML = `
        <div class="table-wrap"><table>
            <thead><tr><th>Kategori</th><th>Berat</th><th>Unit</th><th>Harga/kg</th><th>Aksi</th></tr></thead>
            <tbody>${state.createCart.map((item, index) => `
                <tr>
                    <td>${escapeHtml(categoryById(item.kategori_id)?.nama || "—")}</td>
                    <td>${formatWeight(item.berat_kg)}</td>
                    <td>${item.jumlah_unit ?? "—"}</td>
                    <td>${formatPrice(item.harga_per_kg)}</td>
                    <td><button type="button" class="icon-btn del" data-action="remove-create-item" data-index="${index}" aria-label="Hapus rincian">✕</button></td>
                </tr>`).join("")}</tbody>
        </table></div>`;
}

function addCurrentCreateItem() {
    clearAlert("createFormError");
    const header = state.createHeader ? { value: state.createHeader, errors: [] } : readCreateHeader();
    const detail = readCreateDetail();
    const errors = [...header.errors, ...detail.errors];

    if (state.createCart.some((item) => item.kategori_id === detail.value.kategori_id)) {
        errors.push("Kategori yang sama tidak boleh berulang dalam satu transaksi.");
    }
    if (errors.length) return showAlert("createFormError", errors);

    if (!state.createHeader) {
        state.createHeader = header.value;
        lockCreateHeader(true);
    }
    state.createCart.push(detail.value);
    renderCreateCart();
    clearCreateDetailFields();
    notify("Rincian kategori ditambahkan ke transaksi.");
}

async function submitCreateForm(event, refresh) {
    event.preventDefault();
    clearAlert("createFormError");

    const header = state.createHeader ? { value: state.createHeader, errors: [] } : readCreateHeader();
    const items = [...state.createCart];
    const errors = [...header.errors];

    if (hasCreateDetailInput()) {
        const detail = readCreateDetail();
        errors.push(...detail.errors);
        if (!detail.errors.length) {
            if (items.some((item) => item.kategori_id === detail.value.kategori_id)) {
                errors.push("Kategori yang sama tidak boleh berulang dalam satu transaksi.");
            } else items.push(detail.value);
        }
    }
    if (!items.length) errors.push("Tambahkan minimal satu rincian kategori.");
    if (errors.length) return showAlert("createFormError", errors);

    const button = $("createForm")?.querySelector('button[type="submit"]');
    try {
        setBusy(button, true, "Menyimpan...");
        await createTransaction({ ...header.value, items });
        closeCreateModal();
        await refresh("Transaksi berhasil dicatat.");
    } catch (error) {
        showAlert("createFormError", errorMessages(error));
    } finally {
        setBusy(button, false);
    }
}

// Form edit membangun semua detail secara dinamis agar PUT selalu mengirim items lengkap.
function editItemMarkup(item = {}) {
    return `
        <div class="cart-box" data-edit-item style="margin-bottom:10px">
            <div class="form-grid">
                <div class="form-group"><label>Kategori sampah *</label><select class="select" data-field="kategori_id">${categoryOptions(item.kategori_id)}</select></div>
                <div class="form-group"><label>Berat (kg) *</label><input class="field" type="number" min="0.01" max="10000" step="0.01" data-field="berat_kg" value="${escapeHtml(item.berat_kg ?? "")}"></div>
                <div class="form-group"><label>Jumlah unit</label><input class="field" type="number" min="1" max="100000" step="1" data-field="jumlah_unit" value="${escapeHtml(item.jumlah_unit ?? "")}"></div>
                <div class="form-group"><label>Harga/kg (Rp)</label><input class="field" type="number" min="0" max="10000000" step="1" data-field="harga_per_kg" value="${escapeHtml(item.harga_per_kg ?? "")}"></div>
                <div class="form-group" style="grid-column:1/-1"><label>Catatan</label><input class="field" type="text" maxlength="120" data-field="catatan" value="${escapeHtml(item.catatan ?? "")}"></div>
            </div>
            <div style="display:flex;justify-content:flex-end;margin-top:8px"><button type="button" class="btn btn-xs btn-soft" data-action="remove-edit-item">Hapus rincian</button></div>
        </div>`;
}

function renderEditItems(items) {
    if ($("editItemsContainer")) $("editItemsContainer").innerHTML = items.map(editItemMarkup).join("");
}

function collectEditItems() {
    const rows = [...document.querySelectorAll("#editItemsContainer [data-edit-item]")];
    const items = [];
    const errors = [];
    const used = new Set();

    rows.forEach((row, index) => {
        const get = (name) => row.querySelector(`[data-field="${name}"]`)?.value.trim() || "";
        const categoryId = Number(get("kategori_id"));
        const weight = Number(get("berat_kg"));
        const units = get("jumlah_unit") ? Number(get("jumlah_unit")) : null;
        const price = get("harga_per_kg") ? Number(get("harga_per_kg")) : null;
        const note = get("catatan");
        const label = `Rincian ${index + 1}`;

        if (!categoryId || !categoryById(categoryId)) errors.push(`${label}: pilih kategori.`);
        if (used.has(categoryId)) errors.push(`${label}: kategori tidak boleh berulang.`);
        used.add(categoryId);
        if (!get("berat_kg") || !Number.isFinite(weight) || weight <= 0 || weight > 10000) errors.push(`${label}: berat tidak valid.`);
        if (units !== null && (!Number.isInteger(units) || units < 1 || units > 100000)) errors.push(`${label}: jumlah unit harus 1–100.000.`);
        if (price !== null && (!Number.isInteger(price) || price < 0 || price > 10000000)) errors.push(`${label}: harga harus 0–10.000.000.`);
        if (note.length > 120) errors.push(`${label}: catatan maksimal 120 karakter.`);

        items.push({ kategori_id: categoryId, berat_kg: weight, jumlah_unit: units, harga_per_kg: price, catatan: note });
    });

    if (!rows.length) errors.push("Transaksi harus memiliki minimal satu rincian.");
    return { items, errors };
}

async function openEditModal(id) {
    clearAlert("editFormError");
    try {
        const transaction = await getTransactionById(id);
        state.editTransaction = transaction;
        $("editRowId").value = String(transaction.id);
        $("editDate").value = transaction.tanggal || "";
        $("editDate").max = localDateString();
        $("editTxId").value = transaction.id_transaksi || "";
        $("editCustomer").value = transaction.kode_nasabah || "";
        renderEditItems(transaction.details || []);
        $("editModal")?.classList.add("open");
    } catch (error) {
        notify(error.message || "Detail transaksi gagal dimuat.");
    }
}

function closeEditModal() {
    $("editModal")?.classList.remove("open");
    state.editTransaction = null;
    clearAlert("editFormError");
}

async function submitEditForm(event, refresh) {
    event.preventDefault();
    clearAlert("editFormError");

    const id = Number($("editRowId")?.value);
    const tanggal = $("editDate")?.value || "";
    const idTransaksi = $("editTxId")?.value.trim().toUpperCase() || "";
    const kodeNasabah = $("editCustomer")?.value.trim().toUpperCase() || null;
    const errors = [];

    if (!id) errors.push("ID internal transaksi tidak ditemukan.");
    if (!tanggal || tanggal < "2000-01-01" || tanggal > localDateString()) errors.push("Tanggal transaksi tidak valid.");
    if (!/^[A-Z0-9_-]{2,20}$/.test(idTransaksi)) errors.push("ID transaksi tidak valid.");
    if (kodeNasabah && !/^[A-Z0-9_-]{2,20}$/.test(kodeNasabah)) errors.push("Kode nasabah tidak valid.");

    const detailResult = collectEditItems();
    errors.push(...detailResult.errors);
    if (errors.length) return showAlert("editFormError", errors);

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

async function confirmDelete(id, refresh) {
    const transaction = state.transactions.find((item) => Number(item.id) === Number(id));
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

export function initTransactionForms({ refresh }) {
    $("openCreateModalBtn")?.addEventListener("click", openCreateModal);
    $("closeCreateModal")?.addEventListener("click", closeCreateModal);
    $("cancelCreateBtn")?.addEventListener("click", closeCreateModal);
    $("createModal")?.addEventListener("click", (event) => {
        if (event.target === $("createModal")) closeCreateModal();
    });
    $("createForm")?.addEventListener("submit", (event) => submitCreateForm(event, refresh));
    $("addToCartBtn")?.addEventListener("click", addCurrentCreateItem);
    $("clearCartBtn")?.addEventListener("click", () => {
        state.createCart = [];
        state.createHeader = null;
        lockCreateHeader(false);
        clearCreateDetailFields();
        clearAlert("createFormError");
        renderCreateCart();
    });
    $("inCategory")?.addEventListener("change", updateCreatePriceHint);

    $("closeEditModal")?.addEventListener("click", closeEditModal);
    $("cancelEditBtn")?.addEventListener("click", closeEditModal);
    $("editModal")?.addEventListener("click", (event) => {
        if (event.target === $("editModal")) closeEditModal();
    });
    $("editForm")?.addEventListener("submit", (event) => submitEditForm(event, refresh));
    $("addEditItemBtn")?.addEventListener("click", () => $("editItemsContainer")?.insertAdjacentHTML("beforeend", editItemMarkup()));

    $("txCartTable")?.addEventListener("click", (event) => {
        const button = event.target.closest('[data-action="remove-create-item"]');
        if (!button) return;
        state.createCart.splice(Number(button.dataset.index), 1);
        if (!state.createCart.length) {
            state.createHeader = null;
            lockCreateHeader(false);
            clearCreateDetailFields();
        }
        renderCreateCart();
    });

    $("editItemsContainer")?.addEventListener("click", (event) => {
        const button = event.target.closest('[data-action="remove-edit-item"]');
        button?.closest("[data-edit-item]")?.remove();
    });

    window.addEventListener("sibasta:open-create", () => openCreateModal());
    window.addEventListener("sibasta:edit-transaction", (event) => openEditModal(event.detail.id));
    window.addEventListener("sibasta:delete-transaction", (event) => confirmDelete(event.detail.id, refresh));

    document.addEventListener("keydown", (event) => {
        if (event.key !== "Escape") return;
        if ($("editModal")?.classList.contains("open")) closeEditModal();
        if ($("createModal")?.classList.contains("open")) closeCreateModal();
    });
}
