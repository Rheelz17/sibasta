import {saveWeeklyTargets} from "../api.js";
import {$, escapeHtml as esc} from "./data-state.js";
import {number, table} from "./analytics-charts.js";

const statuses = {
    met: "Target tercapai",
    not_met: "Target belum tercapai",
    ongoing: "Minggu masih berjalan",
    partial: "Minggu terpotong filter",
    unset: "Target belum diatur",
    unavailable: "Data tidak tersedia",
    no_deposits: "Belum ada setoran",
};

export const targetKg = value => value == null ? "—" :
    `${Number(value).toLocaleString("id-ID", {maximumFractionDigits: 3})} kg`;
export const percent = value => value == null ? "—" : `${number(value)}%`;
export const chance = value => percent(value == null ? null : value * 100);
export const targetStatus = row => statuses[row.status] || "Data tidak tersedia";
export const jointStatus = week => week.all_categories_met === true ? "Seluruh target kategori tercapai" :
    week.all_categories_met === false ? "Sebagian target kategori belum tercapai" :
    "Pencapaian seluruh kategori belum dapat dinilai";
export const periodStatus = week => statuses[week.period_status] || "Minggu lengkap";

function frequencyText(row) {
    return row.weeks_observed
        ? `Tercapai pada ${row.weeks_met} dari ${row.weeks_observed} minggu (${chance(row.empirical_probability)}).`
        : row.target_kg === null ? "Target belum diatur." : "Belum ada minggu lengkap untuk dievaluasi.";
}

export function probabilityTable(data) {
    const rows = data.categories.map(row => [
        row.name, targetKg(row.target_kg), row.weeks_observed, row.weeks_met, row.weeks_not_met,
        chance(row.empirical_probability), frequencyText(row),
    ]);
    return table(["Kategori", "Target / minggu", "Diamati", "Tercapai", "Belum tercapai", "Peluang", "Interpretasi"], rows);
}

export function probabilityNote(data) {
    const range = data.observation_start
        ? `Rentang minggu lengkap ${data.observation_start} – ${data.observation_end}. `
        : "";
    return `${range}${data.observation_note} ${data.settings.reference_note} Frekuensi historis tidak menjamin hasil minggu mendatang.`;
}

export function jointProbabilityText(data) {
    if (data.settings.configured_count < data.settings.category_count) {
        return "Peluang seluruh kategori tersedia setelah setiap kategori aktif memiliki target.";
    }
    return data.joint.weeks_observed
        ? `Seluruh kategori mencapai target pada ${data.joint.weeks_met} dari ${data.joint.weeks_observed} minggu (${chance(data.joint.empirical_probability)}).`
        : "Belum ada minggu lengkap untuk menghitung peluang seluruh kategori.";
}

let evaluation;
let selectedWeek;
let saving = false;

function progress(row, label) {
    const width = Math.min(100, row.percent ?? 0);
    return `<div class="weekly-progress">
        <div class="rank-top"><strong>${esc(label)}</strong><strong>${percent(row.percent)}</strong></div>
        <div class="small muted">${targetKg(row.weight_kg)} / ${targetKg(row.target_kg)} · ${targetStatus(row)}${row.weight_kg === 0 && row.status !== "no_deposits" ? " · Belum ada setoran" : ""}</div>
        ${row.target_kg > 0 && row.weight_kg != null ? `<div class="comp-track" role="progressbar" aria-label="${esc(label)}" aria-valuenow="${width}" aria-valuetext="${percent(row.percent)}"><div class="comp-fill" style="width:${width}%;background:var(--green)"></div></div>` : ""}
        ${row.difference_kg != null && row.difference_kg !== 0
            ? `<div class="small muted">${row.difference_kg < 0 ? "Kurang" : "Lebih"} ${targetKg(Math.abs(row.difference_kg))}</div>` : ""}
    </div>`;
}

function renderProgress() {
    const week = evaluation?.weekly_recap.find(row => row.key === selectedWeek);
    const settings = evaluation.settings;
    const coverage = `${settings.configured_count} dari ${settings.category_count} kategori aktif sudah memiliki target.`;
    $("dashboardTarget").innerHTML = week
        ? `<p class="small muted">${periodStatus(week)} · ${coverage}</p>
           ${progress(week, "Total berat")}
           <p class="small">${jointStatus(week)}</p>
           ${week.categories.map(row => progress(row, row.name)).join("")}
           <p class="small muted">Minggu lengkap: ${frequencyText(evaluation)} ${settings.reference_note}</p>`
        : `<p>Data tidak tersedia untuk periode ini.</p><p class="small muted">${coverage}</p>`;
}

function readInputs() {
    return [...$("weeklyTargetInputs").querySelectorAll("input")];
}

function renderDraftTotal() {
    const values = readInputs().filter(input => input.value !== "" && input.validity.valid);
    const total = values.reduce((sum, input) => sum + input.valueAsNumber, 0);
    $("weeklyTargetTotal").textContent = values.length
        ? `Total dari isian: ${targetKg(total)} per minggu` : "Total belum diatur";
}

export function renderDashboardTargets(data) {
    evaluation = data;
    const select = $("targetWeek");
    const label = row => row.key === data.current_week ? "Minggu berjalan" :
        row.key === data.previous_week ? "Minggu sebelumnya" : "Riwayat";
    select.replaceChildren(...[...data.weekly_recap].reverse().map(row =>
        new Option(`${label(row)} · ${row.label}`, row.key)));
    select.disabled = !select.options.length;
    if (!data.weekly_recap.some(row => row.key === selectedWeek)) {
        const recent = data.weekly_recap.find(row => row.key === data.current_week);
        selectedWeek = (recent?.weight_kg ? recent :
            data.weekly_recap.findLast(row => row.weight_kg > 0) || recent || data.weekly_recap.at(-1))?.key;
    }
    select.value = selectedWeek ?? "";
    $("weeklyTargetInputs").innerHTML = data.settings.categories.map(row => `
        <label class="input-label">${esc(row.name)} (kg/minggu)
            <input class="field" type="number" min="0" max="1000000000" step="0.001"
                   data-category-id="${row.category_id}" value="${row.target_kg ?? ""}">
        </label>`).join("");
    $("saveWeeklyTargets").disabled = saving || !data.settings.category_count;
    renderDraftTotal();
    renderProgress();
}

export function initWeeklyTargets() {
    $("targetWeek").addEventListener("change", event => {
        selectedWeek = event.currentTarget.value;
        renderProgress();
    });
    $("weeklyTargetForm").addEventListener("input", renderDraftTotal);
    $("weeklyTargetForm").addEventListener("submit", async event => {
        event.preventDefault();
        if (saving || !event.currentTarget.reportValidity()) return;
        const button = $("saveWeeklyTargets");
        const status = $("weeklyTargetStatus");
        const inputs = readInputs();
        saving = true;
        button.disabled = true;
        inputs.forEach(input => { input.disabled = true; });
        status.textContent = "Menyimpan target…";
        try {
            await saveWeeklyTargets(inputs.map(input => ({
                category_id: Number(input.dataset.categoryId),
                target_kg: input.value === "" ? null : input.valueAsNumber,
            })));
            status.textContent = "Target tersimpan.";
            window.dispatchEvent(new Event("sibasta:data-changed"));
        } catch (error) {
            status.textContent = error.message;
        } finally {
            inputs.forEach(input => { input.disabled = false; });
            saving = false;
            button.disabled = !evaluation?.settings.category_count;
        }
    });
}
