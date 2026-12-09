import {
    getTargetProbability,
    getConditionalProbability,
    getBinomialProbability,
} from "../api.js";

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
    if (!series || !series.length) {
        return '<div class="empty-chart">Belum ada data mingguan untuk ditampilkan.</div>';
    }

    const W = 680, H = 235, L = 42, R = 16, T = 22, B = 44;
    const iw = W - L - R;
    const ih = H - T - B;
    const maxWeight = Math.max(1, Number(targetKg || 0), ...series.map((s) => Number(s.weight_kg || 0)));
    const yMax = Math.ceil(maxWeight * 1.12);
    const step = iw / series.length;
    const bw = Math.min(44, step * 0.58);

    let out = "";
    const ticks = [0, Math.round(yMax / 3), Math.round((yMax * 2) / 3), yMax];
    ticks.forEach((tick) => {
        const y = T + ih - (tick / yMax) * ih;
        out += `<line x1="${L}" y1="${y}" x2="${W - R}" y2="${y}" stroke="#edf1ee"/>
                <text x="${L - 8}" y="${y + 3}" text-anchor="end" font-size="10" fill="#8a978f">${tick}</text>`;
    });

    const targetY = T + ih - (Number(targetKg || 0) / yMax) * ih;
    out += `<line x1="${L}" y1="${targetY}" x2="${W - R}" y2="${targetY}" stroke="#d97706" stroke-width="1.5" stroke-dasharray="4 3"/>`;

    series.forEach((item, i) => {
        const val = Number(item.weight_kg || 0);
        const bh = (val / yMax) * ih;
        const x = L + i * step + (step - bw) / 2;
        const y = T + ih - bh;
        const cx = x + bw / 2;
        const fill = item.met_target ? "#2f9e73" : "#d99b38";
        const showLabel = series.length <= 16 || i % Math.ceil(series.length / 12) === 0;

        out += `<g>
            <title>${item.label}: ${num(val, 2)} kg (Target: ${num(targetKg, 1)} kg)</title>
            <rect x="${x}" y="${y}" width="${bw}" height="${Math.max(2, bh)}" rx="5" fill="${fill}"/>
            <text x="${cx}" y="${Math.max(12, y - 5)}" text-anchor="middle" font-size="9.5" font-weight="700" fill="#34443a">${num(val, 1)}</text>
            ${showLabel ? `<text x="${cx}" y="${H - 14}" text-anchor="middle" font-size="9.5" fill="#68776e">${item.short_label || item.key}</text>` : ""}
        </g>`;
    });

    return `<svg class="chart-svg" viewBox="0 0 ${W} ${H}" role="img" aria-label="Grafik pencapaian target mingguan">${out}</svg>`;
}

function renderBinomialChart(distribution, kVal, nVal) {
    if (!distribution || !distribution.length) {
        return '<div class="empty-chart">Simulasi binomial belum tersedia.</div>';
    }

    const W = 540, H = 175, L = 36, R = 12, T = 18, B = 32;
    const iw = W - L - R;
    const ih = H - T - B;
    const maxP = Math.max(0.05, ...distribution.map((d) => Number(d.probability || 0)));
    const step = iw / distribution.length;
    const bw = Math.min(34, step * 0.62);

    let out = "";
    [0, maxP / 2, maxP].forEach((tick) => {
        const y = T + ih - (tick / maxP) * ih;
        out += `<line x1="${L}" y1="${y}" x2="${W - R}" y2="${y}" stroke="#edf1ee"/>
                <text x="${L - 6}" y="${y + 3}" text-anchor="end" font-size="9" fill="#8a978f">${Math.round(tick * 100)}%</text>`;
    });

    distribution.forEach((item) => {
        const prob = Number(item.probability || 0);
        const bh = (prob / maxP) * ih;
        const x = L + item.x * step + (step - bw) / 2;
        const y = T + ih - bh;
        const cx = x + bw / 2;
        const isSuccess = item.x >= kVal;
        const fill = isSuccess ? "#3b82f6" : "#94a3b8";

        out += `<g>
            <title>X = ${item.x}: ${pct(prob, 2)}</title>
            <rect x="${x}" y="${y}" width="${bw}" height="${Math.max(2, bh)}" rx="4" fill="${fill}"/>
            ${prob >= 0.03 ? `<text x="${cx}" y="${Math.max(11, y - 4)}" text-anchor="middle" font-size="8.5" font-weight="700" fill="#334155">${Math.round(prob * 100)}%</text>` : ""}
            <text x="${cx}" y="${H - 10}" text-anchor="middle" font-size="9" fill="#64748b">${item.x}</text>
        </g>`;
    });

    return `
        <div class="small muted" style="margin:10px 0 4px">Distribusi peluang untuk X = jumlah keberhasilan dari ${nVal} percobaan.</div>
        <svg class="chart-svg" viewBox="0 0 ${W} ${H}" role="img" aria-label="Distribusi peluang binomial">${out}</svg>`;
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

    const [targetData, condData, binomData] = await Promise.all([
        getTargetProbability({ target_kg }),
        getConditionalProbability({ target_kg }),
        getBinomialProbability({ n, k, target_kg }),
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
