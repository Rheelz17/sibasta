import {getActualAchievement, saveWeeklyTargets} from "../api.js";
import {$, escapeHtml as esc, formatDateRange, shiftCalendarDate} from "./data-state.js";
import {number, table} from "./analytics-charts.js";

const statuses = {
    met: "Target tercapai",
    not_met: "Target belum tercapai",
    ongoing: "Minggu berjalan",
    partial: "Minggu terpotong filter",
    unset: "Target belum diatur",
    unavailable: "Data tidak tersedia",
    no_deposits: "Belum ada setoran",
};

const weight = value => value == null ? "—" : Number(value).toLocaleString("id-ID", {maximumFractionDigits: 3});
export const targetKg = value => value == null ? "—" : `${weight(value)} kg`;
export const percent = value => value == null ? "—" : `${number(value)}%`;
export const chance = value => percent(value == null ? null : value * 100);
export const targetStatus = row => statuses[row.status] || statuses.unavailable;
export const periodStatus = week => statuses[week.period_status] || "Minggu lengkap";

export function probabilityTable(data) {
    const rows = data.categories.map(row => [
        row.name, row.target_kg == null ? "Belum diatur" : targetKg(row.target_kg),
        row.weeks_observed ? `${row.weeks_met}/${row.weeks_observed}` : "—",
        chance(row.empirical_probability),
    ]);
    return table(["Kategori", "Target per minggu", "Minggu tercapai", "Peluang empiris"], rows);
}

export function probabilityNote(data) {
    const range = data.observation_start
        ? `Minggu lengkap: ${formatDateRange(data.observation_start, data.observation_end)}. `
        : "";
    return `${range}${data.observation_note} ${data.settings.reference_note} Frekuensi historis tidak menjamin hasil minggu mendatang.`;
}

export function jointProbabilityText(data) {
    if (data.settings.configured_count < data.settings.category_count) {
        return "Peluang simultan tersedia setelah semua kategori aktif memiliki target.";
    }
    return data.joint.weeks_observed
        ? `${data.joint.weeks_met} dari ${data.joint.weeks_observed} minggu.`
        : "Belum ada minggu lengkap untuk menghitung peluang seluruh kategori.";
}

let evaluation;
let requestId = 0;
let saving = false;
const dashboardActive = () => $("page-dashboard").classList.contains("active");

function indicator(row) {
    if (row.target_kg == null) return {style: "unset", label: "Belum diatur"};
    if (row.met_target == null) return {style: "unset", label: "Tanpa data"};
    return row.met_target ? {style: "met", label: "Tercapai"} : {style: "not-met", label: "Belum"};
}

function progress(row, label, style) {
    const width = row.target_kg === 0 && row.met_target ? 100 : Math.min(100, row.percent ?? 0);
    return `<div class="comp-track target-progress ${style}" role="progressbar" aria-label="${esc(label)}"
        ${row.met_target == null ? "" : `aria-valuenow="${width}"`}
        aria-valuetext="${row.percent == null ? indicator(row).label : percent(row.percent)}">
        <div class="comp-fill" style="width:${width}%"></div>
    </div>`;
}

function ratio(row) {
    const actual = row.target_kg == null ? targetKg(row.weight_kg) : weight(row.weight_kg);
    return `${actual} / ${targetKg(row.target_kg)}`;
}

function renderProgress() {
    const {week, settings} = evaluation;
    const total = indicator(week);
    const achieved = week.categories.filter(row => row.met_target === true).length;
    const difference = week.difference_kg;
    const summary = difference == null || difference === 0
        ? total.label : `${difference < 0 ? "Kurang" : "Lebih"} ${targetKg(Math.abs(difference))}`;
    $("targetWeekLabel").textContent = formatDateRange(week.week_start, week.week_end);
    $("targetWeekContext").textContent = `${periodStatus(week)} · Minggu evaluasi terpisah dari periode analisis.`;
    $("dashboardTarget").innerHTML = `
        <div class="target-total">${ratio(week)}${week.percent == null ? "" : ` · ${percent(week.percent)}`}</div>
        ${progress(week, "Pencapaian total", total.style)}
        <p class="small target-context"><span class="target-status ${total.style}">${total.label}</span>
            ${summary === total.label ? "" : ` · ${summary}`}</p>
        <div class="target-category-line">
            <strong>Target per kategori</strong>
            <span class="small muted">${week.weight_kg == null ? "—" : `${achieved} dari ${settings.category_count} tercapai`}</span>
        </div>
        ${week.categories.map(row => {
            const state = indicator(row);
            return `<div class="target-category">
                <div class="target-category-line"><strong>${esc(row.name)}</strong>
                    <span class="target-category-value">${ratio(row)} <span class="target-status ${state.style}">${state.label}</span></span></div>
                ${progress(row, row.name, state.style)}
            </div>`;
        }).join("")}`;
    const atCurrent = week.week_start === evaluation.current_week;
    $("targetWeekPrevious").disabled = week.week_start <= evaluation.earliest_week;
    $("targetWeekNext").disabled = atCurrent;
    $("targetWeekToday").disabled = atCurrent;
    $("editWeeklyTargets").disabled = !settings.category_count;
}

async function refresh(weekStart = evaluation?.week.week_start) {
    const id = ++requestId;
    for (const name of ["targetWeekPrevious", "targetWeekNext", "targetWeekToday", "editWeeklyTargets"]) $(name).disabled = true;
    try {
        const result = await getActualAchievement(weekStart);
        if (id !== requestId) return;
        evaluation = result;
        renderProgress();
    } catch (error) {
        if (id !== requestId) return;
        $("dashboardTarget").textContent = error.message;
        const retry = document.createElement("button");
        retry.type = "button";
        retry.className = "btn btn-xs";
        retry.textContent = "Coba lagi";
        retry.addEventListener("click", () => refresh(weekStart));
        $("dashboardTarget").append(" ", retry);
    }
}

function readInputs() {
    return [...$("weeklyTargetInputs").querySelectorAll("input")];
}

function renderDraftTotal() {
    const values = readInputs().filter(input => input.value !== "" && input.validity.valid);
    const total = values.reduce((sum, input) => sum + input.valueAsNumber, 0);
    $("weeklyTargetTotal").textContent = values.length
        ? `Total: ${targetKg(total)} per minggu` : "Total belum diatur";
}

function openSettings() {
    $("weeklyTargetStatus").textContent = "";
    $("weeklyTargetInputs").innerHTML = evaluation.settings.categories.map(row => `
        <label class="input-label">${esc(row.name)} (kg/minggu)
            <input class="field" type="number" min="0" max="1000000000" step="0.001"
                   data-category-id="${row.category_id}" value="${row.target_kg ?? ""}">
        </label>`).join("");
    renderDraftTotal();
    $("weeklyTargetDialog").showModal();
}

export function initWeeklyTargets() {
    $("targetWeekPrevious").addEventListener("click", () => refresh(shiftCalendarDate(evaluation.week.week_start, -7)));
    $("targetWeekNext").addEventListener("click", () => refresh(shiftCalendarDate(evaluation.week.week_start, 7)));
    $("targetWeekToday").addEventListener("click", () => refresh(evaluation.current_week));
    $("editWeeklyTargets").addEventListener("click", openSettings);
    $("cancelWeeklyTargets").addEventListener("click", () => $("weeklyTargetDialog").close());
    $("weeklyTargetForm").addEventListener("input", renderDraftTotal);
    $("weeklyTargetForm").addEventListener("submit", async event => {
        event.preventDefault();
        if (saving || !event.currentTarget.reportValidity()) return;
        const button = $("saveWeeklyTargets");
        const status = $("weeklyTargetStatus");
        const inputs = readInputs();
        const targets = inputs.map(input => ({
            category_id: Number(input.dataset.categoryId),
            target_kg: input.value === "" ? null : input.valueAsNumber,
        }));
        saving = true;
        button.disabled = true;
        inputs.forEach(input => { input.disabled = true; });
        status.textContent = "Menyimpan target…";
        try {
            await saveWeeklyTargets(targets);
            $("weeklyTargetDialog").close();
            window.dispatchEvent(new Event("sibasta:data-changed"));
        } catch (error) {
            status.textContent = error.message;
        } finally {
            inputs.forEach(input => { input.disabled = false; });
            saving = false;
            button.disabled = false;
        }
    });
    for (const event of ["sibasta:navigate", "sibasta:data-changed"]) {
        window.addEventListener(event, () => { if (dashboardActive()) refresh(); });
    }
}
