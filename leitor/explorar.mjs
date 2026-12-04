// Mostra o que a biblioteca extrai de um .FIT (uso: node explorar.mjs arquivo.zip|arquivo.fit [mensagens...])
import { readFileSync } from "node:fs";
import { unzipSync } from "fflate";
import FitParser from "fit-file-parser";

const [arq, ...extras] = process.argv.slice(2);
let bytes = new Uint8Array(readFileSync(arq));
if (arq.endsWith(".zip")) bytes = Object.values(unzipSync(bytes)).find(Boolean);
const curto = (k, v) => (v && typeof v === "object" && "value" in v && "reserved" in v) ? v.value
  : typeof v === "number" ? +v.toFixed(3) : Array.isArray(v) && v.every(x => x == null) ? undefined : v;

new FitParser({ force: true, speedUnit: "m/s", lengthUnit: "m", mode: "list" }).parse(bytes.buffer, (erro, d) => {
  if (erro) { console.error("ERRO", erro); return; }
  const s = { ...(d.sessions || [])[0] };
  for (const k of Object.keys(s)) if (/position|_lat|_long|phase|power_position|left_|right_/.test(k)) delete s[k];
  console.log("SESSION", JSON.stringify(s, curto));
  for (const m of ["activity_metrics", "user_metrics", "user_profile", ...extras]) {
    const v = d[m]; if (v == null) continue;
    console.log(m.toUpperCase(), JSON.stringify(Array.isArray(v) ? v.slice(0, 3) : v, curto).slice(0, 900));
  }
});
