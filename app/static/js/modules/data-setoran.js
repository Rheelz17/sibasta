import { getCategories, getCustomers } from "../api.js";
import {
    state, $, categoryOptions, notify, showAlert, errorMessages, bindConfirmModal
} from "./data-state.js";
import { initDataTable, loadTransactions, refreshGlobalCounter } from "./data-table.js";
import { initTransactionForms } from "./transaction-forms.js";
import { initCsv } from "./csv.js";

function switchDataSubTab(tab) {
    $("dataSubTabs")?.querySelectorAll("[data-tab]").forEach((button) => {
        button.classList.toggle("active", button.dataset.tab === tab);
    });
    if ($("subtab-crud")) $("subtab-crud").style.display = tab === "crud" ? "block" : "none";
    if ($("subtab-csv")) $("subtab-csv").style.display = tab === "csv" ? "block" : "none";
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
                    ${category.nama}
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

    // Perbarui cache halaman master data, termasuk total setor per nasabah.
    window.dispatchEvent(
        new CustomEvent("sibasta:navigate", { detail: "customers" })
    );
    window.dispatchEvent(
        new CustomEvent("sibasta:navigate", { detail: "categories" })
    );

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

    window.addEventListener("sibasta:open-csv", () => switchDataSubTab("csv"));
    window.addEventListener("sibasta:open-create", () => switchDataSubTab("crud"));
}

export async function initDataSetoran({ notify: notifyCallback } = {}) {
    if (typeof notifyCallback === "function") state.notify = notifyCallback;

    bindConfirmModal();
    bindSubTabs();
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
    initCsv({ refresh: refreshAfterMutation });

    try {
        await Promise.all([loadTransactions(), refreshGlobalCounter()]);
    } catch (error) {
        console.error("Gagal memuat modul Data Setoran:", error);
        showAlert("globalDataAlert", errorMessages(error), "error");
        throw error;
    }
}