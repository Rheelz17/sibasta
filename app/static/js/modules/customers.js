
import {
    getCustomers,
    getNextCustomerCode,
    createCustomer,
    updateCustomer,
    deleteCustomer
} from "../api.js";

import {
    $,
    escapeHtml,
    formatInteger,
    showAlert,
    clearAlert,
    errorMessages,
    setBusy,
    askConfirmation
} from "./data-state.js";

import { navigate } from "./navigation.js";

let customers = [];
let editingCode = null;
let notifyUser = (message) => console.log(message);

const byId = $;
function formatTotalSetor(weight) {
    const value = Number(weight ?? 0);

    return `${(
        Number.isFinite(value) ? value : 0
    ).toLocaleString("id-ID", {
        maximumFractionDigits: 2
    })} kg`;
}

// =====================================================
// RENDER METRIK
// =====================================================

function renderCustomerMetrics() {
    const total = customers.length;
    const active = customers.filter(
        (customer) => customer.status === "Aktif"
    ).length;
    const incomplete = customers.filter(
        (customer) => customer.perlu_dilengkapi
    ).length;

    $("custMetrics").innerHTML = [
        {
            label: "Total nasabah",
            value: total,
            note: "Nasabah terdaftar"
        },
        {
            label: "Nasabah aktif",
            value: active,
            note: "Dapat dipilih untuk setoran baru"
        },
        {
            label: "Perlu dilengkapi",
            value: incomplete,
            note: "Profil dari proses impor"
        }
    ].map((item) => `
        <div class="metric">
            <div class="metric-label">${item.label}</div>
            <div class="metric-value">
                ${formatInteger(item.value)}
            </div>
            <div class="metric-note">${item.note}</div>
        </div>
    `).join("");
}


// =====================================================
// RENDER TABEL
// =====================================================

function renderCustomers() {
    renderCustomerMetrics();

    const keyword = $("custSearch").value
        .trim()
        .toLocaleLowerCase("id-ID");

    const status = $("custStatus").value;

    const filtered = customers.filter((customer) => {
        const matchesStatus = (
            status === "all" ||
            customer.status === status
        );

        const searchable = [
            customer.kode,
            customer.nama,
            customer.alamat,
            customer.telepon
        ].join(" ").toLocaleLowerCase("id-ID");

        return matchesStatus && (
            !keyword || searchable.includes(keyword)
        );
    });

    const container = $("custTable");

    if (!filtered.length) {
        container.innerHTML = `
            <div class="empty-state">
                ${
                    customers.length
                        ? "Tidak ada nasabah yang sesuai dengan pencarian atau filter."
                        : "Belum ada nasabah. Klik Tambah nasabah untuk mendaftarkan nasabah pertama."
                }
            </div>
        `;
        return;
    }

    const rows = filtered.map((customer) => {
        const incompleteBadge = customer.perlu_dilengkapi
            ? '<span class="pill pill-amber">Perlu dilengkapi</span>'
            : "";

        const statusClass = customer.status === "Aktif"
            ? "pill-green"
            : "pill-gray";

        const recordButton = customer.status === "Aktif"
            ? `
                <button type="button"
                        class="btn btn-xs btn-soft"
                        data-action="record"
                        data-code="${escapeHtml(customer.kode)}">
                    Setor
                </button>
            `
            : "";

        return `
            <tr>
                <td>
                    <strong>${escapeHtml(customer.kode)}</strong>
                </td>

                <td>
                    <strong>${escapeHtml(customer.nama)}</strong>
                    ${incompleteBadge}
                </td>

                <td>${escapeHtml(customer.alamat || "—")}</td>

                <td>
                    <strong>${formatTotalSetor(customer.total_setor_kg)}</strong>
                </td>

                <td>${escapeHtml(customer.telepon || "—")}</td>

                <td>
                    <span class="pill ${statusClass}">
                        ${escapeHtml(customer.status)}
                    </span>
                </td>

                <td>
                    <div class="icon-actions">
                        ${recordButton}

                        <button type="button"
                                class="icon-btn"
                                title="Ubah nasabah"
                                aria-label="Ubah nasabah"
                                data-action="edit"
                                data-code="${escapeHtml(customer.kode)}">
                            <svg class="i" aria-hidden="true">
                                <use href="#i-edit"/>
                            </svg>
                        </button>

                        <button type="button"
                                class="icon-btn del"
                                title="Hapus nasabah"
                                aria-label="Hapus nasabah"
                                data-action="delete"
                                data-code="${escapeHtml(customer.kode)}">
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
                        <th>Kode</th>
                        <th>Nama lengkap</th>
                        <th>Alamat</th>
                        <th>Total setor</th>
                        <th>Nomor HP</th>
                        <th>Status</th>
                        <th>Aksi</th>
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

async function loadCustomers() {
    $("custTable").innerHTML =
        '<div class="empty-state">Memuat data nasabah...</div>';

    try {
        customers = await getCustomers({ status: "all" });
        renderCustomers();
    } catch (error) {
        showAlert(
            "custAlert",
            errorMessages(error),
            "error"
        );

        $("custTable").innerHTML =
            '<div class="empty-state">Data nasabah gagal dimuat.</div>';
    }
}


// =====================================================
// OPEN DAN CLOSE MODAL
// =====================================================

async function openCustomerModal(code = null) {
    clearAlert("custFormError");

    const form = $("custForm");
    form.reset();

    editingCode = code;

    const customer = code
        ? customers.find((item) => item.kode === code)
        : null;

    if (code && !customer) {
        showAlert(
            "custAlert",
            "Data nasabah tidak ditemukan. Muat ulang halaman.",
            "error"
        );
        return;
    }

    $("custModalTitle").textContent = customer
        ? "Ubah data nasabah"
        : "Tambah nasabah";

    $("cuKode").value = "";
    $("cuKode").readOnly = Boolean(customer);

    if (customer) {
        $("cuKode").value = customer.kode;
        $("cuNama").value = customer.nama || "";
        $("cuAlamat").value = customer.alamat || "";
        $("cuTelp").value = customer.telepon || "";
        $("cuStatus").value = customer.status || "Aktif";
    } else {
        $("cuStatus").value = "Aktif";

        try {
            $("cuKode").value = await getNextCustomerCode();
        } catch (error) {
            showAlert(
                "custFormError",
                [
                    "Kode otomatis gagal dimuat.",
                    ...errorMessages(error)
                ],
                "warning"
            );
        }
    }

    $("custModal").classList.add("open");
    window.setTimeout(() => $("cuNama").focus(), 80);
}

function closeCustomerModal() {
    $("custModal").classList.remove("open");
    $("custForm").reset();
    $("cuKode").readOnly = false;
    editingCode = null;
    clearAlert("custFormError");
}


// =====================================================
// VALIDATE FORM FRONTEND
// =====================================================

function validateCustomerForm() {
    const errors = [];

    const kode = $("cuKode").value.trim().toUpperCase();
    const nama = $("cuNama").value.trim();
    const telepon = $("cuTelp").value.trim();
    const status = $("cuStatus").value;

    if (!editingCode && !/^[A-Z0-9_-]{2,20}$/.test(kode)) {
        errors.push(
            "Kode nasabah harus 2-20 karakter dan hanya berisi huruf, angka, tanda hubung, atau garis bawah."
        );
    }

    if (!nama) {
        errors.push("Nama nasabah wajib diisi.");
    }

    if (nama.length > 120) {
        errors.push("Nama nasabah maksimal 120 karakter.");
    }

    if (
        telepon &&
        !/^[0-9+\s-]{8,16}$/.test(telepon)
    ) {
        errors.push(
            "Nomor HP tidak valid. Contoh: 0812 3456 7890."
        );
    }

    if (!["Aktif", "Nonaktif"].includes(status)) {
        errors.push("Status nasabah tidak valid.");
    }

    return {
        valid: errors.length === 0,
        errors,
        payload: {
            ...(editingCode ? {} : { kode }),
            nama,
            alamat: $("cuAlamat").value.trim(),
            telepon,
            status
        }
    };
}


// =====================================================
// CREATE DAN UPDATE
// =====================================================

async function submitCustomerForm(event) {
    event.preventDefault();
    clearAlert("custFormError");

    const result = validateCustomerForm();

    if (!result.valid) {
        showAlert(
            "custFormError",
            result.errors
        );
        return;
    }

    const button = $("saveCustomerBtn");

    try {
        setBusy(button, true, "Menyimpan...");

        if (editingCode) {
            await updateCustomer(
                editingCode,
                result.payload
            );
            notifyUser("Data nasabah berhasil diperbarui.");
        } else {
            const created = await createCustomer(
                result.payload
            );
            notifyUser(
                `Nasabah ${created.nama} berhasil ditambahkan.`
            );
        }

        closeCustomerModal();
        await loadCustomers();
        notifyMasterDataChanged();

    } catch (error) {
        showAlert(
            "custFormError",
            errorMessages(error)
        );
    } finally {
        setBusy(button, false);
    }
}


// =====================================================
// DELETE CUSTOMER
// =====================================================

async function removeCustomer(code) {
    const customer = customers.find(
        (item) => item.kode === code
    );

    if (!customer) return;

    const accepted = await askConfirmation({
        title: "Hapus nasabah",
        message:
            `Hapus nasabah ${customer.nama} (${customer.kode})? ` +
            "Data hanya dapat dihapus jika belum pernah digunakan dalam transaksi.",
        confirmText: "Hapus nasabah"
    });

    if (!accepted) return;

    try {
        await deleteCustomer(code);

        notifyUser(
            `Nasabah ${customer.nama} berhasil dihapus.`
        );

        await loadCustomers();
        notifyMasterDataChanged();

    } catch (error) {
        showAlert(
            "custAlert",
            errorMessages(error),
            error.status === 409 ? "warning" : "error"
        );
    }
}


// =====================================================
// QUICK ACTION: CATAT SETORAN
// =====================================================

function recordForCustomer(code) {
    navigate("data");

    window.dispatchEvent(
        new CustomEvent("sibasta:open-create", {
            detail: {
                kode_nasabah: code
            }
        })
    );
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

export function initCustomers({ notify } = {}) {
    if (typeof notify === "function") {
        notifyUser = notify;
    }

    $("addCustBtn")?.addEventListener("click", () => {
        openCustomerModal();
    });

    $("custForm")?.addEventListener(
        "submit",
        submitCustomerForm
    );

    $("custSearch")?.addEventListener("input", renderCustomers);
    $("custStatus")?.addEventListener("change", renderCustomers);

    $("custTable")?.addEventListener("click", (event) => {
        const button = event.target.closest("[data-action]");
        if (!button) return;

        const { action, code } = button.dataset;

        if (action === "edit") {
            openCustomerModal(code);
        }

        if (action === "delete") {
            removeCustomer(code);
        }

        if (action === "record") {
            recordForCustomer(code);
        }
    });

    document.addEventListener("click", (event) => {
        const closeButton = event.target.closest(
            '[data-close="custModal"]'
        );

        if (closeButton) closeCustomerModal();

        if (event.target === $("custModal")) {
            closeCustomerModal();
        }
    });

    document.addEventListener("keydown", (event) => {
        if (
            event.key === "Escape" &&
            $("custModal")?.classList.contains("open")
        ) {
            closeCustomerModal();
        }
    });

    window.addEventListener("sibasta:navigate", (event) => {
        if (event.detail === "customers") {
            loadCustomers();
        }
    });
}
