const PAGE_TITLES = {
    dashboard: "Dashboard",
    data: "Data Setoran",
    composition: "Komposisi Sampah",
    descriptive: "Statistik Deskriptif",
    probability: "Analisis Probabilitas",
    trends: "Perkembangan Setoran",
    reports: "Ringkasan & Laporan"
};

const byId = (id) => document.getElementById(id);

export function navigate(page) {
    const target = byId(`page-${page}`);
    if (!target) {
        console.warn(`Halaman "${page}" tidak ditemukan.`);
        return false;
    }

    document.querySelectorAll(".page").forEach((section) => {
        section.classList.toggle("active", section === target);
    });

    document.querySelectorAll("#mainNav [data-page]").forEach((button) => {
        button.classList.toggle("active", button.dataset.page === page);
    });

    const title = byId("headerTitle");
    if (title) title.textContent = PAGE_TITLES[page] || "SIBASTA";

    byId("sidebar")?.classList.remove("open");
    byId("mobileOverlay")?.classList.remove("show");
    return true;
}

function emit(name) {
    window.dispatchEvent(new CustomEvent(name));
}

export function initNavigation() {
    document.querySelectorAll("#mainNav [data-page]").forEach((button) => {
        button.addEventListener("click", () => navigate(button.dataset.page));
    });

    document.querySelectorAll("[data-goto]").forEach((button) => {
        button.addEventListener("click", () => navigate(button.dataset.goto));
    });

    byId("quickRecordBtn")?.addEventListener("click", () => {
        navigate("data");
        emit("sibasta:open-create");
    });

    byId("topUpload")?.addEventListener("click", () => {
        navigate("data");
        emit("sibasta:open-csv");
    });

    byId("sidebarToggle")?.addEventListener("click", () => {
        const sidebar = byId("sidebar");
        const overlay = byId("mobileOverlay");
        const appRoot = byId("appRoot");

        if (window.innerWidth <= 760) {
            sidebar?.classList.toggle("open");
            overlay?.classList.toggle("show");
        } else {
            appRoot?.classList.toggle("sidebar-collapsed");
        }
    });

    byId("mobileOverlay")?.addEventListener("click", () => {
        byId("sidebar")?.classList.remove("open");
        byId("mobileOverlay")?.classList.remove("show");
    });

    // Hormati halaman aktif dari template. Jika tidak ada, gunakan Data Setoran.
    const activePage = document.querySelector(".page.active")?.id?.replace("page-", "") || "data";
    navigate(activePage);
}
