"""Baixa todas as atividades do Garmin Connect para dados/atividades.json.

Primeira vez: preencha GARMIN_EMAIL e GARMIN_PASSWORD no arquivo .env
(copie de .env.exemplo). Depois do primeiro login o token fica em .tokens/
e a senha nem precisa mais ficar no .env.

Uso:  python baixar_atividades.py
"""
import json
import os
import sys
from datetime import date, timedelta
from pathlib import Path

from dotenv import load_dotenv
from garminconnect import Garmin

BASE = Path(__file__).resolve().parent
TOKENS = BASE / ".tokens"
SAIDA = BASE / "dados" / "atividades.json"
PERFIL = BASE / "dados" / "perfil.json"


def conectar() -> Garmin:
    load_dotenv(BASE / ".env")
    email = os.getenv("GARMIN_EMAIL")
    senha = os.getenv("GARMIN_PASSWORD")
    tem_token = TOKENS.exists() and any(TOKENS.iterdir())
    if not tem_token and (not email or not senha):
        sys.exit("Preencha GARMIN_EMAIL e GARMIN_PASSWORD no arquivo .env (veja .env.exemplo).")

    TOKENS.mkdir(exist_ok=True)
    api = Garmin(email, senha, prompt_mfa=lambda: input("Código de verificação (MFA) enviado pela Garmin: ").strip())
    # login() usa o token salvo em .tokens/ quando existe; senão entra com e-mail/senha e salva o token lá
    api.login(str(TOKENS))
    print(f"Conectado como {api.full_name or api.display_name}.")
    return api


def baixar_todas(api: Garmin) -> list:
    todas, inicio, lote = [], 0, 100
    while True:
        parte = api.get_activities(inicio, lote)
        if not parte:
            break
        todas.extend(parte)
        inicio += len(parte)
        print(f"  {len(todas)} atividades...")
        if len(parte) < lote:
            break
    return todas


def baixar_perfil(api: Garmin, primeira_data: str) -> dict:
    """Dados de perfil: cada parte é opcional (se a Garmin recusar uma, segue com as outras)."""
    hoje = date.today()
    perfil = {"atualizado_em": hoje.isoformat(), "nome": api.full_name}

    def parte(rotulo, fn):
        try:
            return fn()
        except Exception as e:
            print(f"  (sem {rotulo}: {str(e)[:80]})")
            return None

    u = parte("perfil", lambda: api.get_user_profile()["userData"]) or {}
    perfil.update({
        "sexo": u.get("gender"), "nascimento": u.get("birthDate"),
        "peso_kg": round(u["weight"] / 1000, 1) if u.get("weight") else None,
        "altura_cm": u.get("height"), "vo2max_corrida": u.get("vo2MaxRunning"),
        "vo2max_ciclismo": u.get("vo2MaxCycling"),
        "limiar_fc": u.get("lactateThresholdHeartRate"),
        "limiar_vel": u.get("lactateThresholdSpeed"),
    })
    fa = parte("idade fitness", lambda: api.get_fitnessage_data(hoje.isoformat())) or {}
    comp = fa.get("components") or {}
    perfil["idade_fitness"] = {
        "cronologica": fa.get("chronologicalAge"), "fitness": fa.get("fitnessAge"),
        "alcancavel": fa.get("achievableFitnessAge"),
        "imc": (comp.get("bmi") or {}).get("value"), "imc_meta": (comp.get("bmi") or {}).get("targetValue"),
        "dias_vigorosos_sem": (comp.get("vigorousDaysAvg") or {}).get("value"),
        "min_vigorosos_sem": (comp.get("vigorousMinutesAvg") or {}).get("value"),
    }
    hr = parte("FC do dia", lambda: api.get_heart_rates(hoje.isoformat())) or {}
    perfil["fc_repouso_hoje"] = hr.get("restingHeartRate")
    perfil["fc_repouso_media7"] = hr.get("lastSevenDaysAvgRestingHeartRate")

    # FC de repouso dia a dia desde a primeira atividade (em blocos de até 1 ano)
    serie, ini = [], date.fromisoformat(primeira_data)
    while ini <= hoje:
        fim = min(hoje, ini + timedelta(days=360))
        r = parte("histórico de FC de repouso", lambda: api.connectapi(
            f"{api.garmin_connect_rhr_url}/{api.display_name}",
            params={"fromDate": ini.isoformat(), "untilDate": fim.isoformat(), "metricId": 60})) or {}
        for x in ((r.get("allMetrics") or {}).get("metricsMap") or {}).get("WELLNESS_RESTING_HEART_RATE", []):
            if x.get("value"):
                serie.append([x["calendarDate"], round(x["value"])])
        ini = fim + timedelta(days=1)
    perfil["fc_repouso_serie"] = serie

    perfil["previsoes"] = parte("previsões de prova", api.get_race_predictions)
    ini_prev = max(date.fromisoformat(primeira_data), hoje - timedelta(days=364))
    perfil["previsoes_mensais"] = parte("histórico de previsões", lambda: api.get_race_predictions(
        ini_prev.isoformat(), hoje.isoformat(), "monthly"))
    perfil["recordes"] = parte("recordes", api.get_personal_record) or []
    disp = parte("relógio", api.get_devices) or []
    perfil["relogios"] = [{"nome": d.get("productDisplayName") or d.get("displayName"),
                           "firmware": d.get("currentFirmwareVersion"),
                           "registrado": d.get("registeredDate"), "imagem": d.get("imageUrl")} for d in disp]
    return perfil


def main():
    api = conectar()
    atividades = baixar_todas(api)
    SAIDA.parent.mkdir(exist_ok=True)
    SAIDA.write_text(json.dumps(atividades, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Pronto: {len(atividades)} atividades salvas em {SAIDA}")

    print("Baixando dados de perfil...")
    primeira = min((a.get("startTimeLocal") or "9999")[:10] for a in atividades) if atividades else date.today().isoformat()
    perfil = baixar_perfil(api, primeira)
    PERFIL.write_text(json.dumps(perfil, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Perfil salvo em {PERFIL} ({len(perfil.get('fc_repouso_serie', []))} dias de FC de repouso, "
          f"{len(perfil.get('recordes', []))} recordes)")


if __name__ == "__main__":
    main()
