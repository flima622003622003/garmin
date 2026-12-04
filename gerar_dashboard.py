"""Gera o dashboard HTML a partir de dados/atividades.json.

Uso:  python gerar_dashboard.py              (gera dashboard_garmin.html com a próxima versão;
                                               a anterior fica guardada como dashboard_garmin_V<n>.html)
      python gerar_dashboard.py --versao 7   (força o número da versão)
      python gerar_dashboard.py --entrada outro.json --saida teste.html
"""
import argparse
import json
import re
from datetime import datetime
from pathlib import Path

BASE = Path(__file__).resolve().parent


def enxugar(a: dict) -> dict:
    """Mantém só os campos usados pelo dashboard, com nomes curtos (deixa o HTML leve).
    Campo ausente ou zero fica de fora: o dashboard só mostra a métrica onde há dado."""
    tipo = (a.get("activityType") or {}).get("typeKey") or "other"

    def v(k):
        x = a.get(k)
        return x if isinstance(x, (int, float)) and not isinstance(x, bool) and x else 0

    dist = v("distance")
    dur = v("duration") or v("elapsedDuration")
    vel = v("averageSpeed")
    r = {
        "id": a.get("activityId"),
        "d": (a.get("startTimeLocal") or "")[:16],
        "n": a.get("activityName") or "",
        "t": tipo,
        "s": round(dur),
        "km": round(dist / 1000, 3),
        "cal": round(v("calories")),
        "fc": round(v("averageHR")),
        "fcx": round(v("maxHR")),
        "te": round(v("aerobicTrainingEffect"), 1),
        "tan": round(v("anaerobicTrainingEffect"), 1),
        "elev": round(v("elevationGain")),
        "passos": round(v("steps")),
        "bb": -round(v("differenceBodyBattery")),          # Body Battery gasto (positivo)
        "imv": round(v("vigorousIntensityMinutes")),
        "imm": round(v("moderateIntensityMinutes")),
        "cad": round(v("averageRunningCadenceInStepsPerMinute")),
        "pas": round(v("avgStrideLength")),                  # cm
        "gct": round(v("avgGroundContactTime")),             # ms
        "ov": round(v("avgVerticalOscillation"), 1),         # cm
        "vr": round(v("avgVerticalRatio"), 1),               # %
        "pot": round(v("avgPower")),
        "potn": round(v("normPower")),
        "vo2": round(v("vO2MaxValue")),
        "b1": round(v("fastestSplit_1000")),
        "b5": round(v("fastestSplit_5000")),
        "b10": round(v("fastestSplit_10000")),
        "swolf": round(v("averageSwolf")),
        "brc": round(v("averageSwimCadenceInStrokesPerMinute")),
        "b100": round(v("fastestSplit_100")),
    }
    z = [round(v(f"hrTimeInZone_{i}")) for i in range(1, 6)]
    if sum(z):
        r["z"] = z

    if dist and vel:
        if "swim" in tipo:
            r["p100"] = round(100 / vel)                     # s por 100 m
            r["bd"] = round(v("avgStrokeDistance"), 2)        # só vem em águas abertas
        elif "cycl" in tipo or "bik" in tipo or "ride" in tipo:
            r["vel"] = round(vel * 3.6, 1)                   # km/h
        else:
            r["pace"] = round(1000 / vel)                    # s por km
    # tipos sem passada/corrida não devem herdar cadência de passos de corrida duplicada
    if "swim" in tipo:
        r["cad"] = 0

    if tipo == "strength_training":
        ex = []
        for e in a.get("summarizedExerciseSets") or []:
            ex.append([e.get("category") or "UNKNOWN", e.get("sets") or 0, e.get("reps") or 0,
                       round((e.get("volume") or 0) / 1000), round((e.get("maxWeight") or 0) / 1000, 1)])
        r["se"] = a.get("totalSets") or sum(x[1] for x in ex)
        r["re"] = a.get("totalReps") or sum(x[2] for x in ex)
        r["ex"] = ex

    return {k: x for k, x in r.items() if x or k in ("id", "d", "n", "t", "s")}


# tipos de recorde pessoal da Garmin (typeId). Os não listados são ignorados por não terem rótulo confirmado.
RECORDES = {
    1: ("Corrida: 1 km", "tempo"), 2: ("Corrida: 1 milha", "tempo"), 3: ("Corrida: 5 km", "tempo"),
    4: ("Corrida: 10 km", "tempo"), 5: ("Corrida: meia maratona", "tempo"), 6: ("Corrida: maratona", "tempo"),
    7: ("Corrida mais longa", "dist"), 8: ("Pedal mais longo", "dist"),
    12: ("Mais passos em um dia", "num"), 13: ("Mais passos em uma semana", "num"), 14: ("Mais passos em um mês", "num"),
    17: ("Nado mais longo", "dist"), 18: ("Natação: 100 m", "tempo"), 20: ("Natação: 400 m", "tempo"),
    22: ("Natação: 750 m", "tempo"), 23: ("Natação: 1.000 m", "tempo"),
}


def enxugar_perfil(p: dict) -> dict:
    if not p:
        return {}
    prev = p.get("previsoes") or {}
    pv = lambda x: [x.get("time5K"), x.get("time10K"), x.get("timeHalfMarathon"), x.get("timeMarathon")]
    rec = []
    for r in p.get("recordes") or []:
        if r.get("typeId") in RECORDES and r.get("value"):
            rot, tipo = RECORDES[r["typeId"]]
            data = (r.get("actStartDateTimeInGMTFormatted") or r.get("prStartTimeGmtFormatted") or "")[:10]
            rec.append([r["typeId"], rot, tipo, r["value"], data, r.get("activityName") or ""])
    rec.sort(key=lambda x: x[0])
    rel = (p.get("relogios") or [{}])[0]
    return {
        "nome": p.get("nome"), "sexo": p.get("sexo"), "nasc": p.get("nascimento"),
        "peso": p.get("peso_kg"), "alt": p.get("altura_cm"), "vo2": p.get("vo2max_corrida"),
        "ifit": p.get("idade_fitness") or {}, "rhrHoje": p.get("fc_repouso_hoje"), "rhr7": p.get("fc_repouso_media7"),
        "rhr": p.get("fc_repouso_serie") or [],
        "prev": pv(prev) if prev else None,
        "prevm": [[x["calendarDate"][:7]] + pv(x) for x in (p.get("previsoes_mensais") or []) if x.get("calendarDate")],
        "rec": rec, "relogio": rel.get("nome"), "firmware": rel.get("firmware"),
        "atualizado": p.get("atualizado_em"),
    }


ATUAL = BASE / "dashboard_garmin.html"          # nome fixo: sempre a versão mais nova


def versao_de(arq: Path):
    """Lê a versão gravada no <title> de um dashboard já gerado."""
    m = re.search(r"<title>[^<]*V(\d+)</title>", arq.read_text(encoding="utf-8", errors="ignore")[:2000]) if arq.exists() else None
    return int(m.group(1)) if m else None


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--entrada", default=str(BASE / "dados" / "atividades.json"))
    p.add_argument("--versao", default=None, help="padrão: versão do dashboard_garmin.html atual + 1")
    p.add_argument("--saida", default=None, help="gera só este arquivo, sem mexer no dashboard_garmin.html")
    args = p.parse_args()

    anterior = versao_de(ATUAL)
    versao = args.versao or str((anterior or 0) + 1)

    brutas = json.loads(Path(args.entrada).read_text(encoding="utf-8"))
    dados = [enxugar(a) for a in brutas if a.get("startTimeLocal")]

    arq_perfil = Path(args.entrada).with_name("perfil.json")
    perfil = enxugar_perfil(json.loads(arq_perfil.read_text(encoding="utf-8"))) if arq_perfil.exists() else {}

    modelo = (BASE / "dashboard_modelo.html").read_text(encoding="utf-8")
    # leitor de arquivos da Garmin (leitor/dist/leitor.js, gerado com: cd leitor && npm run build)
    arq_leitor = BASE / "leitor" / "dist" / "leitor.js"
    if arq_leitor.exists():
        modelo = modelo.replace("/*__LEITOR__*/", arq_leitor.read_text(encoding="utf-8"))
    else:
        print("Aviso: leitor/dist/leitor.js não encontrado; o botão Carregar meus dados não vai funcionar.")
    html = (modelo
            .replace("/*__DADOS__*/[]", json.dumps(dados, ensure_ascii=False, separators=(",", ":")))
            .replace("/*__PERFIL__*/{}", json.dumps(perfil, ensure_ascii=False, separators=(",", ":")))
            .replace("__GERADO_EM__", datetime.now().strftime("%d/%m/%Y %H:%M"))
            .replace("__VERSAO__", versao)
            .replace("__NOME__", next((a.get("ownerFullName") for a in brutas if a.get("ownerFullName")), "")))

    if args.saida:
        Path(args.saida).write_text(html, encoding="utf-8")
        print(f"Dashboard gerado: {args.saida}  ({len(dados)} atividades)")
        return

    # a versão anterior vira a única cópia com número (reserva); as demais cópias numeradas saem
    # (regerar com o mesmo número só substitui o dashboard_garmin.html e mantém a cópia que já existe)
    copia = None
    if anterior and str(anterior) != versao:
        copia = BASE / f"dashboard_garmin_V{anterior}.html"
        copia.write_bytes(ATUAL.read_bytes())
        for velha in BASE.glob("dashboard_garmin_V*.html"):
            if velha != copia:
                velha.unlink()
                print(f"Cópia antiga apagada: {velha.name}")
    ATUAL.write_text(html, encoding="utf-8")
    print(f"Dashboard gerado: {ATUAL.name} (V{versao}, {len(dados)} atividades)"
          + (f"; cópia da anterior: {copia.name}" if copia else ""))


if __name__ == "__main__":
    main()
