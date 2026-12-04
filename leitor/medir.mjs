// Mede o tempo real do pacote do navegador (dist/leitor.js) lendo uma pasta de .zip/.fit.
// Uso: node medir.mjs <pasta>
import { readFileSync, readdirSync } from "node:fs";
import { join } from "node:path";
import vm from "node:vm";

const pasta = process.argv[2];
const ctx = { File, Blob, Uint8Array, ArrayBuffer, DataView, TextDecoder, setTimeout, console, Promise, Symbol, Object, Math, Date, JSON, Error, TypeError, RangeError };
vm.createContext(ctx);
vm.runInContext(readFileSync(new URL("./dist/leitor.js", import.meta.url), "utf8") + ";this.LeitorGarmin=LeitorGarmin;", ctx);
const arquivos = readdirSync(pasta).filter(f => /\.(zip|fit)$/i.test(f)).map(f => new File([readFileSync(join(pasta, f))], f));
const t0 = performance.now();
const r = await ctx.LeitorGarmin.lerArquivos(arquivos);
console.log(`${r.atividades.length} atividades de ${r.arquivos} arquivos, ${r.erros} erros, em ${Math.round(performance.now() - t0)} ms`);
console.log("perfil:", JSON.stringify(r.perfil));
