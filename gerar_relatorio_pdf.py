"""Gera o PDF resumido (o que melhorou e o que piorou de A para B) direto, sem abrir o navegador.
É o mesmo PDF do botão "Gerar PDF resumido" em Comparar e evolução > Comparar dois períodos.

Uso:  python gerar_relatorio_pdf.py
        (todas as corridas; A = 3 primeiros meses, B = 3 últimos meses)
      python gerar_relatorio_pdf.py --tipo strength_training --a 2025-12:2026-02 --b 2026-10:2026-12 --versao 2

--tipo aceita os valores da lista "Tipo de atividade" do painel: g:corrida, g:natacao, g:bike,
running, strength_training, lap_swimming...
Usa o dashboard mais recente (dashboard_garmin_V*.html) e o Chrome ou Edge instalado.
"""
import argparse
import re
import subprocess
from pathlib import Path

BASE = Path(__file__).resolve().parent
NAVEGADORES = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
]


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--tipo", default="g:corrida")
    p.add_argument("--a", help="período A, ex.: 2025-12:2026-02")
    p.add_argument("--b", help="período B, ex.: 2026-10:2026-12")
    p.add_argument("--versao", default="1")
    args = p.parse_args()

    dashs = sorted(BASE.glob("dashboard_garmin_V*.html"), key=lambda f: int(re.search(r"V(\d+)", f.name).group(1)))
    if not dashs:
        raise SystemExit("Nenhum dashboard encontrado: rode antes  python gerar_dashboard.py")
    nav = next((n for n in NAVEGADORES if Path(n).exists()), None)
    if not nav:
        raise SystemExit("Chrome ou Edge não encontrado.")

    periodos = f"/{args.a}/{args.b}" if args.a and args.b else ""
    pasta = BASE / "relatorios"
    pasta.mkdir(exist_ok=True)
    sufixo = f"_{args.a.replace(':', '_a_')}_x_{args.b.replace(':', '_a_')}" if periodos else ""
    saida = pasta / f"resumo_evolucao_{args.tipo.replace(':', '-')}{sufixo}_V{args.versao}.pdf"
    url = dashs[-1].resolve().as_uri() + f"#comparar/{args.tipo}{periodos}"
    subprocess.run([nav, "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
                    f"--print-to-pdf={saida}", url], check=True, capture_output=True)
    print(f"PDF gerado: {saida}  (a partir de {dashs[-1].name})")


if __name__ == "__main__":
    main()
