import unicodedata
from typing import Dict, List, Optional, Tuple


def _normalizar(texto: str) -> str:
    sem_acento = unicodedata.normalize("NFKD", texto or "").encode("ascii", "ignore").decode("ascii")
    return " ".join(sem_acento.lower().split())


def identificar_banco(nome_banco: str, config_bancos: Dict) -> Tuple[str, str]:
    nome_norm = _normalizar(nome_banco)
    for chave, info in config_bancos.get("bancos", {}).items():
        for alias in info.get("aliases", []):
            if _normalizar(alias) in nome_norm:
                return chave, info.get("papel", "outro")
    return "outro", "outro"


def _classificar_etiqueta(descricao_norm: str, categoria_pluggy: str, papel: str, config_regras: Dict) -> Tuple[str, str]:
    for regra in config_regras.get("etiquetas", []):
        for palavra in regra.get("palavras_chave", []):
            if _normalizar(palavra) in descricao_norm:
                return regra["nome"], regra.get("tipo", "variavel")

    if papel == "gasto_mercado_livre":
        return "Mercado Livre", "variavel"

    fallback = config_regras.get("fallback_categorias_pluggy", {})
    if categoria_pluggy in fallback:
        return fallback[categoria_pluggy], "variavel"

    return "Revisar", "pendente"


def classificar_contas(contas: List[Dict], config_bancos: Dict) -> List[Dict]:
    resultado = []
    for conta in contas:
        banco_chave, papel = identificar_banco(conta.get("banco", ""), config_bancos)
        if papel == "ignorar":
            continue
        conta_enriquecida = dict(conta)
        conta_enriquecida["banco_chave"] = banco_chave
        conta_enriquecida["papel"] = papel
        resultado.append(conta_enriquecida)
    return resultado


def classificar_transacoes(
    transacoes: List[Dict],
    config_bancos: Dict,
    config_regras: Dict,
) -> List[Dict]:
    termos_transf = [_normalizar(t) for t in config_bancos.get("termos_transferencia_interna", [])]
    termos_fatura = [_normalizar(t) for t in config_bancos.get("termos_pagamento_fatura", [])]
    termos_ponte = [_normalizar(t) for t in config_bancos.get("termos_ponte_neon_picpay", [])]

    classificadas = []

    for tx in transacoes:
        banco_chave, papel = identificar_banco(tx.get("banco", ""), config_bancos)
        if papel == "ignorar":
            continue

        descricao_norm = _normalizar(tx.get("descricao", ""))
        valor = float(tx.get("valor", 0.0))
        classificacao = "gasto"
        ignorar_no_gasto = False
        etiqueta = "Outros"
        tipo_etiqueta = "variavel"

        if valor > 0:
            if papel == "receita_estagio":
                classificacao = "receita"
                etiqueta = "Receita (Estágio)"
                tipo_etiqueta = "receita"
            elif papel == "receita_auxilio":
                classificacao = "receita"
                etiqueta = "Receita (Auxílio)"
                tipo_etiqueta = "receita"
            else:
                classificacao = "entrada_outra"
                etiqueta = "Outras Entradas"
                tipo_etiqueta = "receita"
        else:
            if any(t in descricao_norm for t in termos_fatura):
                classificacao = "pagamento_fatura"
                ignorar_no_gasto = True
                etiqueta = "Pagamento de Fatura"
                tipo_etiqueta = "tecnico"
            elif papel == "reserva_limite" and any(t in descricao_norm for t in termos_ponte):
                classificacao = "ponte_cobertura"
                ignorar_no_gasto = True
                etiqueta = "Ponte Neon → PicPay"
                tipo_etiqueta = "ponte"
            elif any(t in descricao_norm for t in termos_transf) or (
                papel in ("receita_estagio", "receita_auxilio") and "pix" in descricao_norm
            ):
                classificacao = "transferencia_interna"
                ignorar_no_gasto = True
                etiqueta = "Transferência Interna"
                tipo_etiqueta = "tecnico"
            else:
                etiqueta, tipo_etiqueta = _classificar_etiqueta(
                    descricao_norm, tx.get("categoria_pluggy", ""), papel, config_regras
                )

        item = dict(tx)
        item["banco_chave"] = banco_chave
        item["papel"] = papel
        item["classificacao"] = classificacao
        item["ignorar_no_gasto"] = ignorar_no_gasto
        item["etiqueta"] = etiqueta
        item["tipo_etiqueta"] = tipo_etiqueta
        item["valor_abs"] = round(abs(valor), 2)
        classificadas.append(item)

    return classificadas