"""Gera o PDF resumido (o que melhorou e o que piorou, antes × agora) direto, sem abrir o navegador.
É o mesmo PDF do botão "Gerar PDF resumido" em Comparar e evolução > Antes × agora.

Uso:  python gerar_relatorio_pdf.py
        (todas as corridas; últimos 3 meses × 3 meses anteriores)
      python gerar_relatorio_pdf.py --comparar centro:2025-03
        (desde a entrada no centro em mar/2025)
      python gerar_relatorio_pdf.py --tipo strength_training --comparar ano
      python gerar_relatorio_pdf.py --a 2025-12:2026-02 --b 2026-10:2026-12
        (meses escolhidos: antes = --a, agora = --b)

--comparar: ult3 (padrão), mes, ano ou centro:AAAA-MM.
--tipo aceita os valores da lista "Tipo de atividade" do painel: g:corrida, g:natacao, g:bike,
running, strength_training, lap_swimming...
Usa o dashboard_garmin.html (versão atual) e o Chrome ou Edge instalado.
"""
import argparse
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
    p.add_argument("--comparar", default="ult3", help="ult3, mes, ano ou centro:AAAA-MM")
    p.add_argument("--a", help="antes, ex.: 2025-12:2026-02 (com --b, substitui --comparar)")
    p.add_argument("--b", help="agora, ex.: 2026-10:2026-12")
    args = p.parse_args()

    dash = BASE / "dashboard_garmin.html"
    if not dash.exists():
        raise SystemExit("Nenhum dashboard encontrado: rode antes  python gerar_dashboard.py")
    nav = next((n for n in NAVEGADORES if Path(n).exists()), None)
    if not nav:
        raise SystemExit("Chrome ou Edge não encontrado.")

    if args.a and args.b:
        rota, sufixo = f"{args.a}/{args.b}", f"{args.a.replace(':', '_a_')}_x_{args.b.replace(':', '_a_')}"
    else:
        rota, sufixo = args.comparar, args.comparar.replace(":", "_")
    pasta = BASE / "relatorios"
    pasta.mkdir(exist_ok=True)
    saida = pasta / f"resumo_evolucao_{args.tipo.replace(':', '-')}_{sufixo}.pdf"
    url = dash.resolve().as_uri() + f"#comparar/{args.tipo}/{rota}/pdf"
    subprocess.run([nav, "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
                    f"--print-to-pdf={saida}", url], check=True, capture_output=True)
    print(f"PDF gerado: {saida}  (a partir de {dash.name})")


if __name__ == "__main__":
    main()
