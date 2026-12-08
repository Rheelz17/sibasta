import { getCategories } from "../api.js";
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

async function loadCategories() {
    state.categories = await getCategories();

    if ($("inCategory")) {
        $("inCategory").innerHTML = categoryOptions();
        if (state.categories.length) $("inCategory").value = String(state.categories[0].id);
    }

    if ($("tableCatFilter")) {
        $("tableCatFilter").innerHTML = '<option value="all">Semua kategori</option>' +
            state.categories.map((category) => `<option value="${Number(category.id)}">${category.nama}</option>`).join("");
    }
}

async function refreshAfterMutation(message = "") {
    window.dispatchEvent(new Event("sibasta:data-changed"));
    state.pagination.page = 1;
    const results = await Promise.allSettled([loadTransactions(), refreshGlobalCounter()]);
    const failed = results.some((result) => result.status === "rejected");

    if (message) notify(message);
    if (failed) notify("Data sudah diproses, tetapi tampilan gagal diperbarui. Muat ulang halaman untuk menyinkronkan data.");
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
    await loadCategories();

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
