#!/usr/bin/env python3
"""
Teste local sem tocar na rede.

Monta casos sinteticos que exercitam cada ramo da classificacao e gera a pagina
a partir deles, para voce conferir a logica e o visual antes de rodar o coletor
de verdade. Os numeros aqui sao INVENTADOS - servem so para testar o codigo.

    python teste_local.py && python gerar_site.py
"""

import datetime as dt
import json

from coletor import LIMIARES, _seguir_silencio, classificar

CASOS = [
    # (descricao esperada, projeto)
    ("ativo normal", {
        "nome": "Token movimentado", "categoria": "Token", "emissor": "rTESTE1",
        "site": "exemplo.test", "holders": 12000, "tx_janela": 4200,
        "dias_sem_atividade": 0, "site_ok": True, "blackholed": False,
        "trocas_24h": 300, "variacao_holders": 4.2}),
    ("emissor blackholed com vida", {
        "nome": "Token blackholed vivo", "categoria": "Token", "emissor": "rTESTE2",
        "site": "exemplo.test", "holders": 8000, "tx_janela": 0,
        "dias_sem_atividade": 900, "site_ok": True, "blackholed": True,
        "trocas_24h": 45}),
    ("emissor blackholed sem negociacao", {
        "nome": "Token blackholed quieto", "categoria": "Token", "emissor": "rTESTE3",
        "site": "", "holders": 900, "tx_janela": 0, "dias_sem_atividade": 1200,
        "site_ok": None, "blackholed": True, "trocas_24h": 0}),
    ("blackholed quieto ha mais de um mes vira morrendo", {
        "nome": "Token blackholed esquecido", "categoria": "Token", "emissor": "rTESTE11",
        "site": "", "holders": 600, "tx_janela": 0, "dias_sem_atividade": 900,
        "site_ok": None, "blackholed": True, "trocas_7d": 0,
        "medido_em": "2026-10-05T12:00:00+00:00",
        "sem_negociacao_desde": "2026-09-01T12:00:00+00:00",
        "leituras_sem_negociacao": 5}),
    ("morrendo por volume baixo", {
        "nome": "Token minguando", "categoria": "Token", "emissor": "rTESTE4",
        "site": "exemplo.test", "holders": 400, "tx_janela": 60,
        "dias_sem_atividade": 2, "site_ok": True, "blackholed": False,
        "trocas_24h": 1, "variacao_holders": -11.5}),
    ("parado", {
        "nome": "Projeto encostado", "categoria": "Token", "emissor": "rTESTE5",
        "site": "exemplo.test", "holders": 150, "tx_janela": 3,
        "dias_sem_atividade": 120, "site_ok": True, "blackholed": False,
        "trocas_24h": 0}),
    ("morto por tempo", {
        "nome": "Projeto da onda de NFT", "categoria": "Token", "emissor": "rTESTE6",
        "site": "exemplo.test", "holders": 80, "tx_janela": 0,
        "dias_sem_atividade": 800, "site_ok": False, "blackholed": False,
        "trocas_24h": 0}),
    ("morto por site fora do ar", {
        "nome": "Projeto sumido", "categoria": "Token", "emissor": "rTESTE7",
        "site": "exemplo.test", "holders": 30, "tx_janela": 2,
        "dias_sem_atividade": 40, "site_ok": False, "blackholed": False,
        "trocas_24h": 0}),
    ("ferramenta sem token, viva", {
        "nome": "Explorador qualquer", "categoria": "Explorador",
        "site": "exemplo.test", "site_ok": True, "dias_sem_atividade": None}),
    ("ferramenta sem token, morta", {
        "nome": "Ferramenta abandonada", "categoria": "Ferramenta",
        "site": "exemplo.test", "site_ok": False, "dias_sem_atividade": None}),
    ("indeterminado", {
        "nome": "Conta que nao respondeu", "categoria": "Token", "emissor": "rTESTE8",
        "site": "", "holders": 0, "tx_janela": 0, "dias_sem_atividade": None,
        "site_ok": None, "blackholed": False, "trocas_24h": 0}),
    # IOU de gateway: a mesma medicao que mataria uma memecoin, mas aqui a
    # palavra "morto" seria afirmacao sobre uma promessa de resgate.
    ("IOU de fiat que seria morto", {
        "nome": "Gateway de iene", "categoria": "Token", "emissor": "rTESTE9",
        "moeda": "JPY", "site": "exemplo.test", "holders": 300, "tx_janela": 1,
        "dias_sem_atividade": 400, "site_ok": False, "blackholed": False,
        "trocas_24h": 0}),
    ("IOU de metal que seria morrendo", {
        "nome": "Gateway de ouro", "categoria": "Token", "emissor": "rTESTE10",
        "moeda": "XAU", "site": "exemplo.test", "holders": 900, "tx_janela": 40,
        "dias_sem_atividade": 3, "site_ok": True, "blackholed": True,
        "trocas_7d": 0}),
]


def conferir_regra_do_iou() -> None:
    """A regra tira o VEREDITO e nada mais: a medicao que o sustentaria continua
    no texto, e token que nao e IOU segue sendo julgado normalmente."""
    iou = dict(dict(CASOS)["IOU de fiat que seria morto"])
    situacao, motivo = classificar(iou)
    memecoin = dict(iou, nome="Memecoin", moeda="WOOF")
    falhas = []
    if situacao != "indeterminado":
        falhas.append(f"IOU de fiat recebeu veredito: {situacao}")
    if "400 days" not in motivo:
        falhas.append("o motivo perdeu a medicao original")
    if classificar(memecoin)[0] != "morto":
        falhas.append("a regra vazou para token que nao e IOU")
    print("\nRegra do IOU de resgate")
    for f in falhas:
        print("  FALHA", f)
    if falhas:
        raise SystemExit(1)
    print("  ok   veredito suprimido, medicao preservada, sem vazamento")


def conferir_persistencia() -> None:
    """Uma semana quieta e quiet; so o silencio que se repete por quieto_dias
    vira fading. Negociacao zera a sequencia, falta de dado nao mexe nela, e
    duas corridas no mesmo dia contam como uma leitura."""
    base = {"nome": "T", "categoria": "Token", "emissor": "rQ", "holders": 900,
            "tx_janela": 0, "dias_sem_atividade": 900, "blackholed": True}
    falhas = []

    def leitura(dia, trocas, anterior):
        novo = dict(base, medido_em=f"2026-{dia}T12:00:00+00:00", trocas_7d=trocas)
        _seguir_silencio(novo, anterior)
        return novo

    a = leitura("09-01", 0, None)
    if classificar(a)[0] != "quieto":
        falhas.append("primeira semana quieta ja virou veredito")
    b = leitura("09-01", 0, a)  # corrida de reparo no mesmo dia
    if b.get("leituras_sem_negociacao") != 1:
        falhas.append("duas corridas no mesmo dia contaram como duas leituras")
    c = leitura("09-16", None, b)  # catalogo sem dado
    if c.get("sem_negociacao_desde") != a["medido_em"]:
        falhas.append("falta de dado mexeu na sequencia")
    d = leitura("09-20", 0, c)
    if classificar(d)[0] != "quieto":
        falhas.append("virou fading antes de quieto_dias")
    e = leitura("10-01", 0, d)
    if classificar(e)[0] != "morrendo":
        falhas.append(f"silencio de 30 dias nao virou fading: {classificar(e)}")
    elif "since 2026-09-01" not in classificar(e)[1]:
        falhas.append("o motivo de fading nao diz desde quando")
    f = leitura("10-02", 3, e)
    if "sem_negociacao_desde" in f or classificar(f)[0] != "ativo":
        falhas.append("negociacao nao zerou a sequencia")
    print("\nPersistencia do silencio")
    for x in falhas:
        print("  FALHA", x)
    if falhas:
        raise SystemExit(1)
    print("  ok   quiet primeiro, fading so com 30 dias, negociacao zera")


def conferir_conta_calada() -> None:
    """Leitura limpa com zero transacoes na janela e fato medido, nao "nao sei":
    o token segue julgado por detentores e negociacao. So leitura com erro fica
    indeterminada. Ate 12/2026, 413 projetos caiam em indeterminado aqui."""
    base = {"nome": "T", "categoria": "Token", "emissor": "rC", "holders": 900,
            "tx_janela": 0, "tx_emissor": 0, "tx_truncado": False,
            "dias_sem_atividade": None, "dias_sem_emissor": None,
            "blackholed": False, "site_ok": None}
    falhas = []
    casos = [
        ("negociando", dict(base, trocas_7d=12), "ativo"),
        ("blackholed negociando", dict(base, blackholed=True, trocas_7d=5), "ativo"),
        ("sem negociacao, 1a leitura", dict(base, trocas_7d=0,
            medido_em="2026-12-20T12:00:00+00:00"), "quieto"),
        ("sem negociacao ha 40 dias", dict(base, trocas_7d=0,
            medido_em="2026-12-20T12:00:00+00:00",
            sem_negociacao_desde="2026-11-10T12:00:00+00:00",
            leituras_sem_negociacao=3), "morrendo"),
        ("blackholed sem negociacao ha 40 dias", dict(base, blackholed=True,
            trocas_7d=0, medido_em="2026-12-20T12:00:00+00:00",
            sem_negociacao_desde="2026-11-10T12:00:00+00:00",
            leituras_sem_negociacao=3), "morrendo"),
        ("site fora mas negociando", dict(base, site_ok=False, trocas_7d=7), "ativo"),
        ("site fora e sem negociacao", dict(base, site_ok=False, trocas_7d=0), "morto"),
        ("sem dado de negociacao", dict(base), "indeterminado"),
        ("leitura com erro", dict(base, trocas_7d=12, erro_leitura="slowDown"),
            "indeterminado"),
        ("leitura truncada", dict(base, trocas_7d=12, tx_truncado=True),
            "indeterminado"),
    ]
    for nome, p, esperado in casos:
        situacao, motivo = classificar(p)
        if situacao != esperado:
            falhas.append(f"{nome}: {situacao}, esperado {esperado} ({motivo})")
        elif esperado != "indeterminado" and "days ago" in motivo:
            falhas.append(f"{nome}: motivo inventa uma data de atividade")
    print("\nConta calada na janela")
    for x in falhas:
        print("  FALHA", x)
    if falhas:
        raise SystemExit(1)
    print("  ok   silencio medido segue a regua do token; erro segue 'nao sei'")


def main() -> None:
    projetos = []
    print("Classificacao dos casos de teste:\n")
    for descricao, p in CASOS:
        situacao, motivo = classificar(p)
        p["situacao"], p["motivo"] = situacao, motivo
        projetos.append(p)
        print(f"  {situacao:14} <- {descricao}")
        print(f"                  {motivo}")

    ordem = {"ativo": 0, "quieto": 1, "morrendo": 2, "parado": 3, "morto": 4, "indeterminado": 5}
    projetos.sort(key=lambda p: (ordem[p["situacao"]], -(p.get("holders") or 0)))

    dados = {
        "gerado_em": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "limiares": LIMIARES,
        "total": len(projetos),
        "contagem": {s: sum(1 for p in projetos if p["situacao"] == s) for s in ordem},
        "projetos": projetos,
        "AVISO": "DADOS SINTETICOS DE TESTE - nao sao medicoes reais da rede",
    }
    # Arquivo proprio: escrever em dados.json apagaria a ultima coleta real.
    with open("dados_teste.json", "w", encoding="utf-8") as f:
        json.dump(dados, f, ensure_ascii=False, indent=1)
    conferir_regra_do_iou()
    conferir_persistencia()
    conferir_conta_calada()
    print("\nContagem:", dados["contagem"])
    print("dados_teste.json escrito (veja com: python gerar_site.py dados_teste.json).")


if __name__ == "__main__":
    main()
