import { getCapital, updateCapital } from "../api.js";
import { formatPrice, showAlert, clearAlert, errorMessages } from "./data-state.js";

const $ = (id) => document.getElementById(id);

let latest = null;

function notice(data) {
    if (!data) return { type: "", text: "" };
    if (data.level === "habis") {
        return {
            type: "error",
            text: "Modal sudah habis. Setoran baru tidak bisa dicatat sampai modal ditambah.",
        };
    }
    if (data.level === "menipis") {
        return {
            type: "warning",
            text: `Sisa modal tinggal ${formatPrice(data.sisa)}, pada atau di bawah ${data.batas_menipis_persen} persen dari modal yang disiapkan.`,
        };
    }
    return {
        type: "success",
        text: `Sisa modal ${formatPrice(data.sisa)}. Setoran baru masih bisa dicatat selama nilainya tidak melebihi sisa ini.`,
    };
}

function renderCapital(data) {
    latest = data;
    if ($("capitalMetrics")) {
        const card = (label, value) =>
            `<div class="metric"><div class="metric-label">${label}</div><div class="metric-value">${value}</div></div>`;
        $("capitalMetrics").innerHTML = [
            card("Modal disiapkan", formatPrice(data.modal)),
            card("Dana keluar", formatPrice(data.dana_keluar)),
            card("Sisa modal", formatPrice(data.sisa)),
        ].join("");
    }
    const info = notice(data);
    if ($("capitalNotice")) {
        $("capitalNotice").innerHTML = info.text
            ? `<div class="alert alert-${info.type}" style="margin:0">${info.text}</div>`
            : "";
    }
    if ($("capitalInput") && document.activeElement !== $("capitalInput")) {
        $("capitalInput").value = String(data.modal);
    }
    applyCapitalToCreateForm();
}

export function applyCapitalToCreateForm() {
    const note = $("createCapitalNote");
    const button = $("saveCreateBtn");
    const blocked = latest?.level === "habis";
    if (button) button.disabled = blocked;
    if (!note || !latest) return;
    const info = notice(latest);
    note.textContent = info.text;
}

export async function refreshCapital() {
    const data = await getCapital();
    renderCapital(data);
    return data;
}

export function bindCapitalForm() {
    $("saveCapitalBtn")?.addEventListener("click", async () => {
        clearAlert("capitalFormError");
        const raw = $("capitalInput")?.value ?? "";
        const jumlah = Number(raw);
        if (!raw.trim() || !Number.isInteger(jumlah) || jumlah < 0) {
            showAlert("capitalFormError", ["Isi modal dengan bilangan bulat rupiah, mulai dari 0."]);
            return;
        }
        const button = $("saveCapitalBtn");
        if (button) button.disabled = true;
        try {
            const data = await updateCapital(jumlah);
            renderCapital(data);
            showAlert("capitalFormError", ["Modal diperbarui."], "success");
        } catch (error) {
            showAlert("capitalFormError", errorMessages(error));
        } finally {
            if (button) button.disabled = false;
        }
    });

    window.addEventListener("sibasta:data-changed", () => {
        refreshCapital().catch(() => {});
    });
}
