
import {
    getCustomers,
    getCustomerHistory,
    getNextCustomerCode,
    createCustomer,
    updateCustomer,
    deleteCustomer
} from "../api.js";

import {
    state,
    $,
    escapeHtml,
    formatInteger,
    formatWeight,
    formatPrice,
    formatDate,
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

function renderCustomerMetrics() {
    const active = customers.filter(
        (customer) => customer.status !== "Nonaktif"
    ).length;
    const saldo = customers.reduce(
        (total, customer) => total + Number(customer.saldo || 0),
        0
    );
    const weight = customers.reduce(
        (total, customer) => total + Number(customer.total_setor_kg || 0),
        0
    );
    const details = Number(state.globalCounts.details || 0);

    $("custMetrics").innerHTML = [
        ["Nasabah aktif", formatInteger(active), `dari ${formatInteger(customers.length)} terdaftar`],
        ["Saldo seluruh nasabah", formatPrice(saldo), "Total nilai setoran"],
        ["Total berat setoran", formatWeight(weight), `${formatInteger(details)} rincian setoran`]
    ].map(([label, value, note]) => `
        <div class="metric">
            <div class="metric-label">${label}</div>
            <div class="metric-value">${value}</div>
            <div class="metric-note">${note}</div>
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
    }).sort((left, right) => left.nama.localeCompare(right.nama, "id"));

    const container = $("custTable");

    if (!customers.length) {
        container.innerHTML = `
            <div class="empty-state">
                Belum ada nasabah. Klik Tambah nasabah untuk mendaftarkan warga pertama.
            </div>
        `;
        return;
    }

    if (!filtered.length) {
        container.innerHTML = `
            <div class="empty-state">
                Tidak ada data yang sesuai dengan kriteria pencarian atau filter.
            </div>
        `;
        return;
    }

    const rows = filtered.map((customer) => {
        const incompleteBadge = customer.perlu_dilengkapi
            ? ' <span class="pill pill-amber">Perlu dilengkapi</span>'
            : "";
        const phone = customer.telepon
            ? `<div class="small muted">${escapeHtml(customer.telepon)}</div>`
            : "";
        const statusClass = customer.status === "Nonaktif"
            ? "pill-gray"
            : "pill-green";

        return `
            <tr>
                <td><strong>${escapeHtml(customer.kode)}</strong></td>
                <td>${escapeHtml(customer.nama)}${incompleteBadge}${phone}</td>
                <td>${escapeHtml(customer.alamat || "-")}</td>
                <td>${formatWeight(customer.total_setor_kg)}</td>
                <td><strong>${formatPrice(customer.saldo)}</strong></td>
                <td><span class="pill ${statusClass}">${escapeHtml(customer.status || "Aktif")}</span></td>
                <td>
                    <div class="icon-actions">
                        <button type="button" class="btn btn-xs btn-soft" data-action="record" data-code="${escapeHtml(customer.kode)}">Setor</button>
                        <button type="button" class="btn btn-xs" data-action="history" data-code="${escapeHtml(customer.kode)}">Riwayat</button>
                        <button type="button" class="icon-btn" title="Ubah nasabah" aria-label="Ubah" data-action="edit" data-code="${escapeHtml(customer.kode)}">
                            <svg class="i" aria-hidden="true"><use href="#i-edit"/></svg>
                        </button>
                        <button type="button" class="icon-btn del" title="Hapus nasabah" aria-label="Hapus" data-action="delete" data-code="${escapeHtml(customer.kode)}">
                            <svg class="i" aria-hidden="true"><use href="#i-trash"/></svg>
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
                        <th>Nama</th>
                        <th>Alamat</th>
                        <th>Total setor</th>
                        <th>Saldo</th>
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

function closeHistoryModal() {
    $("histModal")?.classList.remove("open");
}

async function openHistory(code) {
    const customer = customers.find((item) => item.kode === code);
    if (!customer) return;

    $("histInfo").innerHTML = `<strong>${escapeHtml(customer.nama)}</strong> (${escapeHtml(customer.kode)})`;
    $("histBody").innerHTML = '<div class="empty-state">Memuat riwayat setoran...</div>';
    $("histModal").classList.add("open");

    try {
        const history = await getCustomerHistory(code);
        const rows = history.riwayat || [];

        $("histInfo").innerHTML = `<strong>${escapeHtml(history.nama)}</strong> (${escapeHtml(history.kode)}), saldo <strong>${formatPrice(history.saldo)}</strong>`;
        $("histBody").innerHTML = rows.length
            ? `<div class="table-wrap"><table><thead><tr><th>Tanggal</th><th>Keterangan</th><th>Nilai</th></tr></thead><tbody>${
                rows.map((entry) => {
                    const detail = (entry.items || [])
                        .map((item) => `${item.kategori} ${formatWeight(item.berat_kg)}`)
                        .join(", ");
                    const note = `Setoran ${entry.id_transaksi}: ${detail}`;
                    return `<tr><td>${formatDate(entry.tanggal)}</td><td><span class="wrap">${escapeHtml(note)}</span></td><td>${formatPrice(entry.nilai)}</td></tr>`;
                }).join("")
            }</tbody></table></div>`
            : '<div class="empty-state">Belum ada setoran.</div>';
    } catch (error) {
        $("histBody").innerHTML = `<div class="alert alert-error">${escapeHtml(error.message || "Riwayat gagal dimuat.")}</div>`;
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

        if (action === "history") {
            openHistory(code);
        }
    });

    document.addEventListener("click", (event) => {
        const closeButton = event.target.closest("[data-close]");
        const target = closeButton?.dataset.close;

        if (target === "custModal") closeCustomerModal();
        if (target === "histModal") closeHistoryModal();

        if (event.target === $("custModal")) closeCustomerModal();
        if (event.target === $("histModal")) closeHistoryModal();
    });

    document.addEventListener("keydown", (event) => {
        if (event.key !== "Escape") return;

        if ($("histModal")?.classList.contains("open")) {
            closeHistoryModal();
            return;
        }

        if ($("custModal")?.classList.contains("open")) {
            closeCustomerModal();
        }
    });

    window.addEventListener("sibasta:navigate", (event) => {
        closeHistoryModal();

        if (event.detail === "customers") {
            loadCustomers();
        }
    });
}
