import json
from pathlib import Path

from dotenv import load_dotenv

from src.analyzer import gerar_resumo
from src.classifier import classificar_contas, classificar_transacoes
from src.collector import coletar_dados

BASE_DIR = Path(__file__).resolve().parent


def carregar_json(caminho: Path) -> dict:
    with open(caminho, "r", encoding="utf-8") as f:
        return json.load(f)


def main() -> None:
    load_dotenv(BASE_DIR / ".env")

    config_bancos = carregar_json(BASE_DIR / "config" / "bancos.json")
    config_regras = carregar_json(BASE_DIR / "config" / "regras.json")

    contas_brutas, transacoes_brutas, fonte = coletar_dados(BASE_DIR)

    contas = classificar_contas(contas_brutas, config_bancos)
    transacoes = classificar_transacoes(transacoes_brutas, config_bancos, config_regras)

    resumo = gerar_resumo(contas, transacoes, config_regras, fonte)

    saida_path = BASE_DIR / "data" / "resumo.json"
    with open(saida_path, "w", encoding="utf-8") as f:
        json.dump(resumo, f, ensure_ascii=False, indent=2)

    m = resumo["resumo_mes"]
    lim = resumo["saldos_e_limites"]
    print(f"Fonte: {resumo['fonte']} | Semáforo: {resumo['semaforo'].upper()}")
    print(f"Receitas: R$ {m['receitas']:.2f} | Gastos reais: R$ {m['gastos_totais']:.2f}")
    print(f"Ponte Neon->PicPay: R$ {m['ponte_neon_picpay']:.2f}")
    print(f"Saldo projetado: R$ {m['saldo_projetado']:.2f} (R$ {m['media_diaria_disponivel']:.2f}/dia)")
    print(f"Limite usado: R$ {lim['limite_usado']:.2f} / R$ {lim['limite_total']:.2f} ({lim['limite_usado_percentual']}%)")
    print(f"Resumo salvo em: {saida_path}")


if __name__ == "__main__":
    main()