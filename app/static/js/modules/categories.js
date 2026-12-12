
import {
    getCategories,
    createCategory,
    updateCategory,
    deleteCategory
} from "../api.js";

import {
    $,
    escapeHtml,
    formatInteger,
    formatWeight,
    formatPrice,
    showAlert,
    clearAlert,
    errorMessages,
    setBusy,
    askConfirmation
} from "./data-state.js";

let categories = [];
let editingId = null;
let notifyUser = (message) => console.log(message);

const CATEGORY_COLORS = [
    "#2f7fbf",
    "#b5782c",
    "#6b7b8c",
    "#2f9a92",
    "#8a877d",
    "#a4527a",
    "#7a8f2e",
    "#c0603a"
];


// =====================================================
// RENDER TABEL KATEGORI
// =====================================================

function renderCategories() {
    const keyword = $("catSearch").value
        .trim()
        .toLocaleLowerCase("id-ID");

    const status = $("catStatus").value;

    const filtered = categories.filter((category) => {
        const matchesName = category.nama
            .toLocaleLowerCase("id-ID")
            .includes(keyword);

        const matchesStatus = (
            status === "all" ||
            category.status === status
        );

        return matchesName && matchesStatus;
    });

    const container = $("catTable");

    if (!filtered.length) {
        container.innerHTML = `
            <div class="empty-state">
                ${
                    categories.length
                        ? "Tidak ada jenis sampah yang sesuai dengan filter."
                        : "Belum ada jenis sampah. Klik Tambah jenis sampah untuk membuat kategori pertama."
                }
            </div>
        `;
        return;
    }

    const rows = filtered.map((category) => {
        const color = /^#[0-9a-f]{6}$/i.test(category.warna || "")
            ? category.warna
            : "#89968e";

        const statusClass = category.status === "Aktif"
            ? "pill-green"
            : "pill-gray";

        return `
            <tr>
                <td>
                    <span class="cat-dot"
                          style="background:${color}"></span>
                    <strong>${escapeHtml(category.nama)}</strong>
                </td>

                <td class="num">
                    ${formatPrice(category.harga_default_per_kg)}
                    <div class="small muted">per kg</div>
                </td>

                <td class="num">
                    ${formatWeight(category.total_berat_kg)}
                </td>

                <td class="num">
                    ${formatInteger(category.jumlah_rincian)}
                    rincian
                </td>

                <td>
                    <span class="pill ${statusClass}">
                        ${escapeHtml(category.status)}
                    </span>
                </td>

                <td class="admin-only">
                    <div class="icon-actions">
                        <button type="button"
                                class="icon-btn"
                                title="Ubah jenis sampah"
                                aria-label="Ubah jenis sampah"
                                data-action="edit"
                                data-id="${Number(category.id)}">
                            <svg class="i" aria-hidden="true">
                                <use href="#i-edit"/>
                            </svg>
                        </button>

                        <button type="button"
                                class="icon-btn del"
                                title="Hapus jenis sampah"
                                aria-label="Hapus jenis sampah"
                                data-action="delete"
                                data-id="${Number(category.id)}">
                            <svg class="i" aria-hidden="true">
                                <use href="#i-trash"/>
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
                        <th>Jenis sampah</th>
                        <th class="num">Harga</th>
                        <th class="num">Terkumpul</th>
                        <th class="num">Dipakai</th>
                        <th>Status</th>
                        <th class="admin-only">Aksi</th>
                    </tr>
                </thead>
                <tbody>${rows}</tbody>
            </table>
        </div>
    `;
}


// =====================================================
// LOAD DATA
// =====================================================

async function loadCategories() {
    $("catTable").innerHTML =
        '<div class="empty-state">Memuat jenis sampah...</div>';

    try {
        // status=all diperlukan agar kategori nonaktif
        // tetap dapat dikelola dari halaman ini.
        categories = await getCategories({
            status: "all"
        });

        renderCategories();

    } catch (error) {
        showAlert(
            "catAlert",
            errorMessages(error),
            "error"
        );

        $("catTable").innerHTML =
            '<div class="empty-state">Data jenis sampah gagal dimuat.</div>';
    }
}


// =====================================================
// COLOR SWATCHES
// =====================================================

function renderSwatches(selectedColor) {
    $("caColor").value = selectedColor;

    $("caColorLabel").textContent =
        `Warna terpilih: ${selectedColor}`;

    $("caSwatches").innerHTML = CATEGORY_COLORS.map((color) => `
        <button type="button"
                class="swatch ${color === selectedColor ? "on" : ""}"
                style="background:${color}"
                data-color="${color}"
                aria-label="Pilih warna ${color}"
                aria-pressed="${color === selectedColor}">
        </button>
    `).join("");
}

function getDefaultColor() {
    const used = categories.map(
        (category) => category.warna.toLowerCase()
    );

    return CATEGORY_COLORS.find(
        (color) => !used.includes(color.toLowerCase())
    ) || CATEGORY_COLORS[
        categories.length % CATEGORY_COLORS.length
    ];
}


// =====================================================
// OPEN DAN CLOSE MODAL
// =====================================================

function openCategoryModal(id = null) {
    clearAlert("catFormError");

    $("catForm").reset();
    editingId = id;

    const category = id
        ? categories.find(
            (item) => Number(item.id) === Number(id)
        )
        : null;

    if (id && !category) {
        showAlert(
            "catAlert",
            "Jenis sampah tidak ditemukan. Muat ulang halaman.",
            "error"
        );
        return;
    }

    $("catModalTitle").textContent = category
        ? "Ubah jenis sampah"
        : "Tambah jenis sampah";

    $("caNama").value = category?.nama || "";

    $("caHarga").value = category
        ? category.harga_default_per_kg
        : "";

    $("caStatus").value = category?.status || "Aktif";

    renderSwatches(
        category?.warna || getDefaultColor()
    );

    $("catModal").classList.add("open");
    window.setTimeout(() => $("caNama").focus(), 80);
}

function closeCategoryModal() {
    $("catModal").classList.remove("open");
    $("catForm").reset();

    editingId = null;

    clearAlert("catFormError");
}


// =====================================================
// VALIDASI FORM
// =====================================================

function validateCategoryForm() {
    const errors = [];

    const nama = $("caNama").value
        .trim()
        .replace(/\s+/g, " ");

    const rawPrice = $("caHarga").value;
    const harga = Number(rawPrice);

    const warna = $("caColor").value;
    const status = $("caStatus").value;

    if (!nama) {
        errors.push("Nama jenis sampah wajib diisi.");
    } else if (nama.length > 80) {
        errors.push("Nama jenis sampah maksimal 80 karakter.");
    }

    if (
        rawPrice === "" ||
        !Number.isFinite(harga) ||
        !Number.isInteger(harga) ||
        harga < 0 ||
        harga > 10000000
    ) {
        errors.push(
            "Harga per kg harus berupa bilangan bulat 0 sampai 10.000.000."
        );
    }

    if (!CATEGORY_COLORS.includes(warna)) {
        errors.push("Pilih warna dari palet yang tersedia.");
    }

    if (!["Aktif", "Nonaktif"].includes(status)) {
        errors.push("Status kategori tidak valid.");
    }

    return {
        valid: errors.length === 0,
        errors,
        payload: {
            nama,
            harga_default_per_kg: harga,
            warna,
            status
        }
    };
}


// =====================================================
// CREATE DAN UPDATE
// =====================================================

async function submitCategoryForm(event) {
    event.preventDefault();
    clearAlert("catFormError");

    const result = validateCategoryForm();

    if (!result.valid) {
        showAlert("catFormError", result.errors);
        return;
    }

    const button = $("saveCategoryBtn");

    try {
        setBusy(button, true, "Menyimpan...");

        if (editingId !== null) {
            await updateCategory(editingId, result.payload);

            notifyUser(
                "Jenis sampah berhasil diperbarui. Harga baru berlaku untuk transaksi berikutnya."
            );
        } else {
            const created = await createCategory(result.payload);

            notifyUser(
                `Jenis sampah ${created.nama} berhasil ditambahkan.`
            );
        }

        closeCategoryModal();

        await loadCategories();
        notifyMasterDataChanged();

    } catch (error) {
        showAlert(
            "catFormError",
            errorMessages(error)
        );
    } finally {
        setBusy(button, false);
    }
}


// =====================================================
// DELETE CATEGORY
// =====================================================

async function removeCategory(id) {
    const category = categories.find(
        (item) => Number(item.id) === Number(id)
    );

    if (!category) return;

    const accepted = await askConfirmation({
        title: "Hapus jenis sampah",
        message:
            `Hapus jenis sampah ${category.nama}? ` +
            "Kategori hanya dapat dihapus jika belum pernah dipakai dalam rincian setoran.",
        confirmText: "Hapus jenis sampah"
    });

    if (!accepted) return;

    try {
        await deleteCategory(id);

        notifyUser(
            `Jenis sampah ${category.nama} berhasil dihapus.`
        );

        await loadCategories();
        notifyMasterDataChanged();

    } catch (error) {
        showAlert(
            "catAlert",
            errorMessages(error),
            error.status === 409 ? "warning" : "error"
        );
    }
}


// =====================================================
// SINKRONISASI MASTER DATA
// =====================================================

function notifyMasterDataChanged() {
    window.dispatchEvent(
        new Event("sibasta:master-data-changed")
    );

    window.dispatchEvent(
        new Event("sibasta:data-changed")
    );
}


// =====================================================
// INITIALIZE
// =====================================================

export function initCategories({ notify } = {}) {
    if (typeof notify === "function") {
        notifyUser = notify;
    }

    $("addCatBtn")?.addEventListener("click", () => {
        openCategoryModal();
    });

    $("catForm")?.addEventListener(
        "submit",
        submitCategoryForm
    );

    $("caSwatches")?.addEventListener("click", (event) => {
        const button = event.target.closest("[data-color]");
        if (!button) return;

        renderSwatches(button.dataset.color);
    });

    $("catSearch")?.addEventListener("input", renderCategories);
    $("catStatus")?.addEventListener("change", renderCategories);

    $("catTable")?.addEventListener("click", (event) => {
        const button = event.target.closest("[data-action]");
        if (!button) return;

        const id = Number(button.dataset.id);
        if (!id) return;

        if (button.dataset.action === "edit") {
            openCategoryModal(id);
        }

        if (button.dataset.action === "delete") {
            removeCategory(id);
        }
    });

    document.addEventListener("click", (event) => {
        const closeButton = event.target.closest(
            '[data-close="catModal"]'
        );

        if (closeButton) closeCategoryModal();

        if (event.target === $("catModal")) {
            closeCategoryModal();
        }
    });

    document.addEventListener("keydown", (event) => {
        if (
            event.key === "Escape" &&
            $("catModal")?.classList.contains("open")
        ) {
            closeCategoryModal();
        }
    });

    window.addEventListener("sibasta:navigate", (event) => {
        if (event.detail === "categories") {
            loadCategories();
        }
    });
}
