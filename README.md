# Financas Bot

## Problema que originou o projeto

Acompanhar finanças reais usando mais de um banco e cartão de crédito gera um atrito simples e diário: o dinheiro entra em uma conta, os gastos acontecem em outra, o limite de reserva fica em um terceiro cartão e as compras parceladas se espalham pelos meses seguintes. Para responder perguntas básicas — *quanto eu já gastei no mês, onde está indo a maior parte do dinheiro, quanto ainda tenho de limite livre e se vou fechar a fatura no vermelho* — era preciso abrir vários aplicativos bancários diferentes e somar tudo de cabeça.

Este projeto resolve isso centralizando os dados de todas as contas e cartões em um único resumo JSON (`data/resumo.json`), atualizado automaticamente na nuvem e exposto diretamente na tela inicial do celular. Sem planilha manual, sem servidor pago e sem precisar abrir aplicativo de banco toda vez que surge dúvida sobre um gasto.

---

## Fluxograma de conexão entre as partes

O diagrama abaixo mostra como cada peça isolada se conecta, deixando explícita a dependência dos **dados bancários reais via Pluggy**, das **variáveis criptografadas no GitHub Secrets** e da **camada de regras e cálculo** até o resultado exibido no celular:

```mermaid
flowchart TD
    %% Origem externa dos dados
    subgraph ORIGEM["1. Origem dos Dados Bancários Reais"]
        B1["Contas Correntes (BANK)<br/>Saldos e lançamentos reais"]
        B2["Cartões de Crédito (CREDIT)<br/>Limites, faturas e compras"]
        B1 -->|"Open Finance"| PLUGGY["Pluggy API<br/>(agrega e padroniza os bancos)"]
        B2 -->|"Open Finance"| PLUGGY
    end

    %% Configuração e segurança
    subgraph SEGREDOS["2. Credenciais & Regras"]
        SECRETS["GitHub Secrets<br/>• PLUGGY_CLIENT_ID<br/>• PLUGGY_CLIENT_SECRET<br/>• PLUGGY_ITEM_IDS<br/>• USE_MOCK (false = dados reais)"]
        REGRAS["config/regras.json<br/>• etiquetas e palavras_chave<br/>• fallback_categorias_pluggy<br/>• teto_mensal e limites_semaforo"]
    end

    %% Orquestração na nuvem
    subgraph ACTIONS["3. Automação na Nuvem (GitHub Actions)"]
        TRIGGER["Gatilho: Cron 3x/dia<br/>ou Run workflow (manual)"]
        RUNNER["Runner Ubuntu + Python<br/>Executa script de coleta"]
        TRIGGER --> RUNNER
    end

    %% Processamento algorítmico
    subgraph CORE["4. Processamento Algorítmico (src/analyzer.py)"]
        FILTER["Filtra mês atual (YYYY-MM)<br/>e detecta parcelas futuras (regex)"]
        CLASSIFY["Classifica cada gasto:<br/>fixo / variável / ponte_cobertura / Revisar"]
        CALC["Calcula indicadores:<br/>• saldo_projetado<br/>• media_diaria_disponivel (Livre/dia)<br/>• limite_usado_percentual<br/>• semaforo (verde / amarelo / vermelho)"]
        FILTER --> CLASSIFY --> CALC
    end

    %% Persistência
    subgraph REPO["5. Repositório Privado (GitHub)"]
        JSON["data/resumo.json<br/>(commit automático pelo Actions)"]
        PAT["Fine-grained Token<br/>(Contents: Read-only)"]
    end

    %% Consumo
    subgraph CONSUMO["6. Consumo no Dispositivo"]
        IOS["iOS: Scriptable<br/>Widget Grande / Médio na tela inicial"]
        OUTROS["Alternativas (Android / Web)<br/>KWGT, Tasker, HTTP Shortcuts ou Dashboard"]
    end

    %% Conexões entre os blocos
    SECRETS -->|"Injeta variáveis de ambiente"| RUNNER
    PLUGGY -->|"Autentica via Client ID/Secret<br/>e lê contas pelos Item IDs"| RUNNER
    RUNNER -->|"Entrega contas + transações reais"| FILTER
    REGRAS -->|"Define tags, tetos e limites"| CLASSIFY
    REGRAS -->|"Limites amarelo/vermelho"| CALC
    CALC -->|"Gera resumo consolidado"| JSON
    JSON -->|"HTTPS GET com Authorization: Bearer"| PAT
    PAT --> IOS
    PAT --> OUTROS