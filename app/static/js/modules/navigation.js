import { exportExcel } from "../api.js";

const mobile = window.matchMedia("(max-width: 760px)");
const PAGE_TITLES = {
    dashboard: "Dashboard",
    data: "Data Setoran",
    composition: "Komposisi Sampah",
    customers: "Nasabah",
    categories: "Jenis sampah",
    descriptive: "Ringkasan statistik",
    probability: "Peluang capai target",
    trends: "Perkembangan Setoran",
    reports: "Laporan"
};

const byId = (id) => document.getElementById(id);

function updateSidebar(open = false) {
    const sidebar = byId("sidebar");
    sidebar.classList.toggle("open", mobile.matches && open);
    byId("mobileOverlay").classList.toggle("show", mobile.matches && open);
    const visible = mobile.matches ? open : !byId("appRoot").classList.contains("sidebar-collapsed");
    byId("sidebarToggle").setAttribute("aria-expanded", String(visible));
    sidebar.inert = !visible;
    document.querySelector("main").inert = mobile.matches && open;
}

export function navigate(page, push = true) {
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
        if (button.dataset.page === page) button.setAttribute("aria-current", "page");
        else button.removeAttribute("aria-current");
    });

    const title = byId("headerTitle");
    if (title) title.textContent = PAGE_TITLES[page] || "SIBASTA";

    if (push && location.hash !== "#" + page) history.pushState(null, "", "#" + page);
    updateSidebar();
    window.scrollTo(0, 0);
    window.dispatchEvent(new CustomEvent("sibasta:navigate", {detail:page}));
    return true;
}

function emit(name) {
    window.dispatchEvent(new CustomEvent(name));
}

export function initNavigation(notify) {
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

    const openImport = () => {
        navigate("data");
        emit("sibasta:open-csv");
    };
    byId("topUpload").addEventListener("click", openImport);
    byId("sidebarImport").addEventListener("click", openImport);
    byId("sidebarExport").addEventListener("click", async () => {
        try { await exportExcel(); }
        catch (error) { notify(error.message); }
    });

    byId("sidebarToggle")?.addEventListener("click", () => {
        const sidebar = byId("sidebar");
        const appRoot = byId("appRoot");

        if (mobile.matches) {
            updateSidebar(!sidebar.classList.contains("open"));
            if (sidebar.classList.contains("open")) sidebar.querySelector(".active").focus();
        } else {
            const collapsed = appRoot.classList.toggle("sidebar-collapsed");
            try { localStorage.setItem("sibasta_sidebar_collapsed", collapsed ? "1" : "0"); } catch {}
            updateSidebar();
        }
    });

    const closeDrawer = () => { updateSidebar(); byId("sidebarToggle").focus(); };
    byId("mobileOverlay").addEventListener("click", closeDrawer);
    document.addEventListener("keydown", event => {
        if (event.key === "Escape" && byId("sidebar").classList.contains("open")) closeDrawer();
    });
    mobile.addEventListener("change", () => updateSidebar());
    try {
        byId("appRoot").classList.toggle("sidebar-collapsed", localStorage.getItem("sibasta_sidebar_collapsed") === "1");
    } catch {}
    const fromLocation = () => {
        const page = location.hash.slice(1);
        navigate(Object.hasOwn(PAGE_TITLES, page) ? page : "dashboard", false);
    };
    window.addEventListener("hashchange", fromLocation);
    fromLocation();
}
