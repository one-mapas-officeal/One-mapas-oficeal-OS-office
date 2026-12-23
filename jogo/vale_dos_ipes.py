#!/usr/bin/env python3
"""Vale dos Ipês: jogo de fazenda multiplayer no navegador (celular e PC).

Rodar:   python3 vale_dos_ipes.py        -> abra http://127.0.0.1:8080
Testar:  python3 vale_dos_ipes.py --teste

Não precisa instalar nada. Variáveis: PORT (8080), HOST (0.0.0.0),
JOGO_DADOS (pasta dos saves; padrão: dados/ ao lado deste arquivo).
"""
import asyncio
import base64
import hashlib
import json
import math
import os
import random
import re
import signal
import struct
import sys
import time
from collections import deque
from pathlib import Path

PASTA = Path(os.environ.get("JOGO_DADOS", Path(__file__).resolve().parent / "dados"))
MAX_CONEXOES, MAX_FAZENDAS, MAX_ONLINE, MAX_CADASTRO = 300, 500, 8, 40
PASSO = 0.1            # segundos por tique do servidor
MIN_POR_SEG = 2        # minutos do jogo por segundo real (um dia = 10 min)
DIA_INI, DIA_FIM = 6 * 60, 26 * 60
DIAS_ESTACAO = 14
VEL = 4.6              # quadrados por segundo
ESTACOES = ["Primavera", "Verão", "Outono", "Inverno"]

# ---------------------------------------------------------------- dados do jogo
# Estas tabelas alimentam as regras, a interface e a Wiki.

# id: nome, dias, preço da semente, venda, energia, estações, dias p/ dar de novo, [desenho, cor, cor2]
CULTURAS = {
    "nabo": ("Nabo", 4, 20, 38, 12, [0], 0, ["raiz", "#f3e9f7", "#b45ac0"]),
    "batata": ("Batata", 6, 45, 85, 15, [0], 0, ["batata", "#d9a860", "#a87636"]),
    "cenoura": ("Cenoura", 5, 30, 58, 14, [0, 2], 0, ["raiz", "#f58a2c", "#c25a12"]),
    "morango": ("Morango", 8, 100, 75, 18, [0], 4, ["redondo", "#ec3b4c", "#a81c34"]),
    "tomate": ("Tomate", 8, 50, 55, 14, [1], 4, ["redondo", "#f0503a", "#b02a20"]),
    "pimenta": ("Pimenta", 5, 40, 40, 8, [1], 3, ["pimenta", "#e8322c", "#a01818"]),
    "melancia": ("Melancia", 10, 80, 230, 40, [1], 0, ["fatia", "#f25268", "#2f8f3e"]),
    "milho": ("Milho", 10, 120, 60, 16, [1, 2], 4, ["espiga", "#f8d040", "#c89820"]),
    "abobora": ("Abóbora", 11, 100, 300, 30, [2], 0, ["redondo", "#f08a24", "#b85a10"]),
    "berinjela": ("Berinjela", 5, 25, 58, 13, [2], 5, ["pimenta", "#7a3fa0", "#4c2170"]),
    "uva": ("Uva", 8, 70, 70, 16, [2], 3, ["cacho", "#8a4cc8", "#5a2a90"]),
    "couve": ("Couve-de-neve", 6, 50, 100, 18, [3], 0, ["folha", "#bfe6d2", "#6fb59a"]),
    "alho": ("Alho-gelo", 4, 30, 55, 10, [3], 0, ["raiz", "#dcefff", "#8fb4d8"]),
}
# id: nome, venda, energia, estações, hora inicial, hora final, chance, desenho
PEIXES = {
    "lambari": ("Lambari", 25, 8, [0, 1, 2, 3], 6, 26, 40, ["peixe", "#b8c8d0", "#7890a0"]),
    "tilapia": ("Tilápia", 45, 12, [0, 1, 2], 6, 20, 28, ["peixe", "#e08a80", "#a8504c"]),
    "traira": ("Traíra", 65, 14, [0, 2, 3], 16, 26, 20, ["peixe", "#7a8050", "#4c5230"]),
    "tucunare": ("Tucunaré", 95, 18, [1, 2], 6, 16, 14, ["peixe", "#e0c040", "#6a8a30"]),
    "pintado": ("Pintado", 130, 22, [0, 1], 18, 26, 10, ["peixe", "#c8c0b0", "#50483c"]),
    "truta": ("Truta-gelada", 110, 20, [3], 6, 26, 14, ["peixe", "#90d0e8", "#4080b0"]),
    "dourado": ("Dourado", 260, 30, [0, 1, 2, 3], 6, 12, 4, ["peixe", "#ffc830", "#d08010"]),
    "pirarucu": ("Pirarucu Ancião", 900, 60, [0, 1, 2, 3], 20, 26, 1, ["peixe", "#d04838", "#405048"]),
}
FERRAMENTAS = {
    "enxada": ("Enxada", "Prepara a terra da fazenda para plantar."),
    "regador": ("Regador", "Rega a terra. Planta sem água não cresce."),
    "machado": ("Machado", "Corta árvores e mato."),
    "picareta": ("Picareta", "Quebra pedras e minérios. Também recolhe irrigadores."),
    "vara": ("Vara de pesca", "Use virado para a água e puxe quando aparecer o !"),
}
NIVEIS = ["Comum", "Cobre", "Ferro", "Ouro"]
MELHORIAS = [("cobre", 10, 500), ("ferro", 10, 2000), ("ouro_min", 10, 5000)]
# id: nome, venda, energia, descrição, desenho
OUTROS = {
    "madeira": ("Madeira", 3, 0, "Cortando árvores.", ["madeira", "#b07840", "#7a4c24"]),
    "pedra": ("Pedra", 3, 0, "Quebrando pedras.", ["pedra", "#a8a8b0", "#70707c"]),
    "fibra": ("Fibra", 2, 0, "Cortando mato.", ["fibra", "#7cc044", "#4a8a28"]),
    "carvao": ("Carvão", 15, 0, "Às vezes sai das pedras da mina. A ferraria vende.", ["pedra", "#484850", "#24242c"]),
    "cobre": ("Minério de cobre", 12, 0, "Na mina.", ["pedra", "#d8783c", "#984818"]),
    "ferro": ("Minério de ferro", 25, 0, "Na mina.", ["pedra", "#c8ccd8", "#7c8498"]),
    "ouro_min": ("Minério de ouro", 60, 0, "Na mina, mais raro.", ["pedra", "#ffd040", "#c08c10"]),
    "ametista": ("Ametista", 120, 0, "Gema rara da mina.", ["gema", "#b868f0", "#7030b0"]),
    "flor_ipe": ("Flor de ipê", 30, 5, "No chão da floresta, na primavera e no inverno.", ["flor", "#ffd428", "#d09000"]),
    "amora": ("Amora", 20, 10, "Na floresta, no verão.", ["cacho", "#5a3080", "#341850"]),
    "cogumelo": ("Cogumelo", 40, 12, "Na floresta, no outono.", ["cogumelo", "#d06040", "#8c3420"]),
    "pinhao": ("Pinhão", 18, 8, "Às vezes cai ao cortar árvores.", ["batata", "#a85c30", "#6c3418"]),
    "concha": ("Concha", 35, 0, "Na areia em volta do lago.", ["concha", "#f8c8b8", "#d08878"]),
    "pao": ("Pão de queijo", 15, 25, "Vendido na padaria.", ["batata", "#f4c468", "#c88c34"]),
    "cafe": ("Café", 25, 45, "Vendido na padaria.", ["xicara", "#ffffff", "#6c4020"]),
    "irrigador": ("Irrigador", 80, 0, "Rega os 8 quadrados em volta toda manhã.", ["irrigador", "#90b8d0", "#4c7890"]),
    "sopa": ("Sopa de legumes", 140, 60, "Quentinha.", ["prato", "#f0a840", "#e06030"]),
    "peixe_assado": ("Peixe assado", 85, 45, "Feito na brasa.", ["prato", "#c88848", "#885020"]),
    "milho_assado": ("Milho assado", 85, 40, "Com manteiga.", ["prato", "#f8d040", "#c89820"]),
    "geleia": ("Geleia de amora", 90, 40, "Doce e azedinha.", ["vidro", "#7a3088", "#4c1858"]),
    "moqueca": ("Moqueca", 210, 90, "O prato favorito do vale.", ["prato", "#f07030", "#50a040"]),
    "torta": ("Torta de abóbora", 400, 100, "Receita de festa.", ["prato", "#f09030", "#a85818"]),
}
# o que sai: (ingredientes, o que faz)
RECEITAS = {
    "irrigador": {"cobre": 4, "ferro": 2, "pedra": 10},
    "sopa": {"nabo": 1, "batata": 1},
    "peixe_assado": {"lambari": 2, "madeira": 2},
    "milho_assado": {"milho": 1, "madeira": 2},
    "geleia": {"amora": 3},
    "moqueca": {"tilapia": 1, "tomate": 1, "pimenta": 1},
    "torta": {"abobora": 1, "pinhao": 2},
}
COLETA = [["flor_ipe"], ["amora"], ["cogumelo"], ["flor_ipe"]]

ITENS = {}
for _id, (_n, _d) in FERRAMENTAS.items():
    ITENS[_id] = {"n": _n, "v": 0, "e": 0, "c": "Ferramenta", "d": _d, "f": [_id, "#c8ccd4", "#8a5a30"]}
for _id, c in CULTURAS.items():
    ITENS["s_" + _id] = {"n": "Semente de " + c[0].lower(), "v": c[2] // 3, "e": 0, "c": "Semente",
                         "d": f"Cresce em {c[1]} dias. " + " e ".join(ESTACOES[e] for e in c[5]) + ".",
                         "f": ["saco", "#e8d4a0", c[7][1]]}
    ITENS[_id] = {"n": c[0], "v": c[3], "e": c[4], "c": "Colheita", "d": "Plantado na fazenda.", "f": c[7]}
for _id, p in PEIXES.items():
    ITENS[_id] = {"n": p[0], "v": p[1], "e": p[2], "c": "Peixe", "d": "Pescado no lago.", "f": p[7]}
for _id, (_n, _v, _e, _d, _f) in OUTROS.items():
    ITENS[_id] = {"n": _n, "v": _v, "e": _e, "c": "Feito" if _id in RECEITAS else "Material" if not _e else "Comida",
                  "d": _d, "f": _f}

# pontos do dia: (hora, x, y). Visual: pele, cabelo, roupa, calça, chapéu ("" = sem)
NPCS = {
    "jurema": {"n": "Dona Jurema", "o": "Dona da loja de sementes", "vis": ["#8a5a3c", "#e8e8ec", "#4f9a58", "#3c5a80", ""],
               "gosta": ["flor_ipe", "melancia", "moqueca"], "odeia": ["carvao", "fibra"], "premio": ["s_morango", 5],
               "rota": [(6, 43, 11), (18, 50, 14), (21, 42, 21)],
               "falas": ["Semente boa é a que vai pra terra, meu bem. Já plantou hoje?",
                         "Cada estação tem suas plantas. Quando ela vira, as antigas secam!",
                         "Meu avô plantou aquele ipê da praça no dia em que nasci."],
               "amigo": ["Você tem mão boa pra terra. Igual à minha mãe.", "Passe em casa pra um cafezinho, viu?"]},
    "tiao": {"n": "Tião Bigorna", "o": "Ferreiro", "vis": ["#c98a5e", "#2c2420", "#8a4030", "#403840", "#5a5058"],
             "gosta": ["ouro_min", "ametista", "peixe_assado"], "odeia": ["flor_ipe", "concha"], "premio": ["ferro", 8],
             "rota": [(6, 52, 11), (17, 55, 16), (21, 60, 21)],
             "falas": ["Traga minério e ouro que eu melhoro sua ferramenta.",
                       "Na mina, quanto mais brilha a pedra, mais pancada ela pede.",
                       "Ferro quente não espera. Fala rápido!"],
             "amigo": ["Não conte pra ninguém, mas eu faço colher de brinquedo pras crianças.",
                       "Gosto de quem trabalha calado. Você é dos bons."]},
    "lia": {"n": "Lia das Águas", "o": "Pescadora", "vis": ["#6e4630", "#1c1a28", "#3a88b8", "#e0d0a8", "#e8c860"],
            "gosta": ["dourado", "concha", "geleia"], "odeia": ["pedra", "madeira"], "premio": ["pintado", 2],
            "rota": [(6, 35, 35), (12, 36, 31), (15, 35, 35), (20, 49, 14)],
            "falas": ["Quando aparecer o !, puxe na hora. Peixe não espera.",
                      "Tem peixe que só sai de noite. Outros, só de manhãzinha.",
                      "Dizem que existe um pirarucu mais velho que a vila neste lago."],
            "amigo": ["O Ancião só aparece depois das oito da noite. Eu já vi a sombra.",
                      "O lago me conta tudo. Ele gosta de você."]},
    "icaro": {"n": "Ícaro", "o": "Inventor", "vis": ["#f0c8a0", "#d86a30", "#7858a8", "#484858", ""],
              "gosta": ["irrigador", "cafe", "cobre"], "odeia": ["lambari", "nabo"], "premio": ["irrigador", 1],
              "rota": [(6, 42, 21), (10, 31, 12), (15, 53, 17), (20, 51, 28)],
              "falas": ["Um irrigador rega oito quadrados. Oito! Todo dia! Sozinho!",
                        "Minha última máquina explodiu só um pouquinho.",
                        "Tomei quatro cafés. Estou ótimo. Estou ótimo."],
              "amigo": ["Estou fazendo um balão. Guardei um lugar pra você.",
                        "Você é a única pessoa que não ri dos meus desenhos."]},
    "nina": {"n": "Nina", "o": "Pintora", "vis": ["#f6d6b8", "#e878a8", "#f4c84c", "#5870b8", ""],
             "gosta": ["flor_ipe", "amora", "uva"], "odeia": ["traira", "carvao"], "premio": ["s_uva", 4],
             "rota": [(6, 60, 21), (9, 36, 30), (14, 12, 31), (18, 50, 16)],
             "falas": ["O céu das seis da tarde tem onze cores. Eu contei.",
                       "Amora serve pra comer e pra pintar!",
                       "Se eu te desenhar, você fica parado?"],
             "amigo": ["Pintei um quadro da sua fazenda. Ficou meio torto, mas é seu.",
                       "Quando eu cresci aqui, o vale parecia bem maior."]},
    "bene": {"n": "Seu Bené", "o": "Padeiro", "vis": ["#a06a48", "#5a4a40", "#f4f0e8", "#8a6a50", "#ffffff"],
             "gosta": ["morango", "torta", "milho"], "odeia": ["alho", "pedra"], "premio": ["pao", 6],
             "rota": [(6, 61, 11), (18, 54, 14), (21, 61, 21)],
             "falas": ["Pão de queijo quentinho dá energia pro dia todo!",
                       "Sem energia ninguém trabalha. Coma alguma coisa, criatura!",
                       "Acordo às três da manhã. O pão não se assa sozinho."],
             "amigo": ["Torta de abóbora: uma abóbora e dois pinhões. Segredo nosso.",
                       "Você chega e a padaria fica mais cheirosa."]},
    "zuri": {"n": "Zuri", "o": "Musicista", "vis": ["#5a3826", "#281c18", "#d85070", "#303048", "#d85070"],
             "gosta": ["uva", "ametista", "milho_assado"], "odeia": ["fibra", "lambari"], "premio": ["cafe", 4],
             "rota": [(9, 37, 29), (13, 50, 13), (22, 41, 21)],
             "falas": ["Escuta... a chuva hoje está em compasso de samba.",
                       "Toco na praça toda tarde. A entrada é um sorriso.",
                       "Estou procurando uma rima pra 'berinjela'."],
             "amigo": ["Fiz uma música com seu nome. Só falta coragem pra tocar.",
                       "Com você por perto, até o silêncio tem ritmo."]},
    "caio": {"n": "Caio Mateiro", "o": "Guardião da floresta", "vis": ["#d8a078", "#6a4424", "#3c7048", "#5a4430", "#6a8a40"],
             "gosta": ["cogumelo", "pinhao", "sopa"], "odeia": ["ouro_min", "carvao"], "premio": ["madeira", 40],
             "rota": [(6, 11, 33), (13, 20, 29), (17, 11, 33), (21, 53, 13)],
             "falas": ["Pode cortar árvore, mas a floresta precisa de tempo pra voltar.",
                       "Olhe pro chão da floresta. Sempre tem alguma coisa boa.",
                       "No outono os cogumelos aparecem. É minha época preferida."],
             "amigo": ["Tem uma coruja que me segue. Acho que agora ela segue você também.",
                       "A floresta fica mais calma quando você passa."]},
}
LOJAS = {  # o que cada lugar vende, com preço de compra (sementes entram pela estação)
    "padaria": {"pao": 40, "cafe": 80},
    "ferraria": {"carvao": 45, "cobre": 40, "ferro": 90},
}

# ---------------------------------------------------------------- mapa
L, A = 72, 54
PREDIOS = [  # tipo, nome, x, y, largura, altura, cor do telhado
    ["casa", "Sua casa", 6, 4, 5, 4, "#b8503c"],
    ["caixa", "Caixa de vendas", 12, 7, 2, 1, ""],
    ["loja", "Loja da Jurema", 40, 7, 6, 4, "#3f8a54"],
    ["ferraria", "Ferraria", 49, 7, 6, 4, "#5c5c70"],
    ["padaria", "Padaria do Bené", 58, 7, 6, 4, "#d08838"],
    ["moradia", "Casa de moradores", 40, 17, 5, 4, "#4870a8"],
    ["moradia", "Casa de moradores", 58, 17, 5, 4, "#8a5098"],
    ["ipe", "Ipê da praça", 52, 15, 1, 1, ""],
]
INICIO = (8.5, 8.6)


def fazer_mapa():
    g = [["."] * L for _ in range(A)]

    def ret(x0, y0, x1, y1, c):
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                g[y][x] = c
    for y in range(A):
        for x in range(L):
            d = ((x - 36) / 12) ** 2 + ((y - 40) / 7) ** 2
            if d < 1.3:
                g[y][x] = "~" if d < 1 else "s"
    ret(3, 9, 28, 26, "f")                               # terra da fazenda
    for r in [(6, 8, 32, 8), (31, 8, 32, 29), (3, 28, 68, 29), (31, 11, 66, 12), (51, 11, 52, 29),
              (48, 13, 56, 17), (38, 21, 65, 21), (35, 30, 36, 32), (11, 30, 12, 34)]:
        ret(*r, ",")
    ret(35, 33, 36, 37, "p")                             # píer
    ret(52, 32, 68, 51, "#")
    ret(54, 34, 66, 49, "c")                             # mina
    ret(59, 30, 60, 31, ",")
    ret(59, 32, 60, 33, "c")
    ret(0, 0, L - 1, 1, "#"), ret(0, A - 2, L - 1, A - 1, "#")
    ret(0, 0, 1, A - 1, "#"), ret(L - 2, 0, L - 1, A - 1, "#")
    return ["".join(linha) for linha in g]


MAPA = fazer_mapa()
FIXO = {(x, y): p[0] for p in PREDIOS for x in range(p[2], p[2] + p[4]) for y in range(p[3], p[3] + p[5])}
RESERVADO = {(x, y) for n in NPCS.values() for _, x, y in n["rota"]}
SOLIDOS = {"arvore", "pedra", "cobre", "ferro", "ouro_min", "ametista", "irrigador"}
# objeto: vida, ferramenta, item que dá, quantidade
OBJETOS = {"arvore": (6, "machado", "madeira", 6), "mato": (1, "machado", "fibra", 2),
           "pedra": (3, "picareta", "pedra", 3), "cobre": (4, "picareta", "cobre", 2),
           "ferro": (7, "picareta", "ferro", 2), "ouro_min": (11, "picareta", "ouro_min", 2),
           "ametista": (8, "picareta", "ametista", 1), "irrigador": (1, "picareta", "irrigador", 1)}
ZONAS = {"floresta": (3, 30, 21, 50, "."), "fazenda": (3, 9, 28, 26, "f"), "mina": (54, 34, 66, 49, "c"),
         "praia": (22, 31, 50, 49, "s"), "vale": (22, 3, 69, 27, ".")}


def chave(x, y):
    return f"{x},{y}"


def bloqueado(obj, x, y):
    return (not (0 <= x < L and 0 <= y < A) or MAPA[y][x] in "#~" or (x, y) in FIXO
            or obj.get(chave(x, y), {}).get("k") in SOLIDOS)


def caminho(obj, de, para):
    """Busca em largura; devolve os quadrados até o destino ([] se não há caminho)."""
    ant, fila = {de: None}, deque([de])
    while fila:
        a = fila.popleft()
        if a == para:
            r = []
            while a != de:
                r.append(a)
                a = ant[a]
            return r[::-1]
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            b = (a[0] + dx, a[1] + dy)
            if b not in ant and not bloqueado(obj, *b):
                ant[b] = a
                fila.append(b)
    return []


# ---------------------------------------------------------------- mundo
class Fazenda:
    """Um mundo compartilhado. Quem entra com o mesmo nome de fazenda joga junto."""

    def __init__(self, codigo, salvo=None):
        self.codigo = codigo
        self.on = {}            # id público -> Conexao
        self.mudou_solo, self.mudou_obj = set(), set()
        self.sujo = False
        self.ultimo = None
        if salvo:
            self.dia, self.minuto, self.clima = salvo["dia"], salvo["minuto"], salvo["clima"]
            self.solo, self.obj, self.jog = salvo["solo"], salvo["obj"], salvo["jog"]
        else:
            self.dia, self.minuto, self.clima = 0, DIA_INI, "sol"
            self.solo, self.obj, self.jog = {}, {}, {}
            for k, zona, n in [("arvore", "floresta", 70), ("arvore", "fazenda", 14), ("pedra", "fazenda", 16),
                               ("mato", "fazenda", 30), ("arvore", "vale", 30), ("mato", "vale", 15)]:
                self.espalhar(k, zona, n)
            self.renovar()
        self.npc = {}
        for i in NPCS:
            x, y = self.ponto(i)
            self.npc[i] = {"x": x + .5, "y": y + .5, "d": 0, "alvo": (x, y), "cam": []}

    def salvar(self):
        PASTA.mkdir(parents=True, exist_ok=True)
        tmp = PASTA / (self.codigo + ".tmp")
        tmp.write_text(json.dumps({c: getattr(self, c) for c in ("dia", "minuto", "clima", "solo", "obj", "jog")},
                                  ensure_ascii=False), "utf-8")
        os.replace(tmp, PASTA / (self.codigo + ".json"))
        self.sujo = False

    @property
    def estacao(self):
        return self.dia // DIAS_ESTACAO % 4

    def ponto(self, i):
        rota = NPCS[i]["rota"]
        return next((r[1:] for r in reversed(rota) if self.minuto >= r[0] * 60), rota[0][1:])

    # ---- natureza
    def espalhar(self, k, zona, n, item=None):
        x0, y0, x1, y1, chao = ZONAS[zona]
        for _ in range(n):
            x, y = random.randint(x0, x1), random.randint(y0, y1)
            c = chave(x, y)
            if MAPA[y][x] == chao and (x, y) not in FIXO and (x, y) not in RESERVADO \
                    and c not in self.obj and c not in self.solo:
                self.obj[c] = {"k": k, "i": item} if item else {"k": k, "hp": OBJETOS[k][0]}

    def contar(self, zona, tipos):
        x0, y0, x1, y1, chao = ZONAS[zona]
        n = 0
        for c, o in self.obj.items():
            x, y = map(int, c.split(","))
            n += o["k"] in tipos and x0 <= x <= x1 and y0 <= y <= y1
        return n

    def renovar(self):
        """O que nasce de novo a cada manhã."""
        self.obj = {c: o for c, o in self.obj.items() if o["k"] != "col"}
        minerios = ["pedra", "cobre", "ferro", "ouro_min", "ametista"]
        for _ in range(max(0, 60 - self.contar("mina", minerios))):
            self.espalhar(random.choices(minerios, [50, 25, 15, 7, 3])[0], "mina", 1)
        if self.contar("floresta", ["arvore"]) < 60:
            self.espalhar("arvore", "floresta", 5)
        self.espalhar("mato", "fazenda", 2)
        self.espalhar("col", "floresta", 9, random.choice(COLETA[self.estacao]))
        self.espalhar("col", "praia", 6, "concha")

    def novo_dia(self):
        self.dia += 1
        self.minuto = DIA_INI
        est = self.estacao
        self.clima = "sol" if random.random() > .3 else "neve" if est == 3 else "chuva"
        for c, s in list(self.solo.items()):
            if s["c"]:
                if est not in CULTURAS[s["c"]][5]:
                    s["c"], s["d"] = None, 0
                elif s["a"]:
                    s["d"] += 1
            elif not s["a"] and random.random() < .3:
                del self.solo[c]
                continue
            s["a"] = int(self.clima == "chuva")
        for c, o in self.obj.items():
            if o["k"] == "irrigador":
                x, y = map(int, c.split(","))
                for dx in (-1, 0, 1):
                    for dy in (-1, 0, 1):
                        s = self.solo.get(chave(x + dx, y + dy))
                        if s:
                            s["a"] = 1
        self.renovar()
        for p in self.jog.values():
            p["en"] = 100 if p.get("dorme") else 60
            p["dorme"], p["hoje"] = False, {}
        for i, n in self.npc.items():
            x, y = self.ponto(i)
            n.update(x=x + .5, y=y + .5, alvo=(x, y), cam=[])
        self.mudou_solo.clear(), self.mudou_obj.clear()
        for c in self.on.values():
            c.p["x"], c.p["y"] = INICIO
            c.pesca = None
            c.enviar({"t": "mundo", **self.estado(), "x": INICIO[0], "y": INICIO[1], "novo": 1})
            c.mudou = True
        self.salvar()

    def estado(self):
        return {"dia": self.dia, "h": self.minuto, "clima": self.clima, "solo": self.solo, "obj": self.obj}

    def todos(self, m):
        for c in list(self.on.values()):
            c.enviar(m)

    def lista(self):
        self.todos({"t": "quem", "l": [{"id": i, "n": c.p["n"], "vis": c.p["vis"], "dorme": c.p["dorme"]}
                                       for i, c in self.on.items()]})

    def checar_sono(self):
        if self.on and all(c.p["dorme"] for c in self.on.values()):
            self.novo_dia()
        self.lista()

    # ---- tempo
    def tique(self, dt):
        self.sujo = True
        self.minuto += dt * MIN_POR_SEG
        if self.minuto >= DIA_FIM:
            self.novo_dia()
            self.lista()
            self.todos({"t": "aviso", "m": "Ficou muito tarde e você apagou de sono! Durma em casa para acordar com energia cheia."})
        for i, n in self.npc.items():
            alvo = self.ponto(i)
            if alvo != n["alvo"]:
                n["alvo"] = alvo
                n["cam"] = caminho(self.obj, (int(n["x"]), int(n["y"])), alvo)
            if n["cam"]:
                tx, ty = n["cam"][0][0] + .5, n["cam"][0][1] + .5
                dx, dy = tx - n["x"], ty - n["y"]
                dist, passo = math.hypot(dx, dy), 2 * dt
                if dist <= passo:
                    n["x"], n["y"] = tx, ty
                    n["cam"].pop(0)
                else:
                    n["x"] += dx / dist * passo
                    n["y"] += dy / dist * passo
                    n["d"] = (2 if dx > 0 else 1) if abs(dx) > abs(dy) else (0 if dy > 0 else 3)
        agora = time.monotonic()
        for c in list(self.on.values()):
            c.tique(agora)
        if self.mudou_solo or self.mudou_obj:
            self.todos({"t": "cel", "s": {k: self.solo.get(k) for k in self.mudou_solo},
                        "o": {k: self.obj.get(k) for k in self.mudou_obj}})
            self.mudou_solo.clear(), self.mudou_obj.clear()
        m = {"t": "t", "h": int(self.minuto),
             "j": [[i, round(c.p["x"], 2), round(c.p["y"], 2), c.p["d"], c.item, int(bool(c.pesca))]
                   for i, c in self.on.items()],
             "n": [[round(n["x"], 2), round(n["y"], 2), n["d"]] for n in self.npc.values()]}
        if m != self.ultimo:
            self.ultimo = m
            self.todos(m)


FAZENDAS = {}


def abrir_fazenda(codigo):
    if codigo in FAZENDAS:
        return FAZENDAS[codigo]
    arq = PASTA / (codigo + ".json")
    if arq.exists():
        f = Fazenda(codigo, json.loads(arq.read_text("utf-8")))  # save ruim dá erro em vez de ser sobrescrito
    elif len(set(FAZENDAS) | {a.stem for a in PASTA.glob("*.json")}) >= MAX_FAZENDAS:
        raise Recusa("O servidor está cheio de fazendas. Entre em uma que já existe.")
    else:
        f = Fazenda(codigo)
    FAZENDAS[codigo] = f
    return f


class Recusa(Exception):
    """Pedido inválido do jogador; a mensagem aparece na tela dele."""


def inteiro(v, a, b):
    if type(v) is not int or not a <= v <= b:
        raise ValueError("número fora do limite")
    return v


# ---------------------------------------------------------------- jogador conectado
class Conexao:
    prox = 0

    def __init__(self, writer):
        self.w = writer
        self.f = self.p = self.pesca = None
        self.item, self.mudou = "enxada", False
        self.t_mov = self.t_acao = self.t_chat = 0
        self.folga = 3.0

    def enviar(self, m):
        if self.w.is_closing():
            return
        if self.w.transport.get_write_buffer_size() > 2_000_000:   # internet parou: solta a conexão
            self.w.transport.abort()
            return
        self.w.write(quadro(json.dumps(m, ensure_ascii=False, separators=(",", ":")).encode()))

    def aviso(self, m):
        self.enviar({"t": "aviso", "m": m})

    # ---- entrada e saída
    def entrar(self, m):
        nome = " ".join(re.sub(r"[^\w .'-]", "", str(m["nome"])).split())[:14]
        codigo, segredo = str(m["fazenda"]).strip().lower(), str(m["segredo"])
        if not nome:
            raise Recusa("Escreva seu nome.")
        if not re.fullmatch(r"[a-z0-9-]{3,20}", codigo):
            raise Recusa("Nome da fazenda: 3 a 20 letras sem acento, números ou -")
        if not 20 <= len(segredo) <= 80:
            raise Recusa("Navegador sem identificação. Recarregue a página.")
        vis = [inteiro(v, 0, 5) for v in m["vis"]][:3]
        if len(vis) != 3:
            raise ValueError("visual incompleto")
        eu = hashlib.sha256(segredo.encode()).hexdigest()
        f = abrir_fazenda(codigo)
        velha = next((c for c in f.on.values() if c.eu == eu), None)
        if velha:                                   # mesmo jogador em outra aba: a nova assume
            velha.enviar({"t": "fim", "m": "Você entrou por outra aba."})
            velha.sair(outra=True)
        elif len(f.on) >= MAX_ONLINE:
            raise Recusa(f"Esta fazenda já tem {MAX_ONLINE} jogadores online.")
        elif eu not in f.jog and len(f.jog) >= MAX_CADASTRO:
            raise Recusa("Esta fazenda não aceita mais jogadores novos.")
        novo = eu not in f.jog
        if novo:
            f.jog[eu] = {"x": INICIO[0], "y": INICIO[1], "d": 0, "ouro": 250, "en": 100,
                         "inv": {"s_nabo": 12, "pao": 2}, "ferr": dict.fromkeys(FERRAMENTAS, 0),
                         "am": {}, "hoje": {}, "premios": []}
        self.p, self.eu, self.f = f.jog[eu], eu, f
        self.p.update(n=nome, vis=vis, dorme=False)
        if bloqueado(f.obj, int(self.p["x"]), int(self.p["y"])):
            self.p["x"], self.p["y"] = INICIO
        Conexao.prox += 1
        self.id = Conexao.prox
        f.on[self.id] = self
        self.t_mov = time.monotonic()
        self.enviar({"t": "ini", "id": self.id, "novo": int(novo), "x": self.p["x"], "y": self.p["y"], **f.estado()})
        self.mudou = True
        f.lista()
        f.ultimo = None
        f.todos({"t": "chat", "n": "", "m": f"{nome} chegou na fazenda."})

    def sair(self, outra=False):
        f, self.f = self.f, None
        if not f:
            return
        f.on.pop(self.id, None)
        if not f.on and not outra:
            f.salvar()
            FAZENDAS.pop(f.codigo, None)
        elif f.on:
            f.todos({"t": "chat", "n": "", "m": f"{self.p['n']} saiu."})
            f.checar_sono()

    def tique(self, agora):
        if self.pesca and not self.pesca["mordeu"] and agora >= self.pesca["quando"]:
            self.pesca["mordeu"] = agora
            self.enviar({"t": "mordeu"})
        elif self.pesca and self.pesca["mordeu"] and agora > self.pesca["mordeu"] + 1.8:
            self.pesca = None
            self.enviar({"t": "pesca", "on": 0})
            self.aviso("O peixe escapou...")
        if self.mudou:
            self.mudou = False
            self.enviar({"t": "eu", **{k: self.p[k] for k in ("inv", "ouro", "en", "ferr", "am", "hoje")}})

    # ---- mochila
    def dar(self, i, q=1):
        self.p["inv"][i] = self.p["inv"].get(i, 0) + q
        self.mudou = True
        self.enviar({"t": "ganhou", "i": i, "q": q})

    def tirar(self, i, q=1):
        tem = self.p["inv"].get(i, 0)
        if tem < q:
            raise Recusa("Falta " + ITENS[i]["n"].lower() + ".")
        if tem == q:
            del self.p["inv"][i]
        else:
            self.p["inv"][i] = tem - q
        self.mudou = True

    def pagar(self, v):
        if self.p["ouro"] < v:
            raise Recusa(f"Faltam {v - self.p['ouro']} moedas.")
        self.p["ouro"] -= v
        self.mudou = True

    def perto(self, *tipos):
        px, py = self.p["x"], self.p["y"]
        if not any(t in tipos and math.hypot(x + .5 - px, y + .5 - py) < 3 for (x, y), t in FIXO.items()):
            raise Recusa("Chegue mais perto.")

    # ---- mensagens do navegador
    def receber(self, m):
        t = m["t"]
        if t == "ping":
            return
        if not self.f:
            if t == "entrar":
                self.entrar(m)
            return
        if t in ("mov", "agir", "comer", "comprar", "vender", "fabricar", "melhorar", "presente") and self.p["dorme"]:
            return
        if t in ("mov", "agir", "comer", "comprar", "vender", "fabricar", "melhorar", "presente", "item", "dormir", "chat"):
            getattr(self, "m_" + t)(m)

    def m_mov(self, m):
        p, agora = self.p, time.monotonic()
        x, y = float(m["x"]), float(m["y"])
        if not (0 <= x < L and 0 <= y < A):      # também barra NaN
            raise ValueError("fora do mapa")
        self.folga = min(3.0, self.folga + (agora - self.t_mov) * VEL * 1.3)
        self.t_mov = agora
        dist = math.hypot(x - p["x"], y - p["y"])
        if dist > self.folga or bloqueado(self.f.obj, int(x), int(y)):
            self.enviar({"t": "pos", "x": p["x"], "y": p["y"]})
            return
        self.folga -= dist
        p["x"], p["y"], p["d"] = x, y, inteiro(m["d"], 0, 3)
        if self.pesca and math.hypot(x - self.pesca["x"], y - self.pesca["y"]) > .5:
            self.pesca = None
            self.enviar({"t": "pesca", "on": 0})

    def m_item(self, m):
        if m["i"] in ITENS:
            self.item = m["i"]

    def m_chat(self, m):
        texto, agora = str(m["m"]).strip()[:120], time.monotonic()
        if texto and agora - self.t_chat > .7:
            self.t_chat = agora
            self.f.todos({"t": "chat", "n": self.p["n"], "id": self.id, "m": texto})

    def m_dormir(self, m):
        if m["on"]:
            self.perto("casa")
        self.p["dorme"] = bool(m["on"])
        self.f.checar_sono()

    def m_comer(self, m):
        i = m["i"]
        if not ITENS[i]["e"]:
            raise Recusa("Isso não se come!")
        if self.p["en"] >= 100:
            raise Recusa("Você já está com a energia cheia.")
        self.tirar(i)
        self.p["en"] = min(100, self.p["en"] + ITENS[i]["e"])

    def m_comprar(self, m):
        loja, i, q = m["l"], m["i"], inteiro(m["q"], 1, 99)
        if loja == "loja" and i[:2] == "s_" and self.f.estacao in CULTURAS[i[2:]][5]:
            preco = CULTURAS[i[2:]][2]
        else:
            preco = LOJAS[loja][i]
        self.perto(loja)
        self.pagar(preco * q)
        self.dar(i, q)

    def m_vender(self, m):
        i, q = m["i"], inteiro(m["q"], 1, 9999)
        self.perto("loja", "caixa")
        self.tirar(i, q)
        self.p["ouro"] += ITENS[i]["v"] * q

    def m_fabricar(self, m):
        rec = RECEITAS[m["i"]]
        for i, q in rec.items():
            if self.p["inv"].get(i, 0) < q:
                raise Recusa("Falta " + ITENS[i]["n"].lower() + ".")
        for i, q in rec.items():
            self.tirar(i, q)
        self.dar(m["i"])

    def m_melhorar(self, m):
        nv = self.p["ferr"][m["i"]]
        if nv >= len(MELHORIAS):
            raise Recusa("Essa ferramenta já está no máximo.")
        item, q, preco = MELHORIAS[nv]
        self.perto("ferraria")
        if self.p["inv"].get(item, 0) < q:
            raise Recusa(f"Precisa de {q}x {ITENS[item]['n'].lower()}.")
        self.pagar(preco)
        self.tirar(item, q)
        self.p["ferr"][m["i"]] += 1
        self.aviso(f"{ITENS[m['i']]['n']} agora é de {NIVEIS[nv + 1].lower()}!")

    # ---- amizade
    def amizade(self, i, pts):
        am = self.p["am"]
        am[i] = max(0, min(1000, am.get(i, 0) + pts))
        self.mudou = True
        if am[i] >= 300 and i not in self.p["premios"]:
            self.p["premios"].append(i)
            item, q = NPCS[i]["premio"]
            self.dar(item, q)
            self.aviso(f"{NPCS[i]['n']} te deu um presente: {q}x {ITENS[item]['n']}!")

    def junto(self, i):
        n = self.f.npc[i]
        if math.hypot(n["x"] - self.p["x"], n["y"] - self.p["y"]) > 3.5:
            raise Recusa("Chegue mais perto.")

    def falar(self, i):
        self.junto(i)
        falas = NPCS[i]["falas"] + (NPCS[i]["amigo"] if self.p["am"].get(i, 0) >= 300 else [])
        hoje = self.p["hoje"].setdefault(i, [0, 0])
        if not hoje[0]:
            hoje[0] = 1
            self.amizade(i, 15)
        self.enviar({"t": "fala", "i": i, "m": random.choice(falas)})

    def m_presente(self, m):
        i, item = m["n"], m["i"]
        self.junto(i)
        if item in FERRAMENTAS or item not in ITENS:
            raise Recusa("Isso não dá para presentear.")
        hoje = self.p["hoje"].setdefault(i, [0, 0])
        if hoje[1]:
            raise Recusa("Só um presente por dia para cada pessoa.")
        self.tirar(item)
        hoje[1] = 1
        n = NPCS[i]
        if item in n["gosta"]:
            pts, fala = 80, "Nossa, eu AMO isso! Muito obrigado mesmo!"
        elif item in n["odeia"]:
            pts, fala = -20, "Ah... é... obrigado, eu acho."
        else:
            pts, fala = 30, "Um presente pra mim? Que gentileza!"
        self.enviar({"t": "fala", "i": i, "m": fala, "pts": pts})
        self.amizade(i, pts)

    # ---- usar o que está na mão
    def m_agir(self, m):
        f, p, agora = self.f, self.p, time.monotonic()
        if self.pesca:
            return self.puxar()
        if agora - self.t_acao < .22:
            return
        self.t_acao = agora
        x, y, i = inteiro(m["x"], 0, L - 1), inteiro(m["y"], 0, A - 1), m["i"]
        if math.hypot(x + .5 - p["x"], y + .5 - p["y"]) > 2.6:
            return
        for nome, n in f.npc.items():
            if abs(n["x"] - x - .5) < .8 and -.1 < n["y"] - y < 1.9:
                return self.falar(nome)
        if (x, y) in FIXO:
            if FIXO[x, y] == "moradia":
                raise Recusa("Está trancada. Os moradores andam pelo vale.")
            if FIXO[x, y] == "ipe":
                raise Recusa("O ipê mais antigo do vale. Dizem que dá sorte.")
            return self.enviar({"t": "abrir", "o": FIXO[x, y]})
        c = chave(x, y)
        s, o = f.solo.get(c), f.obj.get(c)
        if o and o["k"] == "col":
            del f.obj[c]
            f.mudou_obj.add(c)
            return self.dar(o["i"])
        if s and s["c"] and s["d"] >= CULTURAS[s["c"]][1]:
            cult = CULTURAS[s["c"]]
            self.dar(s["c"])
            if cult[6]:
                s["d"] = cult[1] - cult[6]
            else:
                s["c"], s["d"] = None, 0
            f.mudou_solo.add(c)
            return
        if i in FERRAMENTAS:
            return self.ferramenta(i, x, y, c, o)
        if p["inv"].get(i, 0) < 1:
            return
        if i[:2] == "s_":
            cult = CULTURAS[i[2:]]
            if not s:
                raise Recusa("Primeiro prepare a terra com a enxada.")
            if s["c"]:
                raise Recusa("Já tem uma planta aqui.")
            if f.estacao not in cult[5]:
                raise Recusa(f"{cult[0]} não cresce nesta estação.")
            self.tirar(i)
            s["c"], s["d"] = i[2:], 0
            f.mudou_solo.add(c)
        elif i == "irrigador":
            if MAPA[y][x] != "f" or o or (s and s["c"]) or \
                    any(int(j.p["x"]) == x and int(j.p["y"]) == y for j in f.on.values()):
                raise Recusa("Coloque em um quadrado livre da fazenda.")
            self.tirar(i)
            f.solo.pop(c, None)
            f.obj[c] = {"k": "irrigador", "hp": 1}
            f.mudou_obj.add(c), f.mudou_solo.add(c)

    def gastar(self, q):
        if self.p["en"] < q:
            raise Recusa("Você está sem energia! Coma algo (menu > Mochila) ou durma em casa.")
        self.p["en"] -= q
        self.mudou = True

    def ferramenta(self, i, x, y, c, o):
        f, nv = self.f, self.p["ferr"][i]
        if i in ("enxada", "regador"):
            dx, dy = x + .5 - self.p["x"], y + .5 - self.p["y"]
            passo = ((dx > 0) - (dx < 0), 0) if abs(dx) > abs(dy) else (0, (dy > 0) - (dy < 0))
            alvos = [chave(x + passo[0] * k, y + passo[1] * k) for k in range(nv + 1)]
            if i == "enxada":
                alvos = [a for a in alvos if a not in f.solo and a not in f.obj and self.terra(a)]
                if not alvos:
                    if MAPA[y][x] != "f":
                        raise Recusa("Só dá para plantar na terra da fazenda.")
                    return
            else:
                alvos = [a for a in alvos if a in f.solo and not f.solo[a]["a"]]
                if not alvos:
                    return
            self.gastar(2)
            for a in alvos:
                if i == "enxada":
                    f.solo[a] = {"a": int(f.clima == "chuva"), "c": None, "d": 0}
                else:
                    f.solo[a]["a"] = 1
                f.mudou_solo.add(a)
        elif i == "vara":
            if MAPA[y][x] != "~":
                raise Recusa("Vire para a água para pescar.")
            self.gastar(4)
            self.pesca = {"quando": time.monotonic() + random.uniform(1.5, 5), "mordeu": 0,
                          "x": self.p["x"], "y": self.p["y"]}
            self.enviar({"t": "pesca", "on": 1, "x": x, "y": y})
        elif i == "picareta" and not o and c in f.solo and not f.solo[c]["c"]:
            del f.solo[c]
            f.mudou_solo.add(c)
        elif o:
            _, ferr, item, q = OBJETOS[o["k"]]
            if ferr != i:
                raise Recusa(f"Use: {ITENS[ferr]['n'].lower()}.")
            self.gastar(2)
            o["hp"] -= 1 + nv
            f.mudou_obj.add(c)
            if o["hp"] <= 0:
                del f.obj[c]
                self.dar(item, q)
                if o["k"] == "arvore" and random.random() < .3:
                    self.dar("pinhao")
                if o["k"] == "pedra" and random.random() < .25:
                    self.dar("carvao")

    @staticmethod
    def terra(c):
        x, y = map(int, c.split(","))
        return 0 <= x < L and 0 <= y < A and MAPA[y][x] == "f"

    def puxar(self):
        mordeu, self.pesca = self.pesca["mordeu"], None
        self.enviar({"t": "pesca", "on": 0})
        if not mordeu:
            return self.aviso("Cedo demais! Espere o !")
        h, est, nv = self.f.minuto / 60, self.f.estacao, self.p["ferr"]["vara"]
        op = {i: d[6] * (1 + nv * (d[6] < 15)) for i, d in PEIXES.items() if est in d[3] and d[4] <= h < d[5]}
        self.dar(random.choices(list(op), list(op.values()))[0])


# ---------------------------------------------------------------- HTTP + WebSocket (só biblioteca padrão)
def quadro(dados, op=1):
    n = len(dados)
    tam = bytes([n]) if n < 126 else b"\x7e" + struct.pack(">H", n) if n < 65536 else b"\x7f" + struct.pack(">Q", n)
    return bytes([0x80 | op]) + tam + dados


async def ler_quadro(r):
    a, b = await r.readexactly(2)
    n = b & 127
    if n == 126:
        n = struct.unpack(">H", await r.readexactly(2))[0]
    if not a & 0x80 or not b & 0x80 or n > 4096:   # navegador não divide mensagens tão pequenas
        raise ConnectionError("quadro inválido")
    masc = await r.readexactly(4)
    dados = await r.readexactly(n)
    return a & 15, bytes(v ^ masc[k & 3] for k, v in enumerate(dados))


async def conversar(r, w):
    c = Conexao(w)
    creditos, antes = 60.0, time.monotonic()
    try:
        while True:
            op, dados = await asyncio.wait_for(ler_quadro(r), 60)
            agora = time.monotonic()
            creditos, antes = min(60, creditos + (agora - antes) * 30) - 1, agora
            if op == 8 or creditos < 0:
                break
            if op == 9:
                w.write(quadro(dados, 10))
            if op != 1:
                continue
            try:
                c.receber(json.loads(dados))
            except Recusa as e:
                c.enviar({"t": "aviso" if c.f else "recusa", "m": str(e)})
            except (KeyError, TypeError, ValueError, AttributeError, IndexError) as e:
                if not c.f:
                    print("entrada recusada:", repr(e), file=sys.stderr)
                    c.enviar({"t": "recusa", "m": "Não consegui abrir esta fazenda."})
    finally:
        c.sair()


CONEXOES = 0


async def atender(r, w):
    global CONEXOES
    CONEXOES += 1
    try:
        if CONEXOES > MAX_CONEXOES:
            return
        cab = (await asyncio.wait_for(r.readuntil(b"\r\n\r\n"), 10)).decode("latin-1").split("\r\n")
        metodo, alvo = cab[0].split(" ")[:2]
        h = {k.strip().lower(): v.strip() for k, _, v in (l.partition(":") for l in cab[1:])}
        rota = alvo.split("?")[0]
        if rota == "/ws" and "sec-websocket-key" in h:
            aceite = base64.b64encode(hashlib.sha1(
                (h["sec-websocket-key"] + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11").encode()).digest()).decode()
            w.write(("HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                     f"Sec-WebSocket-Accept: {aceite}\r\n\r\n").encode())
            await conversar(r, w)
            return
        cod, corpo = ("200 OK", PAGINA) if rota == "/" else ("404 Not Found", b"Nao encontrado")
        tipo = "text/html" if rota == "/" else "text/plain"
        w.write((f"HTTP/1.1 {cod}\r\nContent-Type: {tipo}; charset=utf-8\r\nContent-Length: {len(corpo)}\r\n"
                 "Cache-Control: no-cache\r\nX-Content-Type-Options: nosniff\r\nConnection: close\r\n\r\n").encode())
        if metodo != "HEAD":
            w.write(corpo)
        await w.drain()
    except (OSError, EOFError, ValueError, asyncio.TimeoutError, asyncio.LimitOverrunError):
        pass   # conexão caiu ou pedido torto: só fecha
    finally:
        CONEXOES -= 1
        w.close()


async def relogio():
    antes = salvo = time.monotonic()
    while True:
        await asyncio.sleep(PASSO)
        agora = time.monotonic()
        dt, antes = min(agora - antes, 1), agora
        for f in list(FAZENDAS.values()):
            try:
                if f.on:
                    f.tique(dt)
                if agora - salvo > 30 and f.sujo:
                    f.salvar()
            except Exception as e:   # uma fazenda com defeito não derruba as outras
                print("erro na fazenda", f.codigo, repr(e), file=sys.stderr)
        if agora - salvo > 30:
            salvo = agora


async def principal():
    porta, host = int(os.environ.get("PORT", "8080")), os.environ.get("HOST", "0.0.0.0")
    fim = asyncio.Event()
    for s in (signal.SIGINT, signal.SIGTERM):
        try:
            asyncio.get_running_loop().add_signal_handler(s, fim.set)
        except NotImplementedError:   # Windows
            pass
    servidor = await asyncio.start_server(atender, host, porta)
    tarefa = asyncio.create_task(relogio())
    print(f"Vale dos Ipês no ar: http://127.0.0.1:{porta}  (saves em {PASTA})", flush=True)
    try:
        await fim.wait()
    finally:
        tarefa.cancel()
        servidor.close()
        for f in list(FAZENDAS.values()):
            f.salvar()


# ---------------------------------------------------------------- página (HTML + JS)
PAGINA = r"""<!doctype html>
<html lang="pt-BR"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name="theme-color" content="#2b1d33"><title>Vale dos Ipês</title>
<link rel="icon" href="data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 8 8'><path fill='%23ffd428' d='M1 1h6v4H1z'/><path fill='%237a4c24' d='M3 5h2v3H3z'/></svg>">
<style>
:root{--papel:#fbeed0;--papel2:#f1dcb0;--tinta:#3b2433;--borda:#6b3f2e;--ipe:#f5b91f;--verde:#3f7d45;--verm:#a83a34}
*{box-sizing:border-box}
html,body{margin:0;height:100%;overflow:hidden;background:#2b1d33;color:var(--tinta);font:16px/1.4 ui-rounded,"Trebuchet MS",system-ui,sans-serif;touch-action:none;-webkit-user-select:none;user-select:none;overscroll-behavior:none}
canvas#c{position:fixed;inset:0;width:100%;height:100%;display:block}
button,input{font:inherit;color:inherit}
button{cursor:pointer;border:2px solid var(--borda);background:var(--papel2);border-radius:8px;padding:8px 12px;min-height:42px;touch-action:manipulation}
button:hover{background:#ffe9ae}button:disabled{opacity:.5;cursor:default}
button.p{background:var(--ipe);font-weight:700}
:focus-visible{outline:3px solid #2b6fd0;outline-offset:2px}
input{border:2px solid var(--borda);border-radius:8px;background:#fffaf0;padding:9px 11px;width:100%;user-select:text;-webkit-user-select:text}
.cx{background:var(--papel);border:3px solid var(--borda);border-radius:12px;box-shadow:0 4px 0 rgba(30,10,20,.45)}
[hidden]{display:none!important}
#entrada{position:fixed;inset:0;overflow:auto;display:grid;place-items:center;padding:16px;touch-action:auto;background:rgba(30,16,40,.35)}
#entrada form{width:min(400px,100%);padding:20px;display:grid;gap:12px}
h1{margin:0;font-size:2rem;line-height:1.05;color:var(--borda)}h1+p{margin:0}
label{font-weight:700;display:grid;gap:4px}small{font-weight:400;opacity:.85}
.cores{display:flex;gap:6px}.cores button{min-height:34px;height:34px;flex:1;padding:0;border-width:2px}
.cores button[aria-pressed=true]{outline:3px solid var(--tinta);outline-offset:1px}
#erro{color:var(--verm);font-weight:700;margin:0}
#jogo{position:fixed;inset:0;pointer-events:none;padding:env(safe-area-inset-top) env(safe-area-inset-right) env(safe-area-inset-bottom) env(safe-area-inset-left)}
#jogo>*{pointer-events:auto;position:absolute}
#hud{left:8px;top:8px;padding:6px 10px;font-size:14px;font-variant-numeric:tabular-nums;pointer-events:none}
#hud b{font-size:16px}
#barra{height:10px;width:130px;background:#5a3a40;border-radius:5px;overflow:hidden;margin-top:4px}
#barra i{display:block;height:100%;background:#5cb84c}
#topo{right:8px;top:8px;display:flex;gap:6px}
#mochila{bottom:8px;left:50%;transform:translateX(-50%);display:flex;gap:4px;padding:5px;max-width:min(620px,calc(100% - 16px));overflow-x:auto;touch-action:pan-x;scrollbar-width:thin}
.it{position:relative;flex:none;width:48px;height:48px;min-height:0;padding:0;display:grid;place-items:center}
.it img{width:34px;height:34px}
.it span{position:absolute;right:3px;bottom:0;font-size:12px;font-weight:700;text-shadow:0 0 3px #fff,0 0 3px #fff}
.it[aria-pressed=true]{background:var(--ipe);border-color:#2b1d33}
img.px{image-rendering:pixelated}
#nomeitem{bottom:78px;left:50%;transform:translateX(-50%);color:#fff;text-shadow:0 1px 3px #000,0 0 2px #000;font-weight:700;pointer-events:none!important;white-space:nowrap}
#stick{left:18px;bottom:92px;width:124px;height:124px;border-radius:50%;background:rgba(43,29,51,.35);border:3px solid rgba(255,255,255,.45);touch-action:none}
#stick i{position:absolute;left:50%;top:50%;width:52px;height:52px;margin:-26px;border-radius:50%;background:rgba(255,255,255,.75)}
#acao{right:22px;bottom:104px;width:92px;height:92px;border-radius:50%;background:rgba(245,185,31,.88);font-weight:700;touch-action:none}
#log{left:8px;top:104px;width:min(300px,60%);pointer-events:none!important;color:#fff;font-size:14px;text-shadow:0 1px 2px #000,0 0 3px #000;overflow-wrap:anywhere}
#log div{animation:some 12s forwards}@keyframes some{85%{opacity:1}100%{opacity:0;display:none}}
#avisos{top:104px;left:50%;transform:translateX(-50%);display:grid;gap:6px;justify-items:center;pointer-events:none!important;width:min(420px,92%)}
#avisos div{padding:7px 12px;font-size:15px;display:flex;gap:6px;align-items:center}
#falacx{left:50%;bottom:84px;transform:translateX(-50%);width:min(560px,calc(100% - 16px));padding:14px;z-index:3}
#falacx h2{margin:0;font-size:1.1rem}#falacx p{margin:6px 0 12px}
.lin{display:flex;gap:8px;flex-wrap:wrap;align-items:center}
#painel{position:absolute;inset:0;background:rgba(30,16,40,.55);display:grid;place-items:center;padding:8px;z-index:4}
#painel>div{width:min(760px,100%);height:min(620px,100%);display:flex;flex-direction:column;overflow:hidden}
#abas{display:flex;gap:4px;padding:8px;background:var(--papel2);border-bottom:3px solid var(--borda);flex-wrap:wrap;flex:none}
@media (max-width:520px){#abas button{padding:6px 9px;font-size:15px}}#abas button[aria-selected=true]{background:var(--ipe);font-weight:700}
#abas #x{margin-left:auto}
#corpo{padding:14px;overflow:auto;touch-action:pan-y;flex:1}
#corpo h2{margin:0 0 8px;font-size:1.25rem}#corpo h3{margin:18px 0 6px;font-size:1.05rem}
.l{display:flex;gap:10px;align-items:center;padding:8px 0;border-bottom:1px solid #d9bd88}
.l>div{flex:1;min-width:0}.l img{width:36px;height:36px;flex:none}.l small{display:block}.l .bt{display:flex;gap:6px;flex:none;flex-wrap:wrap;justify-content:flex-end}
.cora{color:var(--verm);letter-spacing:1px}
#subs{display:flex;gap:6px;flex-wrap:wrap;margin:10px 0}#subs button{min-height:38px;padding:4px 10px}#subs button[aria-pressed=true]{background:var(--verde);color:#fff}
#chatf{left:50%;top:50%;transform:translate(-50%,-50%);width:min(420px,calc(100% - 16px));padding:10px;display:flex;gap:6px;z-index:5}
#sono{inset:0;display:grid;place-items:center;background:rgba(20,12,45,.85);color:#fff;text-align:center;z-index:6}
@media (hover:hover) and (pointer:fine){#stick,#acao{display:none}}
@media (max-height:460px){#stick{bottom:72px;width:108px;height:108px}#acao{bottom:80px;width:80px;height:80px}#falacx{bottom:8px}}
@media (prefers-reduced-motion:reduce){#log div{animation-timing-function:step-end}}
</style></head><body>
<canvas id="c" aria-label="Mapa do jogo"></canvas>
<div id="entrada"><form class="cx">
<h1>Vale dos Ipês</h1><p>Plante, pesque, minere e faça amigos. Sozinho ou com até 8 pessoas.</p>
<label>Seu nome<input id="nome" maxlength="14" required autocomplete="off"></label>
<label>Nome da fazenda<input id="faz" maxlength="20" required autocomplete="off" autocapitalize="none" pattern="[A-Za-z0-9\-]{3,20}" title="3 a 20 letras sem acento, números ou -"><small>Amigos que usarem o mesmo nome entram na mesma fazenda.</small></label>
<div id="visual" class="lin"></div>
<p id="erro" role="alert" hidden></p><button class="p">Entrar no vale</button></form></div>
<div id="jogo" hidden>
<div id="hud" class="cx"></div>
<div id="topo"><button id="bchat">Chat</button><button id="bmenu" class="p">Menu</button></div>
<div id="log" aria-live="polite"></div><div id="avisos" role="status"></div>
<div id="stick" aria-hidden="true"><i></i></div><button id="acao">Usar</button>
<div id="nomeitem"></div><div id="mochila" class="cx" role="toolbar" aria-label="Itens"></div>
<div id="falacx" class="cx" role="dialog" aria-live="polite" hidden></div>
<form id="chatf" class="cx" hidden><input id="chati" maxlength="120" aria-label="Mensagem" autocomplete="off"><button class="p">Enviar</button></form>
<div id="painel" hidden><div class="cx" role="dialog" aria-modal="true" aria-label="Menu"><div id="abas" role="tablist"></div><div id="corpo"></div></div></div>
<div id="sono" hidden><div><h2>Dormindo...</h2><p id="sonot"></p><button id="acordar">Levantar</button></div></div>
</div>
<script>
"use strict";
const D=__DADOS__;
const $=i=>document.getElementById(i),T=16,W=D.mapa[0].length,H=D.mapa.length;
function h(tag,pr={},...f){const e=document.createElement(tag);for(const k in pr)k.startsWith("on")||k in e&&k!="list"?e[k]=pr[k]:e.setAttribute(k,pr[k]);e.append(...f.filter(x=>x!=null));return e}
const guardar=(k,v)=>{try{localStorage.setItem(k,v)}catch{}},ler=k=>{try{return localStorage.getItem(k)}catch{return null}};

// ---------------------------------------------------------------- desenhos (todos feitos aqui, em pixels)
// 1 cor, 2 cor escura/segunda, 3 brilho, g verde, m madeira, b branco
const F={
raiz:["....g..g....",".....gg.g...","....gggg....","...222222...","..13111112..","..13111112..","..11111112..","...111112...","....1112....",".....12.....",".....2......"],
batata:["............","....1111....","..11311111..",".1311112111.",".1111111112.",".1121111112.",".1111111212.","..11111122..","....2222...."],
redondo:["......g.....",".....gg.....","...1gggg1...","..11111111..",".1331111112.",".1311111112.",".1111111112.",".1111111122.","..11111122..","...222222..."],
pimenta:["........gg..",".......gg...","......1gg...",".....1111...","....13111...","....13112...","...13112....","..13112.....","..1112......",".112........"],
fatia:["............","2..........2","21111111112.","211k1111k12.",".2111k11112.",".2k1111k12..","..2111112...","...222222...","....bbbb...."],
espiga:[".....11.....","....1311....","....3121....","...g1131....","...g1211g...","..gg1131g...","..gg1211gg..","...gg11gg...","....gggg....",".....gg....."],
cacho:["......mg....",".....mggg...","...11.11....","..1312131...","..1122112...","...1312131..","...1122112..","....1312....","....1122....",".....12....."],
folha:["....1111....","..11131111..",".1113111211.",".1131113111.",".1311131112.",".1111311122.","..21131122..","...222222..."],
flor:["....11......","...1311.11..","...1111131..","....122111..","..11122.....",".131.11g....",".111..gg....","......g.....",".....gg.....","....gg......"],
peixe:["............","......22....",".2...1111...",".22.111111..",".221111k111.",".2211111111.",".22.311111..",".2...3311...","......2....."],
pedra:["............",".....111....","...1131111..","..131111112.","..111112112.",".1111111122.",".1121111122.",".2111122222.","..2222222..."],
gema:["............",".....33.....","....1331....","...113111...","..11131112..","..11131122..","...111122...","....1122....",".....12....."],
madeira:["............","........11..","......11331.","....1113131.","..111111311.",".33111111...",".3131112....",".133122.....","..11........"],
fibra:["..1.....1...","..11...11.1.","...11.11.11.","...112112...","....1212....","....112.....","....mm......","....112.....","...1.12.....","..1...2....."],
saco:["............","...111111...","....1111....","...111111...","..11122111..","..11222211..","..11222211..","..11122111..","..11111111..","...111111..."],
prato:["............","....2..2....","...2..2.....","....1111....","..11212111..",".b11121121b.",".bbbbbbbbbb.","..bbbbbbbb..","....bbbb...."],
xicara:["....3..3....","...3..3.....","............","..22222222..","..1222222111","..1111111..1","..1111111.1.","..111111111.","...11111....",".bbbbbbbbb.."],
vidro:["............","...mmmmmm...","...mmmmmm...","..b111111b..","..b131111b..","..b131121b..","..b111111b..","..b111121b..","..bbbbbbbb.."],
irrigador:["3..3.33.3..3",".3..3..3..3.","....1111....","...111112...",".....12.....",".....12.....",".....12.....","...111112...","..11111122.."],
concha:["............","....1111....","..11211211..",".1121121121.",".1121121121.",".1121121121.","..11211211..","...121121...","....2222...."],
cogumelo:["............","....1111....","..11b11111..",".111111b112.",".1b11111112.",".2222222222.","....bbbb....","....bbbb....","....bbbb...."],
enxada:["....11111...","...111111m..","...11...mm..","........m...",".......mm...","......mm....",".....mm.....","....mm......","...mm.......","..mm........"],
regador:["............","..1.........",".111..1111..","..11..1..11.","...1111111.1","....111111.1","....13111111","....131111..","....111111..","....222222.."],
machado:["....111.....","...11111m...","...111111...","...11111m...","....1..mm...","......mm....",".....mm.....","....mm......","...mm.......","..mm........"],
picareta:["...11111....","..11...11m..",".......m11..","......mm.11.",".....mm...1.","....mm....1.","...mm.......","..mm........",".mm........."],
vara:["..........m.",".........mb.","........m.b.",".......m..b.","......m...b.",".....m....b.","...bm.....b.","...mm....r..","..mm.....b..",".mm........."]};
const PAL={g:"#4c9a3c",m:"#8a5a30",b:"#fff8ec",k:"#2b1d33",r:"#e04038","3":"#ffffffb0"};
function tela(w,a,fn){const c=document.createElement("canvas");c.width=w;c.height=a;fn(c.getContext("2d"));return c}
const cIcone={},cUrl={};
function icone(id){return cIcone[id]||=tela(14,14,c=>{const[f,c1,c2]=D.itens[id].f,S=F[f],q=(x,y)=>{const v=S[y]?.[x];return v&&v!="."};
 const oy=1+((12-S.length)>>1);
 for(let y=-1;y<=S.length;y++)for(let x=-1;x<13;x++){if(q(x,y)){const k=S[y][x];if(k=="3"){c.fillStyle=c1;c.fillRect(x+1,y+oy,1,1)}c.fillStyle=k=="1"?c1:k=="2"?c2:PAL[k];c.fillRect(x+1,y+oy,1,1)}
 else if(q(x-1,y)||q(x+1,y)||q(x,y-1)||q(x,y+1)){c.fillStyle="#2b1d33";c.fillRect(x+1,y+oy,1,1)}}})}
const foto=id=>h("img",{class:"px",alt:"",src:cUrl[id]||=icone(id).toDataURL()});
const rnd=(x,y,s=0)=>{let n=Math.sin(x*127.1+y*311.7+s*74.7)*43758.5453;return n-Math.floor(n)};
function bola(c,x,y,r,cor){c.fillStyle=cor;for(let j=-r;j<=r;j++){const w=Math.floor(Math.sqrt(r*r-j*j+r*.6));c.fillRect(x-w,y+j,w*2+1,1)}}
const PELE=["#f6d6b8","#e8b890","#c98a5e","#a06a48","#7a4c34","#54342a"],CAB=["#2c2024","#6a4424","#b8702c","#ecc860","#c84848","#5878c8"],ROU=["#c8443c","#3c78c0","#4c9450","#e0a020","#8850a8","#e07898"];
const cGente={};
function gente(v,d,p){const k=v.join()+d+p;return cGente[k]||=tela(16,24,c=>{const[pele,cab,rou,cal,chap]=v,r=(x,y,w,a,cor)=>{c.fillStyle=cor;c.fillRect(x,y,w,a)};
 const lado=d==1||d==2,o="#2b1d33";
 const a=p==1?1:0,b=p==3?1:0;
 r(4,17,8,6,o);r(5,17,3,5-a,cal);r(8,17,3,5-b,cal);r(5,21-a,2,2,"#4a3028");r(9,21-b,2,2,"#4a3028");
 if(lado){r(4,11,8,7,o);r(5,11,6,6,rou);r(7+(a-b)*(d==1?1:-1),12,2,4,"rgba(0,0,0,.22)");r(7+(a-b)*(d==1?1:-1),16,2,1,pele)}
 else{r(2,11,12,7,o);r(4,11,8,7,rou);r(3,12-a+1,1,4,rou);r(12,12-b+1,1,4,rou);r(3,16-a,1,1,pele);r(12,16-b,1,1,pele);r(4,16,8,1,"rgba(0,0,0,.2)")}
 r(3,2,10,10,o);r(4,1,8,11,o);r(4,3,8,8,pele);r(4,2,8,3,cab);
 if(d==3)r(4,2,8,8,cab);
 else if(lado){const m=d==1;r(m?8:4,3,4,6,cab);r(m?5:10,6,1,2,o);r(m?4:11,8,1,1,"rgba(200,60,60,.35)")}
 else{r(4,4,1,3,cab);r(11,4,1,3,cab);r(6,6,1,2,o);r(9,6,1,2,o);r(7,9,2,1,"rgba(120,30,30,.55)");r(5,8,1,1,"rgba(230,80,80,.35)");r(10,8,1,1,"rgba(230,80,80,.35)")}
 if(chap){r(2,3,12,2,o);r(3,3,10,1,chap);r(4,0,8,3,chap);r(4,2,8,1,"rgba(0,0,0,.3)")}
})}
const GRAMA=[["#86c65a","#74b44c","#9ad46c"],["#62b04c","#529c40","#78c05c"],["#cfa650","#b88c3c","#e0bc68"],["#e4edf2","#cfdde8","#f6fbff"]];
let chao=[];
function fazerChao(e){return chao[e]||=tela(W*T,H*T,c=>{const G=GRAMA[e],r=(x,y,w,a,cor)=>{c.fillStyle=cor;c.fillRect(x,y,w,a)};
 for(let y=0;y<H;y++)for(let x=0;x<W;x++){const t=D.mapa[y][x],X=x*T,Y=y*T,em=(dx,dy)=>D.mapa[y+dy]?.[x+dx];
  const pinta=(q,cores,s=1)=>{for(let i=0;i<q;i++)r(X+Math.floor(rnd(x,y,i)*15),Y+Math.floor(rnd(y,x,i+9)*15),s+(i&1),1,cores[i%cores.length])};
  if(t=="."||t=="f"){r(X,Y,T,T,G[0]);if(t=="f"){c.fillStyle=e==3?"rgba(150,130,120,.18)":"rgba(150,100,40,.16)";c.fillRect(X,Y,T,T)}
   pinta(6,[G[1],G[2]]);if(rnd(x,y,50)>.8){const a=X+3+Math.floor(rnd(x,y,51)*9),b=Y+4+Math.floor(rnd(x,y,52)*8);r(a,b,1,3,G[1]);r(a+2,b-1,1,4,G[1]);r(a+4,b,1,3,G[1]);
    if(t=="."&&e<2&&rnd(x,y,53)>.5)r(a+2,b-2,1,1,["#fff","#ffd428","#f08ab0"][x%3])}}
  else if(t==","){r(X,Y,T,T,e==3?"#c8b8a8":"#d8b480");pinta(7,e==3?["#b4a494","#dccfc2"]:["#c49c68","#e8cc9c"],2);
   for(const[dx,dy]of[[0,-1],[0,1],[-1,0],[1,0]])if(".f".includes(em(dx,dy)))for(let i=0;i<T;i++)if(rnd(x*16+i,y,dx+dy*2)>.4)r(dx?(dx<0?X:X+15):X+i,dy?(dy<0?Y:Y+15):Y+i,1,1,G[0])}
  else if(t=="s"){r(X,Y,T,T,"#f0dca0");pinta(6,["#dcc07c","#fcf0c8"])}
  else if(t=="~"){r(X,Y,T,T,e==3?"#6cb4d8":"#3f94cc");pinta(3,[e==3?"#90cce8":"#56a8da"],4);if(em(0,-1)!="~"&&em(0,-1)!="p"){r(X,Y,T,3,"#c8a868");r(X,Y+3,T,1,"#e8f8ff")}}
  else if(t=="p"){r(X,Y,T,T,"#a87444");for(let i=0;i<4;i++){r(X,Y+i*4+3,T,1,"#7a4c28");r(X+Math.floor(rnd(x,y,i)*14),Y+i*4+1,2,1,"#c08c58")}}
  else if(t=="c"){r(X,Y,T,T,"#6c5c64");pinta(7,["#5c4c56","#7e6e74"],2)}
  else{const m=x>50&&y>30&&x<W-2&&y<H-2;if(m){r(X,Y,T,T,"#54464e");r(X,Y,T,2,"#7a6a70");pinta(5,["#443840","#64545c"],3)}
   else{r(X,Y,T,T,e==3?"#a8c0c8":e==2?"#8a5c2c":"#2f6c3c");bola(c,X+8,Y+7,7,e==3?"#c8dce4":e==2?"#a87034":"#3c8048");pinta(5,e==3?["#fff"]:e==2?["#c88c44","#7a4c20"]:["#50985a","#2a5c34"],2)}}
 }})}
const COPA=[["#4a9a48","#368038","#6cb85c"],["#3c8c40","#2c7034","#58a850"],["#d07830","#a85420","#eca048"],["#c4d8e0","#9cb8c4","#f4fafc"]],AM=["#f5b91f","#cc8c10","#ffdc60"],RO=["#e070a8","#b04c84","#f8a0c8"];
const cArv={};
function arvore(e,tipo){return cArv[e+"-"+tipo]||=tela(34,44,c=>{const P=tipo==1&&e!=2?AM:tipo==2&&e!=2?RO:COPA[e],o="#2b2330";
 c.fillStyle=o;c.fillRect(13,26,8,17);c.fillStyle="#7a4c2c";c.fillRect(14,26,6,16);c.fillStyle="#98643c";c.fillRect(15,26,2,16);
 for(const[x,y,r]of[[17,11,11],[9,19,9],[25,19,9]])bola(c,x,y,r,o);
 for(const[x,y,r]of[[17,11,10],[9,19,8],[25,19,8]])bola(c,x,y,r,P[1]);
 for(const[x,y,r]of[[16,10,8],[8,17,6],[24,17,6]])bola(c,x,y,r,P[0]);
 for(let i=0;i<16;i++){c.fillStyle=P[2];c.fillRect(5+Math.floor(rnd(i,1)*22),4+Math.floor(rnd(1,i)*18),2,1)}})}
const cPed={};
function rocha(k){return cPed[k]||=tela(16,16,c=>{bola(c,8,9,7,"#2b2330");bola(c,8,9,6,"#80808c");bola(c,7,7,4,"#a0a0ac");c.fillStyle="#c0c0c8";c.fillRect(5,4,3,1);
 if(k!="pedra"){const[,a,b]=D.itens[k].f;for(const[x,y]of[[4,8],[9,5],[10,10],[6,12]]){c.fillStyle=b;c.fillRect(x,y,3,3);c.fillStyle=a;c.fillRect(x,y,2,2)}}})}
function predio(p){const[k,n,,,w,a,cor]=p;return p.img||=tela(w*T+8,a*T+18,c=>{const L=w*T,A=a*T,r=(x,y,w,a,q)=>{c.fillStyle=q;c.fillRect(x,y,w,a)},o="#2b1d33";c.translate(4,18);
 if(k=="caixa"){r(0,-2,L,A+2,o);r(1,-1,L-2,A,"#a06a38");r(1,-1,L-2,4,"#c08848");r(1,8,L-2,1,"#6c4420");r(13,1,6,5,"#f5b91f");return}
 const t=A*.5;r(1,t-6,L-2,A-t+6,o);r(2,t-6,L-4,A-t+5,"#f0dcb4");for(let y=t;y<A-2;y+=5)r(2,y,L-4,1,"#d8bc8c");r(2,A-5,L-4,4,"#8c7c84");
 for(let y=-16;y<t+2;y++){const q=Math.max(0,Math.floor((-6-y)*.9));r(-4+q,y,L+8-2*q,1,o);r(-3+q,y,L+6-2*q,1,cor);if((y+16)%5==4)r(-3+q,y,L+6-2*q,1,"rgba(0,0,0,.25)");else if((y+16)%5==0)r(-3+q,y,L+6-2*q,1,"rgba(255,255,255,.18)")}
 const d=(w>>1)*T;r(d,A-22,T,22,o);r(d+1,A-21,T-2,20,"#7a4a28");r(d+3,A-18,T-6,7,"#94603a");r(d+11,A-10,2,2,"#f5b91f");
 for(const x of[8,L-22])if(Math.abs(x-d)>14){r(x,A-24,14,13,o);r(x+1,A-23,12,11,"#9cd4ec");r(x+6,A-23,2,11,"#7a4a28");r(x+1,A-18,12,1,"#7a4a28");r(x-1,A-11,16,3,"#7a4a28")}
 const s={loja:"s_nabo",ferraria:"picareta",padaria:"pao"}[k];if(s){r(d-3,t-14,22,20,o);r(d-2,t-13,20,18,"#fbeed0");c.drawImage(icone(s),d+1,t-11)}
})}

// ---------------------------------------------------------------- estado
let ws,eu={inv:{},ouro:0,en:100,ferr:{},am:{},hoje:{}},id=0,M=null,js={},ns={},quem={},sel="enxada",painel=null,sub="Como jogar",pesca=null,balao={},dentro=false,x=0,y=0,dir=0,anda=0,anim=0,golpe=0,tentar=0;
const envia=m=>ws?.readyState==1&&ws.send(JSON.stringify(m));
const est=()=>M?Math.floor(M.dia/D.dias)%4:0;
const solido=(a,b)=>{const t=D.mapa[b]?.[a];if(!t||t=="#"||t=="~")return true;if(D.predios.some(p=>a>=p[2]&&a<p[2]+p[4]&&b>=p[3]&&b<p[3]+p[5]))return true;return D.solidos.includes(M?.obj[a+","+b]?.k)};

// ---------------------------------------------------------------- entrada
let vis=[1,1,0];try{const v=JSON.parse(ler("vi_vis"));if(v?.length==3)vis=v}catch{}
$("nome").value=ler("vi_nome")||"";$("faz").value=new URLSearchParams(location.search).get("fazenda")||ler("vi_faz")||"";
[["Pele",PELE],["Cabelo",CAB],["Roupa",ROU]].forEach(([n,cs],k)=>{const g=h("div",{class:"cores",role:"group","aria-label":n});
 cs.forEach((c,i)=>{const b=h("button",{type:"button","aria-label":n+" "+(i+1),"aria-pressed":vis[k]==i,onclick(){vis[k]=i;[...g.children].forEach((e,j)=>e.setAttribute("aria-pressed",j==i))}});b.style.background=c;g.append(b)});
 const l=h("div",{},h("b",{},n),g);l.style.flex="1 1 100%";$("visual").append(l)});
let segredo=ler("vi_segredo");
if(!segredo){segredo=[...crypto.getRandomValues(new Uint8Array(24))].map(b=>b.toString(16).padStart(2,"0")).join("");guardar("vi_segredo",segredo)}
const erro=m=>{$("erro").textContent=m;$("erro").hidden=!m};
$("entrada").firstChild.onsubmit=e=>{e.preventDefault();erro("");guardar("vi_nome",$("nome").value);guardar("vi_faz",$("faz").value);guardar("vi_vis",JSON.stringify(vis));document.activeElement.blur();ligar()};
function ligar(){ws?.close();const s=ws=new WebSocket(new URL("ws",location.href.split(/[?#]/)[0]).href.replace(/^http/,"ws"));
 s.onopen=()=>envia({t:"entrar",nome:$("nome").value,fazenda:$("faz").value,segredo,vis});
 s.onmessage=e=>{const m=JSON.parse(e.data);R[m.t]?.(m)};
 s.onclose=()=>{if(s!=ws)return;if(dentro){aviso("Conexão caiu. Tentando voltar...");setTimeout(()=>s==ws&&ligar(),Math.min(10000,1000*2**tentar++))}else if($("erro").hidden)erro("Sem conexão com o servidor. Tente de novo.")}}
setInterval(()=>envia({t:"ping"}),20000);
function voltar(m){dentro=false;$("jogo").hidden=true;$("entrada").hidden=false;erro(m);const s=ws;ws=null;s?.close()}

// ---------------------------------------------------------------- mensagens do servidor
const R={
 ini(m){id=m.id;dentro=true;tentar=0;$("entrada").hidden=true;$("jogo").hidden=false;$("sono").hidden=true;pesca=null;js={};R.mundo(m);envia({t:"item",i:sel});
  if(m.novo)setTimeout(()=>aviso("Bem-vindo ao vale! Use a enxada, plante as sementes e regue todo dia. A Wiki está no Menu."),600)},
 mundo(m){M=m;x=m.x;y=m.y;ns={};if(m.novo&&m.t=="mundo"){$("sono").hidden=true;aviso(`Dia ${m.dia%D.dias+1} de ${D.estacoes[est()]}. ${({sol:"Tempo bom.",chuva:"Está chovendo: não precisa regar!",neve:"Está nevando."})[m.clima]}`)}hud()},
 t(m){if(!M)return;const a=Math.floor(M.h/10);M.h=m.h;if(Math.floor(m.h/10)!=a)hud();
  const vivos={};for(const[i,X,Y,d,it,p]of m.j){vivos[i]=1;const j=js[i]||={x:X,y:Y};Object.assign(j,{X,Y,d,it,p})}for(const i in js)if(!vivos[i])delete js[i];
  m.n.forEach(([X,Y,d],k)=>{const n=ns[k]||={x:X,y:Y};Object.assign(n,{X,Y,d})})},
 cel(m){for(const k in m.s)m.s[k]?M.solo[k]=m.s[k]:delete M.solo[k];for(const k in m.o){if(m.o[k]){if(M.obj[k])m.o[k].treme=performance.now();M.obj[k]=m.o[k]}else delete M.obj[k]}},
 eu(m){eu=m;if(!D.ferramentas[sel]&&!eu.inv[sel])escolher("enxada");barra();hud();if(painel)pintar(true)},
 pos(m){x=m.x;y=m.y},
 quem(m){quem={};let d=0;for(const j of m.l){quem[j.id]=j;d+=j.dorme}$("sono").hidden=!quem[id]?.dorme;$("sonot").textContent=`Esperando todos dormirem: ${d} de ${m.l.length}`;if(painel=="Jogadores")pintar(true)},
 chat(m){const l=h("div",{},m.n?h("b",{},m.n+": "):null,m.m);$("log").append(l);while($("log").children.length>6)$("log").firstChild.remove();setTimeout(()=>l.remove(),12000);if(m.id)balao[m.id]={m:m.m,ate:performance.now()+5000}},
 aviso(m){aviso(m.m)},ganhou(m){aviso(`+${m.q} ${D.itens[m.i].n}`,m.i,1800)},
 recusa(m){voltar(m.m)},fim(m){voltar(m.m)},
 abrir(m){abrir(m.o)},pesca(m){pesca=m.on?m:null;botao()},mordeu(){if(pesca){pesca.mordeu=1;botao();navigator.vibrate?.(150)}},
 fala(m){const n=D.npcs[m.i],b=$("falacx");b.replaceChildren(h("h2",{},n.n),h("p",{},m.m),h("div",{class:"lin"}));const l=b.lastChild;
  if(m.pts)l.append(h("b",{class:"cora"},(m.pts>0?"+":"")+m.pts+" de amizade"));
  else if(!D.ferramentas[sel]&&eu.inv[sel]&&!eu.hoje[m.i]?.[1])l.append(h("button",{class:"p",onclick(){envia({t:"presente",n:m.i,i:sel})}},"Dar "+D.itens[sel].n));
  else if(!eu.hoje[m.i]?.[1])l.append(h("small",{},"Para dar presente, segure um item antes de falar."));
  l.append(h("button",{onclick:fecharFala},"Tchau"));b.hidden=false}};
function fecharFala(){$("falacx").hidden=true}
function aviso(m,i,ms=4200){const e=h("div",{class:"cx"},m);if(i){const f=foto(i);f.width=24;e.prepend(f)}$("avisos").append(e);while($("avisos").children.length>4)$("avisos").firstChild.remove();setTimeout(()=>e.remove(),ms)}

// ---------------------------------------------------------------- interface
const hora=m=>String(Math.floor(m/60)%24).padStart(2,"0")+":"+String(Math.floor(m%60/10)*10).padStart(2,"0");
function hud(){if(!M)return;$("hud").replaceChildren(h("b",{},hora(M.h)),` · ${D.estacoes[est()]}, dia ${M.dia%D.dias+1}`,h("br"),`${({sol:"Sol",chuva:"Chuva",neve:"Neve"})[M.clima]} · ${eu.ouro} moedas`,h("div",{id:"barra",role:"meter","aria-label":"Energia","aria-valuenow":eu.en,"aria-valuemin":0,"aria-valuemax":100},h("i")),h("small",{},`Energia ${eu.en}`));
 const i=$("barra").firstChild;i.style.width=eu.en+"%";if(eu.en<25)i.style.background="#e05040"}
const daMao=()=>[...Object.keys(D.ferramentas),...Object.keys(eu.inv)];
function barra(){const s=$("mochila").scrollLeft;$("mochila").replaceChildren(...daMao().map(i=>h("button",{class:"it","aria-label":D.itens[i].n+(eu.inv[i]?" x"+eu.inv[i]:""),title:D.itens[i].n,"aria-pressed":i==sel,"data-i":i,onclick(){escolher(i);this.blur()}},foto(i),eu.inv[i]?h("span",{},eu.inv[i]):null)));$("mochila").scrollLeft=s;$("nomeitem").textContent=D.itens[sel].n+(D.ferramentas[sel]&&eu.ferr[sel]?" de "+D.niveis[eu.ferr[sel]].toLowerCase():"")}
function escolher(i){sel=i;envia({t:"item",i});barra();botao();$("mochila").querySelector(`[data-i="${i}"]`)?.scrollIntoView({block:"nearest",inline:"nearest"})}
function botao(){$("acao").textContent=pesca?(pesca.mordeu?"PUXE!":"..."):"Usar"}
const ABAS=["Mochila","Fabricar","Amizades","Jogadores","Wiki"];
function abrir(a){if(a=="caixa")a="Vender";if(a=="casa")a="Casa";if(a=="loja")a="Loja";if(a=="ferraria")a="Ferraria";if(a=="padaria")a="Padaria";painel=a;$("painel").hidden=false;pintar();$("abas").querySelector("[aria-selected=true]")?.focus()}
function fechar(){painel=null;$("painel").hidden=true}
const linha=(i,t,s,...b)=>h("div",{class:"l"},typeof i=="string"?foto(i):i,h("div",{},h("b",{},t),h("small",{},s)),h("div",{class:"bt"},...b));
const bt=(t,f,off,c)=>h("button",{onclick:f,disabled:!!off,class:c||""},t);
const nomeQ=r=>Object.entries(r).map(([i,q])=>`${q} ${D.itens[i].n.toLowerCase()} (tem ${eu.inv[i]||0})`).join(", ");
const coracoes=p=>{const n=Math.floor((p||0)/100);return h("span",{class:"cora","aria-label":n+" de 10 corações"},"♥".repeat(n)+"♡".repeat(10-n))};
function rosto(v){const c=gente(v,0,0);return h("img",{class:"px",alt:"",src:tela(14,14,q=>q.drawImage(c,-1,0)).toDataURL()})}
const TELAS={
 Mochila(){const l=Object.keys(eu.inv);return[h("h2",{},"Mochila"),...Object.keys(D.ferramentas).map(i=>linha(i,`${D.itens[i].n} (${D.niveis[eu.ferr[i]||0].toLowerCase()})`,D.itens[i].d)),
  ...l.map(i=>{const t=D.itens[i];return linha(i,`${t.n} x${eu.inv[i]}`,`${t.d} Vale ${t.v} moedas.${t.e?` Dá ${t.e} de energia.`:""}`,t.e?bt("Comer",()=>envia({t:"comer",i}),eu.en>=100):null,bt("Segurar",()=>{escolher(i);fechar()}))})]},
 Fabricar(){return[h("h2",{},"Fabricar e cozinhar"),...Object.entries(D.receitas).map(([i,r])=>linha(i,D.itens[i].n,`${nomeQ(r)}. ${D.itens[i].d}${D.itens[i].e?` Dá ${D.itens[i].e} de energia.`:""}`,bt("Fazer",()=>envia({t:"fabricar",i}),Object.entries(r).some(([k,q])=>(eu.inv[k]||0)<q),"p")))]},
 Amizades(){return[h("h2",{},"Amizades"),h("p",{},"Converse todo dia e dê um presente por dia. Com 3 corações, a pessoa te dá um presente e conta coisas novas."),...Object.entries(D.npcs).map(([i,n])=>{const g=eu.hoje[i]||[0,0],e=linha(rosto(n.vis),n.n,`${n.o}. ${g[0]?"Já conversou hoje":"Ainda não conversou hoje"}, ${g[1]?"presente dado.":"sem presente hoje."}`);e.children[1].append(coracoes(eu.am[i]));return e})]},
 Jogadores(){const u=location.origin+location.pathname+"?fazenda="+encodeURIComponent($("faz").value.toLowerCase());return[h("h2",{},"Jogadores online"),...Object.values(quem).map(j=>linha(rosto(visual(j.vis)),j.n+(j.id==id?" (você)":""),j.dorme?"Dormindo":"No vale")),h("h3",{},"Chamar amigos"),h("p",{},"Mande este link. Quem abrir entra na sua fazenda."),h("input",{readOnly:true,value:u,"aria-label":"Link da fazenda",onfocus(){this.select()}}),h("p",{},bt("Copiar link",async()=>{try{await navigator.clipboard.writeText(u);aviso("Link copiado.")}catch{aviso("Segure o link para copiar.")}},0,"p")," ",bt("Sair da fazenda",()=>{fechar();voltar("")}))]},
 Loja(){return[...compra("loja","Loja da Jurema",Object.entries(D.culturas).filter(([,c])=>c[5].includes(est())).map(([i,c])=>["s_"+i,c[2],`Cresce em ${c[1]} dias. A colheita vale ${c[3]}.${c[6]?` Dá de novo a cada ${c[6]} dias.`:""}`])),...TELAS.Vender()]},
 Padaria(){return compra("padaria","Padaria do Bené",Object.entries(D.lojas.padaria).map(([i,p])=>[i,p,`Dá ${D.itens[i].e} de energia.`]))},
 Ferraria(){return[h("h2",{},"Melhorar ferramentas"),h("p",{},"Cada nível dá mais força, ou alcança mais quadrados na enxada e no regador. Na vara, atrai peixes raros."),...Object.keys(D.ferramentas).map(i=>{const n=eu.ferr[i]||0,m=D.melhorias[n];return linha(i,`${D.itens[i].n} (${D.niveis[n].toLowerCase()})`,m?`Para ${D.niveis[n+1].toLowerCase()}: ${m[2]} moedas e ${nomeQ({[m[0]]:m[1]})}`:"Nível máximo.",m?bt("Melhorar",()=>envia({t:"melhorar",i}),eu.ouro<m[2]||(eu.inv[m[0]]||0)<m[1],"p"):null)}),...compra("ferraria","Comprar materiais",Object.entries(D.lojas.ferraria).map(([i,p])=>[i,p,D.itens[i].d]))]},
 Vender(){const l=Object.keys(eu.inv);return[h("h2",{},"Vender"),...(l.length?l.map(i=>linha(i,`${D.itens[i].n} x${eu.inv[i]}`,`${D.itens[i].v} moedas cada`,bt("1",()=>envia({t:"vender",i,q:1})),bt(`Tudo (${D.itens[i].v*eu.inv[i]})`,()=>envia({t:"vender",i,q:eu.inv[i]}),0,"p"))):[h("p",{},"Você não tem nada para vender ainda.")])]},
 Casa(){return[h("h2",{},"Sua casa"),h("p",{},"Dormir passa para o próximo dia, enche a energia e faz as plantas regadas crescerem. Com amigos online, o dia só passa quando todos dormirem."),bt("Dormir",()=>{fechar();envia({t:"dormir",on:1})},0,"p")]},
 Wiki:wiki};
function compra(l,t,itens){return[h("h2",{},t),h("p",{},`Você tem ${eu.ouro} moedas.`),...itens.map(([i,p,s])=>linha(i,`${D.itens[i].n}: ${p} moedas`,s,...[1,5,10].map(q=>bt("+"+q,()=>envia({t:"comprar",l,i,q}),eu.ouro<p*q,q==1?"p":""))))]}
function pintar(fica){if(fica&&painel=="Wiki")return;const s=$("corpo").scrollTop,ab=ABAS.includes(painel)?ABAS:[painel];
 $("abas").replaceChildren(...ab.map(a=>h("button",{role:"tab","aria-selected":a==painel,onclick(){painel=a;pintar()}},a)),h("button",{id:"x","aria-label":"Fechar",onclick:fechar},"Fechar"));
 $("corpo").replaceChildren(...TELAS[painel]());$("corpo").scrollTop=fica?s:0}

// ---------------------------------------------------------------- Wiki (montada com as mesmas tabelas das regras)
const nomes=l=>l.map(i=>D.itens[i].n).join(", "),ests=l=>l.length==4?"Ano todo":l.map(e=>D.estacoes[e]).join(" e ");
const txt=(t,s)=>h("div",{class:"l"},h("div",{},h("b",{},t),h("small",{},s)));
const lugar=(X,Y)=>X<30&&Y<28?"na fazenda":X<22&&Y>29?"na floresta":Y>29&&Y<50&&X<50?"no lago":X>47&&X<57&&Y>12&&Y<18?"na praça":X>37&&Y<28?"na vila":"na estrada";
const WIKI={
 "Como jogar":()=>[
  txt("Controles no celular","Direcional à esquerda para andar, botão Usar à direita. Também dá para tocar direto em um quadrado perto de você. Toque na barra de baixo para trocar de item."),
  txt("Controles no PC","WASD ou setas para andar, Espaço ou E para usar, clique do mouse em um quadrado perto. 1 a 9 ou a roda do mouse trocam de item. I abre o menu, T abre o chat, Esc fecha."),
  txt("Primeiro dia","1. Escolha a enxada e use na terra da fazenda. 2. Escolha as sementes e plante. 3. Regue. 4. Durma na sua casa. Repita a rega todo dia até colher."),
  txt("Tempo",`Um dia vai das 6:00 às 2:00 e dura 10 minutos reais. Cada estação tem ${D.dias} dias. O tempo só passa com alguém online.`),
  txt("Energia","Cada uso de ferramenta gasta 2 de energia (a vara gasta 4). Comer recupera um pouco. Dormir em casa enche tudo. Se passar das 2:00 acordado, você começa o dia com 60."),
  txt("Dinheiro","Venda na caixa ao lado da sua casa ou na Loja da Jurema. Cada jogador tem suas moedas e sua mochila. As plantações são de todos da fazenda."),
  txt("Pesca","Use a vara virado para a água. Quando aparecer o ! aperte de novo em até 1,8 segundo. Se andar, a linha volta."),
  txt("Chuva e irrigador","Na chuva não precisa regar. O irrigador rega os 8 quadrados em volta toda manhã. Para recolher, use a picareta."),
  txt("Multiplayer",`Até ${D.maxon} jogadores online por fazenda. Mande o link que aparece em Menu > Jogadores.`)],
 Plantas:()=>Object.entries(D.culturas).map(([i,c])=>linha(i,c[0],`${ests(c[5])}. Cresce em ${c[1]} dias regados${c[6]?`, depois dá de novo a cada ${c[6]}`:""}. Semente ${c[2]}, vende por ${c[3]}. Energia ${c[4]}.`)),
 Peixes:()=>Object.entries(D.peixes).map(([i,p])=>linha(i,p[0],`${ests(p[3])}, das ${p[4]}:00 às ${p[5]%24}:00. ${p[6]>=20?"Comum":p[6]>=10?"Incomum":p[6]>1?"Raro":"Lendário"}. Vende por ${p[1]}. Energia ${p[2]}.`)),
 Personagens:()=>Object.values(D.npcs).map(n=>linha(rosto(n.vis),n.n,`${n.o}. Ama: ${nomes(n.gosta)}. Não gosta: ${nomes(n.odeia)}. Onde fica: ${n.rota.map(([a,X,Y])=>`${a}:00 ${lugar(X,Y)}`).join(", ")}. Com 3 corações dá ${n.premio[1]}x ${D.itens[n.premio[0]].n.toLowerCase()}.`)),
 Receitas:()=>Object.entries(D.receitas).map(([i,r])=>linha(i,D.itens[i].n,`${Object.entries(r).map(([k,q])=>q+" "+D.itens[k].n.toLowerCase()).join(" + ")}. Vende por ${D.itens[i].v}.${D.itens[i].e?` Energia ${D.itens[i].e}.`:""} ${D.itens[i].d}`)),
 Ferramentas:()=>[...Object.keys(D.ferramentas).map(i=>linha(i,D.itens[i].n,D.itens[i].d)),...D.melhorias.map((m,k)=>linha(m[0],"Nível "+D.niveis[k+1].toLowerCase(),`${m[1]} ${D.itens[m[0]].n.toLowerCase()} e ${m[2]} moedas na Ferraria.`))],
 Itens:()=>Object.entries(D.itens).filter(([,t])=>["Material","Comida"].includes(t.c)).map(([i,t])=>linha(i,t.n,`${t.d} Vende por ${t.v}.${t.e?` Energia ${t.e}.`:""}`)),
 Lugares:()=>[txt("Fazenda (noroeste)","Sua casa, a caixa de vendas e a única terra onde dá para plantar."),txt("Vila (nordeste)","Loja de sementes, Ferraria, Padaria, a praça e as casas dos moradores."),txt("Lago (centro-sul)","Pesca no píer ou na margem. A areia tem conchas."),txt("Floresta (sudoeste)","Árvores que voltam a crescer e coisas para catar no chão, que mudam com a estação."),txt("Mina (sudeste)","Pedras, cobre, ferro, ouro e ametistas. As rochas voltam toda manhã.")]};
function wiki(){const lista=h("div"),b=h("div",{id:"subs"}),q=h("input",{type:"search",placeholder:"Procurar na Wiki","aria-label":"Procurar na Wiki"});
 const lim=s=>s.normalize("NFD").replace(/[\u0300-\u036f]/g,"").toLowerCase();
 const ver=()=>{const p=lim(q.value.trim());[...b.children].forEach(e=>e.setAttribute("aria-pressed",!p&&e.textContent==sub));
  if(!p)return lista.replaceChildren(...WIKI[sub]());
  const r=[];for(const s in WIKI){const a=WIKI[s]().filter(e=>lim(e.textContent).includes(p));if(a.length)r.push(h("h3",{},s),...a)}
  lista.replaceChildren(...(r.length?r:[h("p",{},"Nada encontrado. Tente outra palavra.")]))};
 b.append(...Object.keys(WIKI).map(s=>h("button",{onclick(){sub=s;q.value="";ver()}},s)));q.oninput=ver;ver();return[h("h2",{},"Wiki do Vale"),q,b,lista]}

// ---------------------------------------------------------------- controles
const tec={},eixo={x:0,y:0};
const livre=()=>dentro&&!painel&&$("chatf").hidden&&$("sono").hidden;
function mandaPos(){const s=x.toFixed(2)+","+y.toFixed(2)+dir;if(s!=mandou&&dentro){mandou=s;envia({t:"mov",x:+x.toFixed(3),y:+y.toFixed(3),d:dir})}}
function agir(a,b){if(!livre()||!M)return;if(!$("falacx").hidden){fecharFala();return}golpe=performance.now();
 if(a==null){const v=[[0,1],[-1,0],[1,0],[0,-1]][dir],k=Math.floor(x)+","+Math.floor(y),s=M.solo[k];
  if(M.obj[k]?.k=="col"||s?.c&&s.d>=D.culturas[s.c][1]){a=Math.floor(x);b=Math.floor(y)}else{a=Math.floor(x+v[0]);b=Math.floor(y+v[1])}}
 else if(a!=Math.floor(x)||b!=Math.floor(y)){const dx=a+.5-x,dy=b+.5-y;dir=Math.abs(dx)>Math.abs(dy)?(dx>0?2:1):(dy>0?0:3)}
 mandaPos();if(a>=0&&b>=0&&a<W&&b<H)envia({t:"agir",x:a,y:b,i:sel})}
addEventListener("keydown",e=>{if(!dentro)return;const k=e.key.toLowerCase();
 if(k=="escape"){if(!$("chatf").hidden)$("chatf").hidden=true;else if(!$("falacx").hidden)fecharFala();else painel?fechar():abrir("Mochila");return}
 if(/^(INPUT)$/.test(e.target.tagName))return;
 if(!livre())return;
 if([" ","e"].includes(k)){if(e.target.closest("#falacx"))return;e.preventDefault();if(!e.repeat)agir();else if(!pesca)agir()}
 else if(k=="i"||k=="m")abrir("Mochila");
 else if(k=="t"){e.preventDefault();chat()}
 else if(k>="1"&&k<="9"){const i=daMao()[k-1];i&&escolher(i)}
 else{if(k.startsWith("arrow"))e.preventDefault();tec[k]=1}});
addEventListener("keyup",e=>delete tec[e.key.toLowerCase()]);
const solta=()=>{for(const k in tec)delete tec[k];eixo.x=eixo.y=0;$("stick").firstChild.style.transform=""};addEventListener("blur",solta);
addEventListener("wheel",e=>{if(!livre()||e.target.closest("#mochila"))return;const l=daMao();escolher(l[(l.indexOf(sel)+(e.deltaY>0?1:-1)+l.length)%l.length])},{passive:true});
$("c").addEventListener("pointerdown",e=>{if(!M||!cam)return;const a=Math.floor((e.clientX*cam.r/cam.z+cam.x)/T),b=Math.floor((e.clientY*cam.r/cam.z+cam.y)/T);if(pesca)agir();else if(Math.hypot(a+.5-x,b+.5-y)<=2.6)agir(a,b);else fecharFala()});
{const s=$("stick"),mv=e=>{const r=s.getBoundingClientRect(),R=r.width/2;let a=(e.clientX-r.left-R)/R,b=(e.clientY-r.top-R)/R;const d=Math.hypot(a,b);if(d>1){a/=d;b/=d}s.firstChild.style.transform=`translate(${a*R*.7}px,${b*R*.7}px)`;eixo.x=d<.2?0:a;eixo.y=d<.2?0:b};
s.onpointerdown=e=>{s.setPointerCapture(e.pointerId);mv(e)};s.onpointermove=e=>s.hasPointerCapture(e.pointerId)&&mv(e);s.onpointerup=s.onpointercancel=solta}
{let rep;const b=$("acao"),para=()=>clearInterval(rep);b.onpointerdown=e=>{e.preventDefault();agir();para();rep=setInterval(()=>!pesca&&sel!="vara"&&$("falacx").hidden&&agir(),300)};b.onpointerup=b.onpointercancel=b.onpointerleave=para;b.onclick=e=>{if(e.detail==0)agir()}}
addEventListener("contextmenu",e=>e.target.tagName!="INPUT"&&e.preventDefault());
$("bmenu").onclick=()=>abrir("Mochila");$("bchat").onclick=chat;$("acordar").onclick=()=>envia({t:"dormir",on:0});
$("painel").onclick=e=>e.target==$("painel")&&fechar();
function chat(){if(!livre())return;$("chatf").hidden=false;$("chati").focus();solta()}
$("chatf").onsubmit=e=>{e.preventDefault();envia({t:"chat",m:$("chati").value});$("chati").value="";$("chatf").hidden=true;$("chati").blur()};

// ---------------------------------------------------------------- desenho do mundo
const cv=$("c"),g=cv.getContext("2d"),luz=document.createElement("canvas"),lg=luz.getContext("2d");let cam=null,ult=0,envio=0,mandou="";
const visual=v=>[PELE[v[0]],CAB[v[1]],ROU[v[2]],"#3c4468",""];
const cabe=(a,b)=>{for(const i of[-.28,.28])for(const j of[-.2,.25])if(solido(Math.floor(a+i),Math.floor(b+j)))return false;return true};
function quadro(t){requestAnimationFrame(quadro);const dt=Math.min(.05,(t-ult)/1000);ult=t;
 const r=Math.min(devicePixelRatio||1,2),w=Math.round(innerWidth*r),a=Math.round(innerHeight*r);if(cv.width!=w||cv.height!=a){cv.width=w;cv.height=a}
 const z=Math.max(1,Math.floor(Math.min(w,a)/(11*T))),vw=w/z,va=a/z;
 if(!M){g.imageSmoothingEnabled=false;g.setTransform(z,0,0,z,0,0);const s=t/150%300;g.drawImage(fazerChao(0),-330-s,-40);return}
 anda=0;if(livre()){let dx=eixo.x+(tec.d||tec.arrowright?1:0)-(tec.a||tec.arrowleft?1:0),dy=eixo.y+(tec.s||tec.arrowdown?1:0)-(tec.w||tec.arrowup?1:0),d=Math.hypot(dx,dy);
  if(d>.01){if(d>1){dx/=d;dy/=d}dir=Math.abs(dx)>Math.abs(dy)?(dx>0?2:1):(dy>0?0:3);const v=D.vel*dt;anda=1;
   const preso=!cabe(x,y);if(preso||cabe(x+dx*v,y))x+=dx*v;if(preso||cabe(x,y+dy*v))y+=dy*v}}
 if(t-envio>100){envio=t;mandaPos()}
 for(const o of[...Object.values(js),...Object.values(ns)]){const f=Math.min(1,dt*9),ax=o.X-o.x,ay=o.Y-o.y;o.m=Math.hypot(ax,ay)>.03;if(Math.hypot(ax,ay)>5){o.x=o.X;o.y=o.Y}else{o.x+=ax*f;o.y+=ay*f}}
 const lim=(v,n,m)=>m<n?(m-n)/2:Math.max(0,Math.min(m-n,v)),cx=Math.round(lim(x*T-vw/2,vw,W*T)*z)/z,cy=Math.round(lim(y*T-va/2,va,H*T)*z)/z;cam={x:cx,y:cy,z,r};
 g.setTransform(1,0,0,1,0,0);g.fillStyle="#1c1424";g.fillRect(0,0,w,a);g.setTransform(z,0,0,z,-cx*z,-cy*z);g.imageSmoothingEnabled=false;
 const e=est();g.drawImage(fazerChao(e),0,0);
 const x0=Math.floor(cx/T)-1,x1=x0+vw/T+3,y0=Math.floor(cy/T)-1,y1=y0+va/T+5;
 const vis_=(X,Y)=>X>=x0-1&&X<=x1&&Y>=y0&&Y<=y1;
 g.fillStyle="rgba(255,255,255,.5)";for(let Y=Math.max(0,y0);Y<Math.min(H,y1);Y++)for(let X=Math.max(0,x0);X<Math.min(W,x1);X++)if(D.mapa[Y][X]=="~"){const f=(t/900+rnd(X,Y)*6)%6;if(f<1)g.fillRect(X*T+3+rnd(Y,X)*6,Y*T+4+rnd(X,Y,2)*8,Math.round(4*Math.sin(f*3.14))+1,1)}
 for(const k in M.solo){const[X,Y]=k.split(",").map(Number);if(!vis_(X,Y))continue;const s=M.solo[k];g.fillStyle=s.a?"#5c3c30":"#94643c";g.fillRect(X*T,Y*T,T,T);g.fillStyle=s.a?"#482c24":"#7c5030";for(let i=2;i<T;i+=4)g.fillRect(X*T+1,Y*T+i,T-2,1)}
 // alvo
 if(livre()){const v=[[0,1],[-1,0],[1,0],[0,-1]][dir];g.strokeStyle="rgba(255,255,255,.6)";g.lineWidth=1;g.strokeRect(Math.floor(x+v[0])*T+.5,Math.floor(y+v[1])*T+.5,T-1,T-1)}
 const F_=[];const poe=(b,f)=>F_.push([b,f]);
 const sombra=(X,Y,r)=>{g.fillStyle="rgba(30,16,40,.25)";g.beginPath();g.ellipse(X,Y,r,r*.4,0,0,7);g.fill()};
 for(const p of D.predios){const[k,,X,Y,pw,pa]=p;poe(Y+pa-.2,()=>{if(k=="ipe"){sombra(X*T+8,Y*T+13,14);g.drawImage(arvore(e==2?0:e,1),X*T-20,Y*T-56,56,72)}else g.drawImage(predio(p),X*T-4,Y*T-18)})}
 for(const k in M.solo){const s=M.solo[k];if(!s.c)continue;const[X,Y]=k.split(",").map(Number);if(!vis_(X,Y))continue;poe(Y+.75,()=>planta(X*T,Y*T,s.c,s.d,t))}
 for(const k in M.obj){const o=M.obj[k],[X,Y]=k.split(",").map(Number);if(!vis_(X,Y))continue;const q=t-(o.treme||-999)<200?Math.round(Math.sin(t/20)):0;
  poe(Y+.8,()=>{const px=X*T+q,py=Y*T;if(o.k=="arvore"){sombra(px+8,py+13,10);const v=rnd(X,Y,3);g.drawImage(arvore(e,v>.88?1:v>.8?2:0),px-9,py-28)}
   else if(o.k=="mato"){const G=e==3?["#a8b8a0","#c8d4c0"]:e==2?["#a87c30","#c89c48"]:["#3c8438","#5ca84c"];for(let i=0;i<7;i++){g.fillStyle=G[i&1];g.fillRect(px+2+i*2,py+6+(i*5%4),1,9-(i*5%4))}}
   else if(o.k=="col"){sombra(px+8,py+13,5);g.drawImage(icone(o.i),px+1,py+Math.round(Math.sin(t/400+X)))}
   else if(o.k=="irrigador"){sombra(px+8,py+14,6);g.drawImage(icone("irrigador"),px+1,py+1)}
   else{sombra(px+8,py+14,7);g.drawImage(rocha(o.k),px,py)}})}
 const boneco=(v,X,Y,d,m,nome,o)=>poe(Y,()=>{const px=Math.round(X*T*z)/z,py=Math.round(Y*T*z)/z;sombra(px,py+4,6);const q=m?Math.floor(t/130)%4:0;
  const it=o.it&&D.itens[o.it],des=it&&(()=>{const ba=o.golpe&&t-o.golpe<180?1:0,s=d==1?-1:1;g.save();g.translate(px+(d==1?-6:6)+(d==2?ba*3:d==1?-ba*3:0),py-7+(d==0?ba*4:d==3?-ba*3:0));g.scale(s,1);g.rotate(ba*.7);g.drawImage(icone(o.it),-5,-6,11,11);g.restore()});
  if(d==3)des&&des();g.drawImage(gente(v,d,q),px-8,py-19);if(d!=3)des&&des();
  if(o.p){g.strokeStyle="#fff";g.lineWidth=.5;const f=[[0,1.6],[-1.6,0],[1.6,0],[0,-1.6]][d];g.beginPath();g.moveTo(px+6,py-12);g.quadraticCurveTo(px+f[0]*8,py-16,px+f[0]*T,py+f[1]*T);g.stroke();g.fillStyle="#e04038";g.fillRect(px+f[0]*T-1,py+f[1]*T-1+Math.sin(t/200),3,3)}});
 const nomes_=[];
 for(const i in js){if(i==id)continue;const j=js[i],q=quem[i];if(!q||q.dorme)continue;boneco(visual(q.vis),j.x,j.y,j.d,j.m,q.n,j);nomes_.push([q.n,j.x,j.y,i])}
 boneco(visual(quem[id]?.vis||vis),x,y,dir,anda,"",{it:sel,golpe,p:pesca});nomes_.push(["",x,y,id]);
 Object.values(D.npcs).forEach((n,k)=>{const o=ns[k];if(o){boneco(n.vis,o.x,o.y,o.d,o.m,n.n,{});nomes_.push([n.n,o.x,o.y])}});
 F_.sort((p,q)=>p[0]-q[0]).forEach(f=>f[1]());
 // luz
 const cave=y>32&&x>53,min=M.h,esc=Math.max(cave?.45:0,min<18*60?0:Math.min(.68,(min-18*60)/240*.68),M.clima=="chuva"?.18:0);
 if(esc>0){const lw=Math.ceil(vw/2)+1,la=Math.ceil(va/2)+1;if(luz.width!=lw||luz.height!=la){luz.width=lw;luz.height=la}lg.globalCompositeOperation="source-over";lg.clearRect(0,0,lw,la);lg.fillStyle=`rgba(22,16,62,${esc})`;lg.fillRect(0,0,lw,la);lg.globalCompositeOperation="destination-out";
  const br=(X,Y,R)=>{const q=lg.createRadialGradient(X,Y,0,X,Y,R);q.addColorStop(0,"rgba(0,0,0,.8)");q.addColorStop(1,"rgba(0,0,0,0)");lg.fillStyle=q;lg.fillRect(X-R,Y-R,R*2,R*2)};
  if(esc>.2){br((x*T-cx)/2,(y*T-8-cy)/2,34);for(const i in js)if(i!=id)br((js[i].x*T-cx)/2,(js[i].y*T-8-cy)/2,30);if(min>18*60)for(const p of D.predios)if(p[4]>3)br(((p[2]+p[4]/2)*T-cx)/2,((p[3]+p[5])*T-8-cy)/2,38)}
  g.imageSmoothingEnabled=true;g.drawImage(luz,cx,cy,lw*2,la*2);g.imageSmoothingEnabled=false}
 if(M.clima!="sol"&&!cave){const nv=M.clima=="neve";g.fillStyle=nv?"rgba(255,255,255,.85)":"rgba(170,205,240,.55)";for(let i=0;i<110;i++){const v=nv?22:210,X=(rnd(i,1)*vw+t/1000*(nv?8:-30)+(nv?Math.sin(t/700+i)*6:0))%vw,Y=(rnd(1,i)*va+t/1000*v*(.7+rnd(i,i)*.6))%va;g.fillRect(cx+(X+vw)%vw,cy+Y,1,nv?1:6)}}
 // textos em resolução cheia
 g.setTransform(1,0,0,1,0,0);g.textAlign="center";const tm=12*r;g.lineJoin="round";
 for(const[n,X,Y,i]of nomes_){const px=(X*T-cx)*z,py=(Y*T-21-cy)*z;const pe=Math.hypot(X-x,Y-y)<6;g.font=`700 ${tm}px "Trebuchet MS",sans-serif`;
  if(n&&pe){g.strokeStyle="#2b1d33";g.lineWidth=3*r;g.strokeText(n,px,py);g.fillStyle=i?"#fff":"#ffe08a";g.fillText(n,px,py)}
  const b=i&&balao[i];if(b&&b.ate>t){const s=b.m.length>34?b.m.slice(0,33)+"…":b.m,bw=g.measureText(s).width+14*r;g.fillStyle="#fbeed0";g.fillRect(px-bw/2,py-tm*2.6,bw,tm*1.6);g.strokeStyle="#6b3f2e";g.lineWidth=2*r;g.strokeRect(px-bw/2,py-tm*2.6,bw,tm*1.6);g.fillStyle="#3b2433";g.fillText(s,px,py-tm*1.45)}}
 if(pesca?.mordeu){g.font=`900 ${44*r}px "Trebuchet MS",sans-serif`;g.strokeStyle="#2b1d33";g.lineWidth=8*r;g.fillStyle="#ffd428";const px=(x*T-cx)*z,py=(y*T-24-cy)*z+Math.sin(t/60)*3*r;g.strokeText("!",px,py);g.fillText("!",px,py)}
}
function planta(X,Y,c,d,t){const C=D.culturas[c],f=d/C[1],b=(x,y,w,a,q)=>{g.fillStyle=q;g.fillRect(X+x,Y+y,w,a)};
 if(f<.2){b(4,8,2,1,"#e8d4a0");b(9,10,2,1,"#e8d4a0");b(7,6,2,1,"#e8d4a0")}
 else if(f<.5){b(7,7,2,6,"#3c8438");b(4,6,4,2,"#6cc050");b(9,5,3,2,"#6cc050")}
 else{const s=f>=1?0:Math.round((1-f)*6);b(7,4+s,2,10-s,"#2f7030");for(const[x,y]of[[2,8],[9,7],[4,4],[8,3]])if(y+s<12){b(x,y+s,5,3,"#3c8c3c");b(x+1,y+s,3,1,"#74c858")}
  if(f>=1)g.drawImage(icone(c),X+2,Y-2+Math.round(Math.sin(t/350+X)*.6),12,12)}}
requestAnimationFrame(quadro);
</script></body></html>"""

PAGINA = PAGINA.replace("__DADOS__", json.dumps({
    "mapa": MAPA, "predios": PREDIOS, "solidos": sorted(SOLIDOS), "itens": ITENS, "culturas": CULTURAS, "peixes": PEIXES,
    "ferramentas": FERRAMENTAS, "niveis": NIVEIS, "melhorias": MELHORIAS, "receitas": RECEITAS, "lojas": LOJAS,
    "npcs": NPCS, "estacoes": ESTACOES, "dias": DIAS_ESTACAO, "vel": VEL, "maxon": MAX_ONLINE,
}, ensure_ascii=False)).encode()


# ---------------------------------------------------------------- autoteste
def teste():
    import tempfile
    global PASTA

    class Falso:                       # guarda o que iria para o navegador
        def __init__(self):
            self.transport = self

        def is_closing(self): return False
        def get_write_buffer_size(self): return 0
        def write(self, b): pass

    def recusa(fn, *a):
        try:
            fn(*a)
        except (Recusa, ValueError, KeyError):
            return
        raise AssertionError("deveria recusar")

    with tempfile.TemporaryDirectory() as pasta:
        PASTA = Path(pasta)
        a, b = Conexao(Falso()), Conexao(Falso())
        entra = {"t": "entrar", "nome": "Ana", "fazenda": "teste", "segredo": "a" * 30, "vis": [0, 1, 2]}
        recusa(a.receber, {**entra, "fazenda": "../x"})
        a.receber(entra)
        b.receber({**entra, "nome": "Beto", "segredo": "b" * 30})
        f = a.f
        assert f is b.f and len(f.on) == 2
        for n in NPCS.values():        # todo personagem consegue fazer seu caminho
            pts = [r[1:] for r in n["rota"]]
            assert all(p == q or caminho({}, p, q) for p, q in zip(pts, pts[1:])), n["n"]
        for t in list(RECEITAS) + [i for n in NPCS.values() for i in n["gosta"] + n["odeia"] + [n["premio"][0]]]:
            assert t in ITENS, t

        def agir(c, x, y, i):
            c.t_acao = 0
            c.receber({"t": "agir", "x": x, "y": y, "i": i})
        f.obj = {}
        f.clima = "sol"
        a.p["x"], a.p["y"] = 10.5, 10.5
        agir(a, 10, 11, "enxada"), agir(a, 10, 11, "s_nabo")
        assert f.solo["10,11"]["c"] == "nabo" and a.p["inv"]["s_nabo"] == 11 and a.p["en"] == 98
        f.novo_dia()
        assert f.solo["10,11"]["d"] == 0, "sem água não cresce"
        f.obj = {}
        for _ in range(4):
            f.solo["10,11"]["a"] = 1
            f.novo_dia()
        f.obj.pop("10,11", None)
        a.p["x"], a.p["y"] = 10.5, 10.5
        agir(a, 10, 11, "enxada")
        assert a.p["inv"]["nabo"] == 1 and f.solo["10,11"]["c"] is None
        # comércio: longe não vende, quantidade negativa e falta de dinheiro são recusadas
        recusa(a.receber, {"t": "vender", "i": "nabo", "q": 1})
        a.p["x"], a.p["y"] = 12.5, 8.5
        recusa(a.receber, {"t": "vender", "i": "nabo", "q": -5})
        a.receber({"t": "vender", "i": "nabo", "q": 1})
        assert a.p["ouro"] == 250 + ITENS["nabo"]["v"] and "nabo" not in a.p["inv"]
        a.p["x"], a.p["y"] = 43.5, 11.5
        recusa(a.receber, {"t": "comprar", "l": "loja", "i": "s_morango", "q": 99})
        recusa(a.receber, {"t": "comprar", "l": "loja", "i": "s_abobora", "q": 1})
        # movimento: teleporte e NaN não passam
        a.receber({"t": "mov", "x": 5.5, "y": 20.5, "d": 0})
        assert a.p["x"] == 43.5
        recusa(a.receber, {"t": "mov", "x": float("nan"), "y": 1, "d": 0})
        # irrigador, virada de estação e pesca
        f.obj, f.solo = {"10,10": {"k": "irrigador", "hp": 1}}, {"11,11": {"a": 0, "c": "nabo", "d": 1}}
        f.novo_dia()
        assert f.solo["11,11"]["a"] == 1
        f.dia = DIAS_ESTACAO - 1
        f.novo_dia()
        assert f.estacao == 1 and f.solo["11,11"]["c"] is None
        for f.dia in range(0, 56, DIAS_ESTACAO):
            for h in range(6, 26):
                f.minuto, a.pesca = h * 60, {"mordeu": 1}
                a.puxar()
        a.p["x"], a.p["y"], a.p["en"], a.pesca, a.folga = 36.5, 36.5, 100, None, 3
        agir(a, 37, 36, "vara")
        a.receber({"t": "mov", "x": 36.6, "y": 36.5, "d": 2})
        assert a.pesca, "um passinho não solta a linha"
        a.receber({"t": "mov", "x": 35.6, "y": 36.5, "d": 1})
        assert not a.pesca
        # amizade: um presente por dia; prêmio uma vez só
        n = f.npc["bene"]
        a.p.update(x=n["x"], y=n["y"], am={"bene": 290}, hoje={})
        a.p["inv"] = {"morango": 2}
        a.receber({"t": "presente", "n": "bene", "i": "morango"})
        assert a.p["am"]["bene"] == 370 and a.p["inv"]["pao"] == 6
        recusa(a.receber, {"t": "presente", "n": "bene", "i": "morango"})
        # dormir só vira o dia quando todos dormem; save volta igual
        a.p["x"], a.p["y"] = b.p["x"], b.p["y"] = INICIO
        d = f.dia
        a.receber({"t": "dormir", "on": 1})
        assert f.dia == d
        b.receber({"t": "dormir", "on": 1})
        assert f.dia == d + 1 and a.p["en"] == 100
        a.sair(), b.sair()
        assert not FAZENDAS
        a = Conexao(Falso())
        a.receber(entra)
        assert a.f.dia == d + 1 and a.p["am"]["bene"] == 370
    print("tudo certo")


if __name__ == "__main__":
    if "--teste" in sys.argv:
        teste()
    else:
        asyncio.run(principal())
