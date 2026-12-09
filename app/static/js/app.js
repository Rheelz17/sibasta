import { initNavigation } from "./modules/navigation.js";
import { initAnalytics } from "./modules/analytics.js";
import { initDataSetoran } from "./modules/data-setoran.js";
<<<<<<< HEAD
import { initStatistik, refreshStatistik } from "./modules/statistik.js";
import { initProbabilitas, refreshProbabilitas } from "./modules/probabilitas.js";
=======
import { initCustomers } from "./modules/customers.js";
import { initCategories } from "./modules/categories.js";
>>>>>>> fd1a5f0b98fbb95bc2fde2d7e8f24790a0287374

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

    initStatistik();
    document.querySelectorAll('#mainNav [data-page="descriptive"]').forEach((btn) => {
        btn.addEventListener("click", () => refreshStatistik().catch(console.error));
    });

    initProbabilitas();
    document.querySelectorAll('#mainNav [data-page="probability"]').forEach((btn) => {
        btn.addEventListener("click", () => refreshProbabilitas().catch(console.error));
    });
}

if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initApp, { once: true });
} else {
    initApp();
}