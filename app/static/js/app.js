import { initNavigation } from "./modules/navigation.js";
import { initAnalytics } from "./modules/analytics.js";
import { initDataSetoran } from "./modules/data-setoran.js";
import { initCustomers } from "./modules/customers.js";
import { initCategories } from "./modules/categories.js";
import { initStatistik } from "./modules/statistik.js";
import { initProbabilitas } from "./modules/probabilitas.js";
import { initReports } from "./modules/reports.js";

let toastTimer = null;

export function showToast(message) {
    const toast = document.getElementById("toastBanner");
    if (!toast) {
        console.log(`[SIBASTA] ${message}`);
        return;
    }

    toast.textContent = String(message);
    toast.classList.add("show");

    window.clearTimeout(toastTimer);
    toastTimer = window.setTimeout(() => {
        toast.classList.remove("show");
    }, 3200);
}

async function initApp() {
    initAnalytics();

    // Inisialisasi master data sebelum navigasi.
    initCustomers({ notify: showToast });
    initCategories({ notify: showToast });

    // Inisialisasi modul analisis sebelum navigasi agar event halaman tertangkap.
    initStatistik();
    initProbabilitas();
    initReports({ notify: showToast });
    initNavigation(showToast);

    try {
        await initDataSetoran({ notify: showToast });
    } catch (error) {
        console.error(
            "Gagal menginisialisasi Data Setoran:",
            error
        );

        showToast(
            error.message || "Data Setoran gagal dimuat."
        );
    }
}

if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initApp, { once: true });
} else {
    initApp();
}
