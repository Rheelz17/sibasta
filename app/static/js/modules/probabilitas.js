import {getProbability} from "../api.js";
import {svgBarChart, table, number} from "./analytics-charts.js";
import {$, escapeHtml as esc, formatDate, formatDateRange, formatPrice} from "./data-state.js";
import {chance, jointProbabilityText, probabilityNote, probabilityTable, targetKg} from "./weekly-targets.js";

const resultIds = ["probResult", "probChart", "probCategoryBreakdown", "conditionalResult", "binomialResult", "probComposition"];
const currentPeriod = () => $("globalPeriod").value;
const isActive = () => $("page-probability").classList.contains("active");
let revision = 0;
let simulationRevision = 0;

function renderWeeklyChart(data) {
    return svgBarChart(data.weekly_series.map(week => ({
        label: formatDateRange(week.key, week.week_end),
        short: formatDate(week.key, {day: "numeric", month: "short"}), value: week.weight_kg,
        color: week.met_target === null ? "#858e88" : week.met_target ? "#2e9365" : "#d7a348",
    })), {target: data.target_kg, unit: "kg", description: "Berat aktual per minggu lengkap",
          xTitle: "Minggu (tanggal mulai)", yTitle: "Berat setoran (kg)"});
}

function renderBinomial(data) {
    if (data.p == null) return "Distribusi belum tersedia. Diperlukan target dan pengamatan lengkap.";
    const chart = svgBarChart(data.distribution.map(point => ({
        label: String(point.x), value: point.probability * 100, color: "#7d9fce",
    })), {description: "Distribusi peluang binomial", xTitle: "Jumlah keberhasilan",
          yTitle: "Probabilitas (%)", unit: "%"});
    return `<p>p = ${chance(data.p)} · Tepat ${data.k} dari ${data.n}: <strong>${chance(data.probability_exact_k)}</strong>
            · Minimal ${data.k}: <strong>${chance(data.probability_at_least_k)}</strong></p>${chart}`;
}

function totalInterpretation(data) {
    if (data.target_kg === null) return "Target total belum diatur.";
    if (!data.weeks_observed) return "Belum ada minggu lengkap untuk menghitung peluang.";
    return `Berat total mencapai ${targetKg(data.target_kg)} pada ${data.weeks_met} dari ${data.weeks_observed} minggu (${chance(data.empirical_probability)}). ${data.weeks_not_met} minggu belum mencapai target.`;
}

function binomialParams() {
    const nInput = $("binomN"), kInput = $("binomK");
    const n = Math.min(30, Math.max(1, Math.trunc(nInput.valueAsNumber || 8)));
    const k = Math.min(n, Math.max(0, Math.trunc(kInput.valueAsNumber || 0)));
    nInput.value = n;
    kInput.value = k;
    kInput.max = n;
    return {n, k};
}

async function refresh() {
    const id = ++revision;
    ++simulationRevision;
    $("probSimulationResult").textContent = "";
    $("probObservationNote").textContent = "";
    $("probMethodology").textContent = "";
    resultIds.forEach(key => { $(key).textContent = "Memuat data…"; });
    try {
        const {target_achievement: data, conditional_probability: conditional,
            binomial_probability: binomial, composition} = await getProbability({
            period: currentPeriod(), ...binomialParams(),
        });
        if (id !== revision) return;
        const totalCount = data.weeks_observed
            ? `<p>${data.weeks_met} dari ${data.weeks_observed} minggu mencapai target.</p>
               <p>${data.weeks_not_met} minggu belum mencapai target.</p>`
            : `<p>${esc(totalInterpretation(data))}</p>`;
        $("probResult").innerHTML = `
            <section class="card card-pad probability-facts">
                <h2 class="card-title">Peluang pencapaian target total</h2>
                <div class="probability-value">${chance(data.empirical_probability)}</div>
                <p>Target: ${targetKg(data.target_kg)} per minggu</p>
                ${totalCount}
            </section>
            <section class="card card-pad probability-facts">
                <h2 class="card-title">Peluang seluruh kategori tercapai</h2>
                <div class="probability-value">${chance(data.joint.empirical_probability)}</div>
                <p>${esc(jointProbabilityText(data))}</p>
            </section>`;
        $("probChart").innerHTML = renderWeeklyChart(data);
        $("probObservationNote").textContent = data.observation_start
            ? `Minggu lengkap: ${formatDateRange(data.observation_start, data.observation_end)}.`
            : "Belum ada minggu lengkap.";
        $("probMethodology").textContent = probabilityNote(data);
        $("probCategoryBreakdown").innerHTML = probabilityTable(data);
        $("probComposition").innerHTML = table(["Kategori", "Berat", "Kontribusi berat", "Nilai tercatat"],
            composition.map(row => [row.nama, targetKg(row.total_berat_kg),
                `${number(row.share_percent)}%`, formatPrice(row.estimasi_nilai_kotor)]));
        $("conditionalResult").textContent = conditional.computable
            ? `Pada ${conditional.qualifying_weeks} minggu dengan jumlah nasabah aktif ≥ median (${number(conditional.median_active_customers)}), ${conditional.qualifying_weeks_met} minggu mencapai target total. Peluang bersyarat ${chance(conditional.conditional_probability)}. Korelasi Pearson ${conditional.pearson_r ?? "belum tersedia"}.`
            : conditional.reason;
        $("binomialResult").innerHTML = renderBinomial(binomial);
    } catch (error) {
        if (id !== revision) return;
        resultIds.forEach(key => { $(key).textContent = ""; });
        $("probResult").textContent = error.message;
    }
}

async function simulate(event) {
    event.preventDefault();
    const id = ++simulationRevision;
    const status = $("probSimulationResult");
    const target = $("probTarget").valueAsNumber;
    if (!Number.isFinite(target)) {
        status.textContent = "Isi target sementara untuk menjalankan simulasi.";
        return;
    }
    status.textContent = "Menghitung simulasi…";
    try {
        const {target_achievement: data} = await getProbability({period: currentPeriod(), target_kg: target});
        if (id === simulationRevision) status.textContent = `Simulasi (${targetKg(target)}/minggu). ${totalInterpretation(data)}`;
    } catch (error) {
        if (id === simulationRevision) status.textContent = error.message;
    }
}

export function initProbabilitas() {
    $("probSimulationForm").addEventListener("submit", simulate);
    $("probTarget").addEventListener("input", () => {
        ++simulationRevision;
        $("probSimulationResult").textContent = "";
    });
    for (const id of ["binomN", "binomK", "globalPeriod"]) {
        $(id).addEventListener("change", () => { if (isActive()) refresh(); });
    }
    window.addEventListener("sibasta:navigate", event => { if (event.detail === "probability") refresh(); });
    window.addEventListener("sibasta:data-changed", () => { if (isActive()) refresh(); });
}
