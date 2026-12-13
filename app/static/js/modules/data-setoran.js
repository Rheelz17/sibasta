import { getCategories, getCustomers, replaceDataset } from "../api.js";
import {
    state, $, escapeHtml, notify, showAlert, errorMessages, bindConfirmModal, askConfirmation
} from "./data-state.js";
import { initDataTable, loadTransactions, refreshGlobalCounter } from "./data-table.js";
import { initTransactionForms } from "./transaction-forms.js";
import { initExcel } from "./excel.js";
import { bindCapitalForm, refreshCapital } from "./capital.js";

function switchDataSubTab(tab) {
    $("dataSubTabs")?.querySelectorAll("[data-tab]").forEach((button) => {
        button.classList.toggle("active", button.dataset.tab === tab);
    });
    if ($("subtab-crud")) $("subtab-crud").style.display = tab === "crud" ? "block" : "none";
    if ($("subtab-excel")) $("subtab-excel").style.display = tab === "excel" ? "block" : "none";
}

async function loadMasterData() {
    const [categories, customers] = await Promise.all([
        getCategories(),
        getCustomers()
    ]);

    state.categories = categories;
    state.customers = customers;

    if ($("tableCatFilter")) {
        $("tableCatFilter").innerHTML =
            '<option value="all">Semua kategori</option>' +
            state.categories.map((category) => `
                <option value="${Number(category.id)}">
                    ${escapeHtml(category.nama)}
                </option>
            `).join("");
    }
}

async function refreshAfterMutation(message = "") {
    window.dispatchEvent(new Event("sibasta:data-changed"));
    state.pagination.page = 1;

    // Impor Excel dapat menambahkan nasabah dan jenis sampah baru.
    // Muat ulang master data agar dropdown, filter, dan form ikut tersinkron.
    const results = await Promise.allSettled([
        loadMasterData(),
        loadTransactions(),
        refreshGlobalCounter()
    ]);

    const failed = results.some((result) => result.status === "rejected");

    if (message) notify(message);
    if (failed) {
        notify(
            "Data sudah diproses, tetapi sebagian tampilan gagal diperbarui. Muat ulang halaman untuk menyinkronkan data."
        );
    }
}

function bindSubTabs() {
    $("dataSubTabs")?.querySelectorAll("[data-tab]").forEach((button) => {
        button.addEventListener("click", () => switchDataSubTab(button.dataset.tab));
    });

    window.addEventListener("sibasta:open-excel", () => switchDataSubTab("excel"));
    window.addEventListener("sibasta:open-create", () => switchDataSubTab("crud"));
}

export async function initDataSetoran({ notify: notifyCallback } = {}) {
    if (typeof notifyCallback === "function") state.notify = notifyCallback;

    bindConfirmModal();
    bindSubTabs();
    for (const [id, action] of [["resetSample", "sample"], ["clearAllDataBtn", "clear"]]) {
        $(id).addEventListener("click", async () => {
            const sample = action === "sample";
            const confirmed = await askConfirmation({
                title: sample ? "Pakai data contoh?" : "Kosongkan data setoran?",
                message: sample ? "Seluruh setoran akan diganti dengan 40 setoran contoh. Nasabah, kategori, dan target yang tersimpan tetap tersedia."
                                : "Seluruh setoran akan dihapus. Daftar nasabah dan jenis sampah tetap tersedia.",
                confirmText: sample ? "Pakai data contoh" : "Kosongkan setoran"
            });
            if (!confirmed) return;
            try {
                await replaceDataset(action);
                await refreshAfterMutation(sample ? "Data contoh berhasil dimuat." : "Data setoran dikosongkan.");
            } catch (error) { showAlert("globalDataAlert", errorMessages(error), "error"); }
        });
    }
    await loadMasterData();

    window.addEventListener(
        "sibasta:master-data-changed",
        async () => {
            try {
                await loadMasterData();

                await Promise.all([
                    loadTransactions(),
                    refreshGlobalCounter()
                ]);

            } catch (error) {
                console.error(
                    "Gagal menyinkronkan master data:",
                    error
                );

                notify(
                    "Master data berubah, tetapi Data Setoran gagal disinkronkan. Muat ulang halaman."
                );
            }
        }
    );

    initDataTable();
    initTransactionForms({ refresh: refreshAfterMutation });
    initExcel({ refresh: refreshAfterMutation });
    bindCapitalForm();

    try {
        await Promise.all([loadTransactions(), refreshGlobalCounter(), refreshCapital()]);
    } catch (error) {
        console.error("Gagal memuat modul Data Setoran:", error);
        showAlert("globalDataAlert", errorMessages(error), "error");
        throw error;
    }
}
