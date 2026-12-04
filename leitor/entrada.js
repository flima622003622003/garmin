// Leitor que roda no navegador do aluno: abre .zip (inclusive a exportação completa da Garmin, com zips dentro de zips)
// e .fit, converte cada atividade e devolve a lista. Nada sai do aparelho.
import { unzipSync } from "fflate";
import FitParser from "fit-file-parser";
import { converter, perfilDe } from "./converter.js";

const lerFit = bytes => new Promise((ok, erro) =>
  new FitParser({ force: true, speedUnit: "m/s", lengthUnit: "m", mode: "list" })
    .parse(bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength), (e, d) => e ? erro(e) : ok(d)));

// junta todos os .fit, abrindo zips (e zips dentro de zips); ignora o resto (JSON, imagens...)
function coletar(nome, bytes, saida) {
  if (/\.fit$/i.test(nome)) { saida.push(bytes); return; }
  if (!/\.zip$/i.test(nome)) return;
  const itens = unzipSync(bytes, { filter: f => /\.(fit|zip)$/i.test(f.name) });
  for (const [n, b] of Object.entries(itens)) coletar(n, b, saida);
}

const pausa = () => new Promise(r => setTimeout(r, 0));

export async function lerArquivos(arquivos, progresso = () => {}) {
  const fits = [];
  for (const f of arquivos) {
    progresso({ fase: "abrindo", nome: f.name });
    await pausa();
    coletar(f.name, new Uint8Array(await f.arrayBuffer()), fits);
  }
  const ativs = new Map(), perfis = [];
  let ignorados = 0, erros = 0;
  for (let i = 0; i < fits.length; i++) {
    try {
      const d = await lerFit(fits[i]);
      const a = converter(d);
      if (a) { ativs.set(a.id, a); perfis.push(perfilDe(d)); } else ignorados++;   // sem sessão = não é atividade (ex.: monitoramento diário)
    } catch (e) { erros++; }
    if (i % 10 === 0 || i === fits.length - 1) { progresso({ fase: "lendo", feitos: i + 1, total: fits.length }); await pausa(); }
  }
  // perfil: para cada campo, o valor mais recente que não seja zero
  const perfil = {};
  perfis.sort((x, y) => x.quando - y.quando).forEach(p => { for (const [k, v] of Object.entries(p)) if (v) perfil[k] = v; });
  return { atividades: [...ativs.values()], perfil, arquivos: fits.length, ignorados, erros };
}
