// Compara o que o leitor tira dos .FIT com os números do Garmin Connect (dados/atividades.json).
// Uso: node validar.mjs <pasta com .zip/.fit> <dados/atividades.json>
import { readFileSync, readdirSync } from "node:fs";
import { join } from "node:path";
import { unzipSync } from "fflate";
import FitParser from "fit-file-parser";
import { converter } from "./converter.js";

const [pasta, json] = process.argv.slice(2);
const api = JSON.parse(readFileSync(json, "utf8"));
const porInicio = new Map(api.map(a => [a.startTimeLocal.slice(0, 16), a]));
const ler = buf => new Promise((ok, erro) => new FitParser({ force: true, speedUnit: "m/s", lengthUnit: "m", mode: "list" })
  .parse(buf, (e, d) => e ? erro(e) : ok(d)));

// mesmos campos que gerar_dashboard.py tira da API
const daApi = a => {
  const v = k => (typeof a[k] === "number" && a[k]) || 0, vel = v("averageSpeed"), t = a.activityType.typeKey;
  return { km: +(v("distance") / 1000).toFixed(2), s: Math.round(v("duration")), cal: Math.round(v("calories")),
    fc: Math.round(v("averageHR")), fcx: Math.round(v("maxHR")), te: +v("aerobicTrainingEffect").toFixed(1),
    elev: Math.round(v("elevationGain")), cad: Math.round(v("averageRunningCadenceInStepsPerMinute")),
    pas: Math.round(v("avgStrideLength")), gct: Math.round(v("avgGroundContactTime")), ov: +v("avgVerticalOscillation").toFixed(1),
    vo2: Math.round(v("vO2MaxValue")), swolf: Math.round(v("averageSwolf")), pot: Math.round(v("avgPower")),
    pace: vel && !t.includes("swim") && !t.includes("cycl") ? Math.round(1000 / vel) : 0,
    z: [1, 2, 3, 4, 5].map(i => Math.round(v(`hrTimeInZone_${i}`))).join(","),
    se: a.totalSets || 0, re: a.totalReps || 0, nome: a.activityName, tipo: t };
};

let ok = 0, dif = 0;
for (const f of readdirSync(pasta).filter(x => /\.(zip|fit)$/i.test(x)).sort()) {
  let bytes = new Uint8Array(readFileSync(join(pasta, f)));
  if (/\.zip$/i.test(f)) bytes = Object.values(unzipSync(bytes))[0];
  const a = converter(await ler(bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength)));
  const b = porInicio.get(a.d);
  if (!b) { console.log(`${f}: ${a.d} ${a.t} NÃO achada na API`); dif++; continue; }
  const x = daApi(b), linhas = [];
  if (a.t !== x.tipo) linhas.push(`tipo ${a.t} ≠ ${x.tipo}`);
  for (const k of ["km", "s", "cal", "fc", "fcx", "te", "elev", "cad", "pas", "gct", "ov", "vo2", "swolf", "pot", "pace", "se", "re"]) {
    const va = a[k] || 0, vb = x[k] || 0;
    const tol = k === "km" ? 0.02 : k === "vo2" ? 1 : ["cad", "pas", "gct", "s", "pace"].includes(k) ? 1 : 0.11;
    if (Math.abs(va - vb) > tol) linhas.push(`${k}: leitor ${va} × api ${vb}`);
  }
  if (a.ex) {   // exercícios: mesmo resumo por categoria que o Garmin Connect
    const ea = a.ex.map(e => `${e[0]}:${e[1]}x${e[2]}`).sort().join(" ");
    const eb = (b.summarizedExerciseSets || []).map(e => `${e.category}:${e.sets}x${e.reps}`).sort().join(" ");
    if (ea !== eb) linhas.push(`exercícios: leitor ${ea} × api ${eb}`);
  }
  const za = (a.z || [0, 0, 0, 0, 0]).join(",");
  if (za !== x.z && za.split(",").some((n, i) => Math.abs(n - x.z.split(",")[i]) > 2)) linhas.push(`zonas: ${za} × ${x.z}`);
  if (linhas.length) dif++; else ok++;
  console.log(`${a.d} ${a.t.padEnd(20)} "${a.n}" / api "${x.nome}"${linhas.length ? "\n   " + linhas.join("\n   ") : "  ✓"}`);
}
console.log(`\n${ok} iguais, ${dif} com diferença`);
