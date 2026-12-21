import json
import os
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Tuple

import requests

PLUGGY_BASE_URL = "https://api.pluggy.ai"


def _carregar_mock(mock_path: Path) -> Tuple[List[Dict], List[Dict]]:
    with open(mock_path, "r", encoding="utf-8") as f:
        dados = json.load(f)
    return dados.get("contas", []), dados.get("transacoes", [])


def _obter_api_key(client_id: str, client_secret: str) -> str:
    resp = requests.post(
        f"{PLUGGY_BASE_URL}/auth",
        json={"clientId": client_id, "clientSecret": client_secret},
        timeout=30,
    )
    resp.raise_for_status()
    return resp.json()["apiKey"]


def _coletar_transacoes_v2(
    headers: Dict[str, str],
    account_id: str,
    date_from: str,
) -> List[Dict]:
    transacoes_brutas: List[Dict] = []

    url = f"{PLUGGY_BASE_URL}/v2/transactions"
    params = {
        "accountId": account_id,
        "dateFrom": date_from,
    }

    while url:
        tx_resp = requests.get(url, params=params, headers=headers, timeout=30)
        tx_resp.raise_for_status()
        payload = tx_resp.json()

        transacoes_brutas.extend(payload.get("results", []))

        next_query = payload.get("next")
        if next_query:
            if next_query.startswith("http"):
                url = next_query
            elif next_query.startswith("?"):
                url = f"{PLUGGY_BASE_URL}/v2/transactions{next_query}"
            else:
                url = f"{PLUGGY_BASE_URL}/v2/transactions?{next_query}"
            params = None
        else:
            url = ""

    return transacoes_brutas


def _coletar_pluggy(
    client_id: str,
    client_secret: str,
    item_ids: List[str],
    dias: int = 35,
) -> Tuple[List[Dict], List[Dict]]:
    api_key = _obter_api_key(client_id, client_secret)
    headers = {"X-API-KEY": api_key}

    date_from = (datetime.now() - timedelta(days=dias)).strftime("%Y-%m-%d")
    contas: List[Dict] = []
    transacoes: List[Dict] = []

    for item_id in item_ids:
        item_resp = requests.get(
            f"{PLUGGY_BASE_URL}/items/{item_id}",
            headers=headers,
            timeout=30,
        )
        item_resp.raise_for_status()
        item_data = item_resp.json()
        nome_conector = item_data.get("connector", {}).get("name", "Desconhecido")

        acc_resp = requests.get(
            f"{PLUGGY_BASE_URL}/accounts",
            params={"itemId": item_id},
            headers=headers,
            timeout=30,
        )
        acc_resp.raise_for_status()

        for acc in acc_resp.json().get("results", []):
            nome_conta = acc.get("name") or acc.get("marketingName") or nome_conector
            credit_data = acc.get("creditData") or {}
            conta_norm = {
                "id": acc.get("id"),
                "banco": nome_conta,
                "tipo": acc.get("type"),
                "subtipo": acc.get("subtype"),
                "saldo": float(acc.get("balance") or 0.0),
                "limite_total": float(credit_data.get("creditLimit") or 0.0),
                "limite_disponivel": float(credit_data.get("availableCreditLimit") or 0.0),
                "fatura_atual": abs(float(acc.get("balance") or 0.0)) if acc.get("type") == "CREDIT" else 0.0,
                "vencimento_fatura": credit_data.get("balanceDueDate"),
            }
            contas.append(conta_norm)

            tx_results = _coletar_transacoes_v2(headers, acc.get("id"), date_from)

            for tx in tx_results:
                valor = float(tx.get("amount") or 0.0)
                if tx.get("type") == "DEBIT" and valor > 0:
                    valor = -valor
                elif tx.get("type") == "CREDIT" and valor < 0:
                    valor = abs(valor)

                transacoes.append(
                    {
                        "id": tx.get("id"),
                        "conta_id": acc.get("id"),
                        "banco": nome_conta,
                        "data": (tx.get("date") or "")[:10],
                        "descricao": tx.get("description") or "",
                        "valor": valor,
                        "categoria_pluggy": tx.get("category") or "",
                    }
                )

    return contas, transacoes


def coletar_dados(base_dir: Path) -> Tuple[List[Dict], List[Dict], str]:
    use_mock = os.getenv("USE_MOCK", "true").strip().lower() in ("1", "true", "sim", "yes")
    if use_mock:
        contas, transacoes = _carregar_mock(base_dir / "data" / "mock_transacoes.json")
        return contas, transacoes, "mock"

    client_id = os.getenv("PLUGGY_CLIENT_ID", "").strip()
    client_secret = os.getenv("PLUGGY_CLIENT_SECRET", "").strip()
    item_ids_raw = os.getenv("PLUGGY_ITEM_IDS", "").strip()
    item_ids = [i.strip() for i in item_ids_raw.split(",") if i.strip()]

    if not client_id or not client_secret or not item_ids:
        raise ValueError(
            "Para USE_MOCK=false, defina PLUGGY_CLIENT_ID, PLUGGY_CLIENT_SECRET e PLUGGY_ITEM_IDS."
        )

    contas, transacoes = _coletar_pluggy(client_id, client_secret, item_ids)
    return contas, transacoes, "pluggy"