import { svgBarChart } from "./analytics-charts.js";
import {
    getAnalytics,
    getTargetProbability,
    getConditionalProbability,
    getBinomialProbability,
} from "../api.js";
import { escapeHtml, formatPrice, formatWeight } from "./data-state.js";

const $ = (id) => document.getElementById(id);

const num = (v, d = 1) =>
    v === null || v === undefined
        ? "-"
        : Number(v).toLocaleString("id-ID", { maximumFractionDigits: d });

const pct = (p, d = 1) =>
    p === null || p === undefined
        ? "-"
        : `${(Number(p) * 100).toLocaleString("id-ID", {
              minimumFractionDigits: d,
              maximumFractionDigits: d,
          })}%`;

function renderWeeklyTargetChart(series, targetKg) {
    return svgBarChart(series.map(week => ({
        label: week.label || week.key, short: week.short_label, value: week.weight_kg,
        color: week.met_target ? "#2e9365" : "#d7a348"
    })), {target: targetKg, unit: "kg", description: "Pencapaian target mingguan"});
}

function renderBinomialChart(distribution, kVal, nVal) {
    const chart = svgBarChart(distribution.map(point => ({
        label: String(point.x), value: point.probability, color: "#7d9fce"
    })), {description: "Distribusi peluang binomial"});
    return `<p class="small muted">Distribusi peluang untuk X = jumlah keberhasilan dari ${nVal} percobaan.</p>${chart}`;
}

let latestRequestId = 0;

export async function refreshProbabilitas() {
    const requestId = ++latestRequestId;
    const rawTarget = Number($("probTarget")?.value);
    const target_kg = Number.isFinite(rawTarget) && rawTarget >= 0 ? rawTarget : 20;

    let n = Math.trunc(Number($("binomN")?.value || 8));
    n = Math.min(30, Math.max(1, Number.isFinite(n) ? n : 8));
    if ($("binomN")) $("binomN").value = String(n);

    let k = Math.trunc(Number($("binomK")?.value || 6));
    k = Math.min(n, Math.max(0, Number.isFinite(k) ? k : 0));
    if ($("binomK")) {
        $("binomK").max = String(n);
        $("binomK").value = String(k);
    }

    const weeks = $("globalPeriod").value;
    const [targetData, condData, binomData, composition] = await Promise.all([
        getTargetProbability({ target_kg, weeks }),
        getConditionalProbability({ target_kg, weeks }),
        getBinomialProbability({ n, k, target_kg, weeks }),
        getAnalytics("composition", { weeks, metric: "weight" }),
    ]);

    // Abaikan respons lama jika pengguna sudah mengubah parameter lagi.
    if (requestId !== latestRequestId) return;

    if ($("probResult")) {
        $("probResult").classList.remove("empty-chart");
        if (!targetData || targetData.weeks_observed === 0) {
            $("probResult").innerHTML = '<div class="empty-chart">Belum ada data setoran mingguan untuk dianalisis.</div>';
        } else {
            const pEmp = pct(targetData.empirical_probability, 1);
            const pComp = pct(targetData.complement_probability, 1);
            $("probResult").innerHTML = `
                <div class="grid three-col" style="margin-bottom:12px">
                    <div class="metric">
                        <div class="metric-label">Mencapai target</div>
                        <div class="metric-value">${targetData.weeks_met} minggu</div>
                    </div>
                    <div class="metric">
                        <div class="metric-label">Tidak mencapai</div>
                        <div class="metric-value">${targetData.weeks_not_met} minggu</div>
                    </div>
                    <div class="metric">
                        <div class="metric-label">Peluang empiris</div>
                        <div class="metric-value" style="color:#15803d">${pEmp}</div>
                    </div>
                </div>
                <div class="alert alert-success" style="margin:0">
                    Dari <strong>${targetData.weeks_observed} minggu</strong> yang diamati, <strong>${targetData.weeks_met} minggu</strong> memiliki berat setoran minimal <strong>${num(targetData.target_kg, 1)} kg</strong>. Proporsi historis pencapaian target adalah <strong>${pEmp}</strong>, sedangkan proporsi tidak mencapai target adalah <strong>${pComp}</strong>.
                </div>`;
        }
    }

    if ($("probChart")) {
        $("probChart").innerHTML = renderWeeklyTargetChart(targetData?.weekly_series || [], target_kg);
    }

    if ($("probCategoryBreakdown")) {
        const rows = Array.isArray(composition) ? composition : [];
        if (!rows.length) {
            $("probCategoryBreakdown").innerHTML = '<div class="empty-chart">Belum ada setoran pada periode ini.</div>';
        } else {
            const body = rows.map((row) => `
                <tr>
                    <td>${escapeHtml(row.nama)}</td>
                    <td>${formatWeight(row.total_berat_kg)}</td>
                    <td>${num(row.share_percent, 1)}%</td>
                    <td>${row.estimasi_nilai_kotor == null ? "-" : formatPrice(row.estimasi_nilai_kotor)}</td>
                </tr>`).join("");
            const totalWeight = rows.reduce((sum, row) => sum + Number(row.total_berat_kg || 0), 0);
            const totalValue = rows.reduce((sum, row) => sum + Number(row.estimasi_nilai_kotor || 0), 0);
            $("probCategoryBreakdown").innerHTML = `
                <div class="table-wrap"><table>
                    <thead><tr><th>Jenis sampah</th><th>Total berat</th><th>Bagian</th><th>Nilai</th></tr></thead>
                    <tbody>${body}</tbody>
                    <tfoot><tr><th>Total</th><th>${formatWeight(totalWeight)}</th><th>100%</th><th>${formatPrice(totalValue)}</th></tr></tfoot>
                </table></div>`;
        }
    }

    if ($("conditionalResult")) {
        if (!condData || !condData.computable) {
            $("conditionalResult").innerHTML = `<div class="empty-chart">${condData?.reason || "Probabilitas bersyarat belum dapat dihitung."}</div>`;
        } else {
            const rDisplay = condData.pearson_r === null || condData.pearson_r === undefined ? "-" : num(condData.pearson_r, 3);
            const condPct = pct(condData.conditional_probability, 1);
            $("conditionalResult").innerHTML = `
                <div class="grid three-col" style="margin-bottom:12px">
                    <div class="metric">
                        <div class="metric-label">Ambang nasabah aktif</div>
                        <div class="metric-value">&ge; ${num(condData.median_active_customers, 1)}</div>
                    </div>
                    <div class="metric">
                        <div class="metric-label">Minggu memenuhi kondisi</div>
                        <div class="metric-value">${condData.qualifying_weeks}</div>
                    </div>
                    <div class="metric">
                        <div class="metric-label">Korelasi Pearson (r)</div>
                        <div class="metric-value">${rDisplay}</div>
                    </div>
                </div>
                <div class="alert alert-success" style="margin:0">
                    Pada <strong>${condData.qualifying_weeks} minggu</strong> dengan nasabah aktif &ge; median, <strong>${condData.qualifying_weeks_met} minggu</strong> mencapai target. Proporsi empiris bersyarat: <strong>${condPct}</strong>.
                </div>`;
        }
    }

    if ($("binomialResult") && binomData) {
        $("binomialResult").innerHTML = `
            <div class="grid two-col" style="margin-bottom:8px">
                <div class="metric">
                    <div class="metric-label">Parameter p</div>
                    <div class="metric-value">${pct(binomData.p_effective, 1)}</div>
                    <div class="metric-note">Dari data historis target</div>
                </div>
                <div class="metric">
                    <div class="metric-label">Peluang X &ge; ${binomData.k}</div>
                    <div class="metric-value" style="color:#15803d">${pct(binomData.probability_at_least_k, 1)}</div>
                    <div class="metric-note">Tepat X = ${binomData.k}: ${pct(binomData.probability_exact_k, 1)}</div>
                </div>
            </div>
            ${renderBinomialChart(binomData.distribution, binomData.k, binomData.n)}`;
    }
}

function renderError(error) {
    console.error("Gagal memuat analisis probabilitas:", error);
    const message = error?.message || "Terjadi kesalahan saat memuat analisis probabilitas.";

    if ($("probResult")) {
        $("probResult").textContent = message;
        $("probResult").classList.add("empty-chart");
    }
    if ($("probChart")) {
        $("probChart").innerHTML = '<div class="empty-chart">Grafik pencapaian target gagal dimuat.</div>';
    }
    if ($("probCategoryBreakdown")) {
        $("probCategoryBreakdown").innerHTML = '<div class="empty-chart">Rincian jenis sampah gagal dimuat.</div>';
    }
    if ($("conditionalResult")) {
        $("conditionalResult").innerHTML = '<div class="empty-chart">Probabilitas bersyarat gagal dimuat.</div>';
    }
    if ($("binomialResult")) {
        $("binomialResult").innerHTML = '<div class="empty-chart">Simulasi binomial gagal dimuat.</div>';
    }
}

export function initProbabilitas() {
    let debounceTimer = null;
    const scheduleRefresh = () => {
        window.clearTimeout(debounceTimer);
        debounceTimer = window.setTimeout(() => {
            refreshProbabilitas().catch(renderError);
        }, 180);
    };

    ["probTarget", "binomN", "binomK"].forEach((id) => {
        $(id)?.addEventListener("input", scheduleRefresh);
        $(id)?.addEventListener("change", () => refreshProbabilitas().catch(renderError));
    });

    const toggleBtn = $("probFormulaToggle");
    const formulaBox = $("probFormula");
    if (toggleBtn && formulaBox) {
        formulaBox.classList.remove("open");
        toggleBtn.addEventListener("click", () => {
            const isOpen = formulaBox.classList.toggle("open");
            toggleBtn.textContent = isOpen
                ? "ⓘ Sembunyikan rumus probabilitas empiris"
                : "ⓘ Lihat rumus probabilitas empiris";
        });
    }

    // Muat ulang data setiap halaman peluang capai target dibuka.
    window.addEventListener("sibasta:navigate", (event) => {
        if (event.detail === "probability") {
            refreshProbabilitas().catch(renderError);
        }
    });

    if ($("page-probability")?.classList.contains("active")) {
        refreshProbabilitas().catch(renderError);
    }
}
