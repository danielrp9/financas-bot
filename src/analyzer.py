import calendar
import re
from collections import defaultdict
from datetime import datetime
from typing import Dict, List, Optional, Tuple

_REGEX_PARCELA = re.compile(
    r"(?:\bparc(?:ela)?\s*|\s)(\d{1,2})\s*/\s*(\d{1,2})\b",
    re.IGNORECASE,
)


def _extrair_parcela(descricao: str) -> Optional[Tuple[int, int]]:
    match = _REGEX_PARCELA.search(descricao or "")
    if not match:
        return None
    atual = int(match.group(1))
    total = int(match.group(2))
    if 1 <= atual <= total <= 48 and total > 1:
        return atual, total
    return None


def gerar_resumo(
    contas: List[Dict],
    transacoes: List[Dict],
    config_regras: Dict,
    fonte: str,
) -> Dict:
    agora = datetime.now()
    mes_atual = agora.strftime("%Y-%m")
    ultimo_dia_mes = calendar.monthrange(agora.year, agora.month)[1]
    dias_restantes = max(1, ultimo_dia_mes - agora.day + 1)

    receitas_total = 0.0
    gastos_mes_atual = 0.0
    gastos_fixos = 0.0
    gastos_variaveis = 0.0
    ponte_em_aberto = 0.0

    por_etiqueta_raw = defaultdict(lambda: {"total": 0.0, "tipo": "variavel", "qtd": 0})
    por_conta_gasto_mes = defaultdict(float)
    a_revisar = []
    parcelas_em_andamento = []
    parcelas_vistas = set()

    for tx in transacoes:
        data_tx = tx.get("data", "")
        eh_mes_atual = data_tx.startswith(mes_atual)
        classe = tx["classificacao"]
        valor = float(tx["valor"])
        valor_abs = float(tx["valor_abs"])

        # Detecta parcelas futuras mesmo que a compra tenha sido lançada antes do mês atual
        if classe == "gasto" and not tx["ignorar_no_gasto"]:
            info_parcela = _extrair_parcela(tx.get("descricao", ""))
            if info_parcela:
                atual, total = info_parcela
                restantes = total - atual
                if restantes > 0:
                    chave_unica = (tx.get("conta_id", ""), tx.get("descricao", ""), valor_abs)
                    if chave_unica not in parcelas_vistas:
                        parcelas_vistas.add(chave_unica)
                        parcelas_em_andamento.append(
                            {
                                "data": data_tx,
                                "banco": tx["banco"],
                                "descricao": tx["descricao"],
                                "parcela_atual": atual,
                                "total_parcelas": total,
                                "parcelas_restantes": restantes,
                                "valor_parcela": round(valor_abs, 2),
                                "total_futuro": round(valor_abs * restantes, 2),
                            }
                        )

        # Para o restante dos totais, considera apenas o mês atual (evita somar passado)
        if not eh_mes_atual:
            continue

        if classe == "receita":
            receitas_total += valor
        elif classe == "ponte_cobertura":
            ponte_em_aberto += valor_abs
        elif classe == "gasto" and not tx["ignorar_no_gasto"]:
            gastos_mes_atual += valor_abs
            por_conta_gasto_mes[tx.get("conta_id", "")] += valor_abs

            etiqueta = tx["etiqueta"]
            tipo = tx["tipo_etiqueta"]
            por_etiqueta_raw[etiqueta]["total"] += valor_abs
            por_etiqueta_raw[etiqueta]["tipo"] = tipo
            por_etiqueta_raw[etiqueta]["qtd"] += 1

            if tipo == "fixo":
                gastos_fixos += valor_abs
            elif tipo == "variavel":
                gastos_variaveis += valor_abs
            elif tipo == "pendente":
                a_revisar.append(
                    {
                        "data": data_tx,
                        "banco": tx["banco"],
                        "descricao": tx["descricao"],
                        "valor": valor_abs,
                    }
                )

    tetos = {r["nome"]: float(r.get("teto_mensal", 0.0)) for r in config_regras.get("etiquetas", [])}

    por_etiqueta = []
    for nome, info in sorted(por_etiqueta_raw.items(), key=lambda x: x[1]["total"], reverse=True):
        total = round(info["total"], 2)
        pct = round((total / gastos_mes_atual * 100), 1) if gastos_mes_atual > 0 else 0.0
        teto = tetos.get(nome, 0.0)
        por_etiqueta.append(
            {
                "nome": nome,
                "tipo": info["tipo"],
                "total": total,
                "percentual": pct,
                "qtd": info["qtd"],
                "teto_mensal": teto if teto > 0 else None,
                "acima_do_teto": (total > teto) if teto > 0 else False,
            }
        )

    limite_total = 0.0
    limite_disponivel_total = 0.0
    saldo_contas_corrente = 0.0
    faturas_total = 0.0
    contas_resumo = []
    faturas_detalhe = []

    for c in contas:
        tipo = c.get("tipo")
        fatura_atual = float(c.get("fatura_atual", 0.0))
        if tipo == "BANK":
            saldo_contas_corrente += float(c.get("saldo", 0.0))
        elif tipo == "CREDIT":
            limite_total += float(c.get("limite_total", 0.0))
            limite_disponivel_total += float(c.get("limite_disponivel", 0.0))
            faturas_total += fatura_atual
            if fatura_atual > 0 or float(c.get("limite_total", 0.0)) > 0:
                faturas_detalhe.append(
                    {
                        "banco": c.get("banco"),
                        "fatura_atual": round(fatura_atual, 2),
                        "vencimento_fatura": c.get("vencimento_fatura"),
                        "limite_disponivel": round(float(c.get("limite_disponivel", 0.0)), 2),
                        "limite_total": round(float(c.get("limite_total", 0.0)), 2),
                    }
                )

        contas_resumo.append(
            {
                "banco": c.get("banco"),
                "papel": c.get("papel"),
                "tipo": tipo,
                "saldo": round(float(c.get("saldo", 0.0)), 2),
                "limite_total": round(float(c.get("limite_total", 0.0)), 2),
                "limite_disponivel": round(float(c.get("limite_disponivel", 0.0)), 2),
                "fatura_atual": round(fatura_atual, 2),
                "vencimento_fatura": c.get("vencimento_fatura"),
                "gasto_classificado_mes": round(por_conta_gasto_mes.get(c.get("id", ""), 0.0), 2),
            }
        )

    limite_usado_total = max(0.0, limite_total - limite_disponivel_total)
    limite_usado_pct = round((limite_usado_total / limite_total * 100), 1) if limite_total > 0 else 0.0

    # Comprometimento atual para o futuro: faturas a pagar + ponte em aberto
    total_parcelas_futuras = sum(p["total_futuro"] for p in parcelas_em_andamento)
    comprometido_atual = faturas_total + ponte_em_aberto

    # Sobra estimada considerando a receita do mês vs o que está aberto nas faturas + saldo em conta
    saldo_disponivel_pos_faturas = (saldo_contas_corrente + receitas_total) - comprometido_atual
    media_diaria_disponivel = saldo_disponivel_pos_faturas / dias_restantes if saldo_disponivel_pos_faturas > 0 else 0.0

    pct_fatura_sobre_receita = (
        (comprometido_atual / receitas_total * 100) if receitas_total > 0 else (100.0 if comprometido_atual > 0 else 0.0)
    )
    regras_sem = config_regras.get("limites_semaforo", {})
    lim_amarelo = float(regras_sem.get("amarelo_percentual_comprometido", 75.0))
    lim_vermelho = float(regras_sem.get("vermelho_percentual_comprometido", 95.0))

    if saldo_disponivel_pos_faturas < 0 or pct_fatura_sobre_receita >= lim_vermelho or limite_usado_pct >= 85.0:
        semaforo = "vermelho"
    elif ponte_em_aberto > 0 or pct_fatura_sobre_receita >= lim_amarelo or limite_usado_pct >= 60.0:
        semaforo = "amarelo"
    else:
        semaforo = "verde"

    ultimos_gastos = [
        {
            "data": t["data"],
            "banco": t["banco"],
            "descricao": t["descricao"],
            "etiqueta": t["etiqueta"],
            "valor": t["valor_abs"],
        }
        for t in sorted(
            [
                x
                for x in transacoes
                if x.get("data", "").startswith(mes_atual)
                and x["classificacao"] == "gasto"
                and not x["ignorar_no_gasto"]
            ],
            key=lambda x: x["data"],
            reverse=True,
        )[:10]
    ]

    return {
        "atualizado_em": agora.strftime("%Y-%m-%d %H:%M:%S"),
        "mes_referencia": mes_atual,
        "fonte": fonte,
        "semaforo": semaforo,
        "compromissos_futuros": {
            "faturas_a_pagar": round(faturas_total, 2),
            "saldo_em_contas": round(saldo_contas_corrente, 2),
            "ponte_em_aberto": round(ponte_em_aberto, 2),
            "total_parcelas_futuras": round(total_parcelas_futuras, 2),
            "limite_disponivel_para_gastar": round(limite_disponivel_total, 2),
            "faturas_por_cartao": faturas_detalhe,
        },
        "parcelas_em_andamento": sorted(
            parcelas_em_andamento,
            key=lambda x: x["total_futuro"],
            reverse=True,
        ),
        "resumo_mes": {
            "receitas": round(receitas_total, 2),
            "gastos_totais": round(gastos_mes_atual, 2),
            "gastos_fixos": round(gastos_fixos, 2),
            "gastos_variaveis": round(gastos_variaveis, 2),
            "ponte_neon_picpay": round(ponte_em_aberto, 2),
            "comprometido_percentual": round(pct_fatura_sobre_receita, 1),
            "saldo_projetado": round(saldo_disponivel_pos_faturas, 2),
            "no_vermelho": saldo_disponivel_pos_faturas < 0,
            "dias_restantes_mes": dias_restantes,
            "media_diaria_disponivel": round(media_diaria_disponivel, 2),
        },
        "saldos_e_limites": {
            "saldo_contas": round(saldo_contas_corrente, 2),
            "faturas_abertas": round(faturas_total, 2),
            "limite_total": round(limite_total, 2),
            "limite_usado": round(limite_usado_total, 2),
            "limite_disponivel": round(limite_disponivel_total, 2),
            "limite_usado_percentual": limite_usado_pct,
        },
        "contas": contas_resumo,
        "por_etiqueta": por_etiqueta,
        "a_revisar": a_revisar,
        "ultimos_gastos": ultimos_gastos,
    }