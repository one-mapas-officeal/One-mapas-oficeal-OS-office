#!/usr/bin/env python3
"""Valley das Fazendas: jogo de fazenda multiplayer no navegador (celular e PC).

Rodar:   python3 valley_das_fazendas.py        -> abra http://127.0.0.1:8080
Testar:  python3 valley_das_fazendas.py --teste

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
    "alface": ("Alface", 3, 15, 28, 8, [0, 1], 0, ["folha", "#8cd860", "#4c9a38"]),
    "couve_flor": ("Couve-flor", 11, 80, 185, 25, [0], 0, ["folha", "#f8f4e0", "#78b458"]),
    "feijao": ("Feijão", 9, 60, 42, 10, [0], 3, ["pimenta", "#7cb850", "#4c7c30"]),
    "tulipa": ("Tulipa", 6, 20, 42, 5, [0], 0, ["flor", "#f06888", "#b03860"]),
    "cafe_grao": ("Grão de café", 9, 180, 30, 4, [0, 1], 3, ["cacho", "#c04030", "#7c2018"]),
    "rabanete": ("Rabanete", 6, 40, 90, 16, [1], 0, ["raiz", "#e83868", "#a01c48"]),
    "mirtilo": ("Mirtilo", 12, 90, 95, 14, [1], 4, ["cacho", "#4c68d0", "#2c3c90"]),
    "abacaxi": ("Abacaxi", 13, 200, 280, 40, [1], 7, ["espiga", "#f0b030", "#b07018"]),
    "quiabo": ("Quiabo", 5, 35, 38, 10, [1], 3, ["pimenta", "#68a840", "#3c7028"]),
    "girassol": ("Girassol", 8, 60, 120, 12, [1, 2], 0, ["flor", "#ffc820", "#7c4818"]),
    "trigo": ("Trigo", 4, 10, 26, 0, [1, 2], 0, ["fibra", "#ecc858", "#b88c28"]),
    "repolho_roxo": ("Repolho-roxo", 9, 100, 260, 30, [1], 0, ["folha", "#a858a8", "#6c3078"]),
    "beterraba": ("Beterraba", 6, 25, 95, 14, [2], 0, ["raiz", "#a02850", "#681430"]),
    "mandioca": ("Mandioca", 10, 60, 170, 35, [2], 0, ["raiz", "#a87448", "#704828"]),
    "alcachofra": ("Alcachofra", 8, 40, 160, 18, [2], 0, ["folha", "#88a860", "#506c38"]),
    "brocolis": ("Brócolis", 8, 90, 75, 16, [2], 4, ["folha", "#4c9040", "#2c5c28"]),
    "maracuja": ("Maracujá", 9, 80, 80, 15, [2], 3, ["redondo", "#e8c030", "#a87c10"]),
    "melao_neve": ("Melão-de-neve", 7, 60, 125, 25, [3], 0, ["redondo", "#d0e8f8", "#88acd0"]),
    "rosa_gelo": ("Rosa-de-gelo", 9, 90, 190, 5, [3], 0, ["flor", "#80c8f8", "#4878c0"]),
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
    "sardinha": ("Sardinha", 30, 8, [0, 2, 3], 6, 19, 24, ["peixe", "#a0b0d8", "#5868a0"]),
    "pacu": ("Pacu", 55, 12, [0, 1], 6, 26, 22, ["peixe", "#9c9484", "#5c5448"]),
    "piranha": ("Piranha", 75, 10, [1], 10, 22, 18, ["peixe", "#d85040", "#50545c"]),
    "matrinxa": ("Matrinxã", 80, 15, [0, 2], 6, 14, 14, ["peixe", "#d8c878", "#c06838"]),
    "enguia": ("Enguia", 100, 18, [0, 2], 16, 26, 12, ["peixe", "#58685c", "#303c34"]),
    "carpa": ("Carpa", 35, 9, [0, 1, 2], 6, 26, 26, ["peixe", "#d89848", "#98602c"]),
    "bagre": ("Bagre", 90, 18, [0, 1, 2], 18, 26, 14, ["peixe", "#706858", "#403c34"]),
    "salmao": ("Salmão", 105, 20, [2], 6, 19, 14, ["peixe", "#f09080", "#b85850"]),
    "baiacu": ("Baiacu", 180, 0, [1], 12, 16, 7, ["peixe", "#e8d868", "#987c28"]),
    "polvo": ("Polvo", 190, 25, [1], 6, 13, 6, ["polvo", "#c860a0", "#883870"]),
    "lula": ("Lula", 95, 14, [3], 18, 26, 14, ["polvo", "#e8a8b8", "#a86078"]),
    "esturjao": ("Esturjão", 210, 24, [1, 3], 6, 19, 6, ["peixe", "#6c7c94", "#3c485c"]),
    "peixe_lua": ("Peixe-lua", 700, 40, [3], 22, 26, 1, ["peixe", "#e8ecff", "#7880c0"]),
    "pirarucu": ("Pirarucu Ancião", 900, 60, [0, 1, 2, 3], 20, 26, 1, ["peixe", "#d04838", "#405048"]),
}
FERRAMENTAS = {
    "enxada": ("Enxada", "Prepara a terra da fazenda para plantar."),
    "regador": ("Regador", "Rega a terra. Planta sem água não cresce."),
    "machado": ("Machado", "Corta árvores e mato."),
    "picareta": ("Picareta", "Quebra pedras e minérios. Também recolhe irrigadores."),
    "vara": ("Vara de pesca", "Use virado para a água e puxe quando aparecer o !"),
    "espada": ("Espada", "Ataca os monstros da caverna. Não gasta energia."),
}
NIVEIS = ["Comum", "Cobre", "Ferro", "Ouro", "Irídio"]
GOLPE = [12, 22, 38, 60, 95]   # dano da espada em cada nível
MELHORIAS = [("cobre", 10, 500), ("ferro", 10, 2000), ("ouro_min", 10, 5000), ("iridio", 10, 12000)]
# id: nome, venda, energia, descrição, desenho
OUTROS = {
    "madeira": ("Madeira", 3, 0, "Cortando árvores.", ["madeira", "#b07840", "#7a4c24"]),
    "pedra": ("Pedra", 3, 0, "Quebrando pedras.", ["pedra", "#a8a8b0", "#70707c"]),
    "iridio": ("Minério de irídio", 150, 0, "No fundo da caverna, do andar 75 em diante.", ["pedra", "#9858d8", "#5c2c98"]),
    "barra_cobre": ("Barra de cobre", 90, 0, "Feita na fornalha.", ["barra", "#e08848", "#984818"]),
    "barra_ferro": ("Barra de ferro", 180, 0, "Feita na fornalha.", ["barra", "#d4d8e4", "#7c8498"]),
    "barra_ouro": ("Barra de ouro", 400, 0, "Feita na fornalha.", ["barra", "#ffd848", "#c08c10"]),
    "barra_iridio": ("Barra de irídio", 1100, 0, "Feita na fornalha.", ["barra", "#a868e8", "#5c2c98"]),
    "geodo": ("Geodo", 30, 0, "Sai das pedras da caverna. Abra na Ferraria por 25 moedas.", ["pedra", "#a07858", "#684830"]),
    "gosma": ("Gosma", 6, 0, "Deixada por gosmas.", ["batata", "#70d060", "#389038"]),
    "asa": ("Asa de morcego", 18, 0, "Deixada por morcegos.", ["folha", "#58486c", "#342848"]),
    "carapaca": ("Carapaça", 14, 0, "Deixada por besouros e caranguejos.", ["concha", "#506c80", "#2c4050"]),
    "essencia": ("Essência sombria", 50, 0, "Deixada por espectros, sombras e múmias.", ["gema", "#483868", "#201838"]),
    "bomba": ("Bomba", 30, 0, "Use na caverna: quebra as pedras e fere os monstros em volta.", ["bomba", "#404050", "#20202c"]),
    "feno": ("Feno", 5, 0, "Comida dos animais. Vendido no rancho.", ["saco", "#ecd070", "#a88028"]),
    "fibra": ("Fibra", 2, 0, "Cortando mato.", ["fibra", "#7cc044", "#4a8a28"]),
    "carvao": ("Carvão", 15, 0, "Às vezes sai das pedras da mina. A ferraria vende.", ["pedra", "#484850", "#24242c"]),
    "cobre": ("Minério de cobre", 12, 0, "Na mina.", ["pedra", "#d8783c", "#984818"]),
    "ferro": ("Minério de ferro", 25, 0, "Na mina.", ["pedra", "#c8ccd8", "#7c8498"]),
    "ouro_min": ("Minério de ouro", 60, 0, "Na mina, mais raro.", ["pedra", "#ffd040", "#c08c10"]),
    "flor_ipe": ("Flor de ipê", 30, 5, "No chão da floresta, na primavera e no inverno.", ["flor", "#ffd428", "#d09000"]),
    "amora": ("Amora", 20, 10, "Na floresta, no verão.", ["cacho", "#5a3080", "#341850"]),
    "cogumelo": ("Cogumelo", 40, 12, "Na floresta, no outono.", ["cogumelo", "#d06040", "#8c3420"]),
    "pinhao": ("Pinhão", 18, 8, "Às vezes cai ao cortar árvores.", ["batata", "#a85c30", "#6c3418"]),
    "concha": ("Concha", 35, 0, "Na areia em volta do lago.", ["concha", "#f8c8b8", "#d08878"]),
    "alho_bravo": ("Alho-bravo", 22, 8, "Na floresta, na primavera.", ["raiz", "#d0e8b0", "#80a860"]),
    "dente_leao": ("Dente-de-leão", 25, 8, "Na floresta, na primavera.", ["flor", "#ffe858", "#c0a020"]),
    "framboesa": ("Framboesa", 25, 10, "Na floresta, no verão.", ["cacho", "#e84878", "#a02048"]),
    "samambaia": ("Samambaia", 45, 10, "Na floresta, no verão.", ["fibra", "#60b058", "#307038"]),
    "castanha": ("Castanha", 38, 14, "Na floresta, no outono.", ["batata", "#8c5430", "#583018"]),
    "jaca_mini": ("Fruta-do-mato", 42, 16, "Na floresta, no outono.", ["redondo", "#d8b048", "#98701c"]),
    "raiz_neve": ("Raiz-de-neve", 50, 15, "Na floresta, no inverno.", ["raiz", "#d8e0f0", "#8c98b8"]),
    "azevinho": ("Azevinho", 60, 0, "Na floresta, no inverno.", ["cacho", "#e03838", "#881c1c"]),
    "coral": ("Coral", 70, 0, "Na areia em volta do lago.", ["fibra", "#f87898", "#c04468"]),
    "ovo": ("Ovo", 45, 12, "Da galinha.", ["ovo", "#fff4e0", "#d8bc94"]),
    "ovo_pata": ("Ovo de pata", 85, 18, "Da pata.", ["ovo", "#d8ecd8", "#98b8a0"]),
    "leite": ("Leite", 110, 25, "Da vaca.", ["vidro", "#fffdf4", "#d8d4c8"]),
    "leite_cabra": ("Leite de cabra", 190, 30, "Da cabra.", ["vidro", "#f8ecd0", "#d0bc90"]),
    "la": ("Lã", 280, 0, "Da ovelha.", ["ovo", "#f4f0f8", "#b8b0c8"]),
    "trufa": ("Trufa", 520, 10, "Da porquinha.", ["batata", "#5c4030", "#342018"]),
    "pelo": ("Pelo macio", 380, 0, "Do coelho.", ["ovo", "#f8d8c8", "#c89c88"]),
    "maionese": ("Maionese", 190, 20, "Feita na batedeira com ovos.", ["vidro", "#fff0b0", "#d8b860"]),
    "queijo": ("Queijo", 280, 45, "Feito na queijeira.", ["fatia2", "#ffd048", "#d09820"]),
    "queijo_cabra": ("Queijo de cabra", 460, 50, "Feito na queijeira.", ["fatia2", "#fff0c8", "#d0b880"]),
    "tecido": ("Tecido", 600, 0, "Feito no tear.", ["saco", "#8878d0", "#e8d8ff"]),
    "oleo_trufa": ("Óleo de trufa", 1150, 15, "Feito na batedeira.", ["vidro", "#c8a040", "#806018"]),
    "mel": ("Mel", 160, 25, "Das colmeias, a cada 3 dias.", ["vidro", "#f8a820", "#b86c08"]),
    "farinha": ("Farinha", 45, 0, "Trigo batido na batedeira.", ["saco", "#fff8e8", "#e0c890"]),
    "pao": ("Pão de queijo", 15, 25, "Vendido na padaria.", ["batata", "#f4c468", "#c88c34"]),
    "cafe": ("Café", 25, 45, "Vendido na padaria.", ["xicara", "#ffffff", "#6c4020"]),
    "irrigador": ("Irrigador", 80, 0, "Rega os 8 quadrados em volta toda manhã.", ["irrigador", "#90b8d0", "#4c7890"]),
    "sopa": ("Sopa de legumes", 140, 60, "Quentinha.", ["prato", "#f0a840", "#e06030"]),
    "peixe_assado": ("Peixe assado", 85, 45, "Feito na brasa.", ["prato", "#c88848", "#885020"]),
    "milho_assado": ("Milho assado", 85, 40, "Com manteiga.", ["prato", "#f8d040", "#c89820"]),
    "geleia": ("Geleia de amora", 90, 40, "Doce e azedinha.", ["vidro", "#7a3088", "#4c1858"]),
    "moqueca": ("Moqueca", 210, 90, "O prato favorito do vale.", ["prato", "#f07030", "#50a040"]),
    "omelete": ("Omelete", 150, 50, "Café da manhã de campeão.", ["prato", "#ffe070", "#d09830"]),
    "salada": ("Salada da horta", 160, 55, "Verdinha.", ["prato", "#70c050", "#e04838"]),
    "bolo": ("Bolo de morango", 420, 90, "Para dividir. Ou não.", ["prato", "#f8b8c8", "#e83850"]),
    "pizza": ("Pizza", 480, 110, "Queijo, tomate e massa.", ["prato", "#f8c850", "#d84028"]),
    "ensopado": ("Ensopado de cogumelo", 190, 70, "Bom para levar à caverna.", ["prato", "#b08058", "#684028"]),
    "sushi": ("Sushi", 230, 65, "Peixe fresco enrolado.", ["prato", "#f8f8f0", "#f07860"]),
    "feijoada": ("Feijoada", 260, 120, "Enche a energia de verdade.", ["prato", "#4c2c20", "#201410"]),
    "vitamina": ("Vitamina", 330, 80, "Leite batido com fruta.", ["vidro", "#f0a8c0", "#c06888"]),
    "torta": ("Torta de abóbora", 400, 100, "Receita de festa.", ["prato", "#f09030", "#a85818"]),
}
# minerais da caverna: nome, venda, primeiro andar, cor, cor2, também existe como pedra na parede?
MINERAIS = {
    "quartzo": ("Quartzo", 30, 1, "#e8f0f8", "#a0b0c8", 1), "topazio": ("Topázio", 90, 5, "#f8b830", "#b87808", 1),
    "ametista": ("Ametista", 120, 5, "#b868f0", "#7030b0", 1),
    "agua_marinha": ("Água-marinha", 190, 25, "#58d8d8", "#2890a0", 1), "jade": ("Jade", 210, 30, "#60c078", "#308048", 1),
    "rubi": ("Rubi", 280, 50, "#e83048", "#981028", 1), "esmeralda": ("Esmeralda", 280, 50, "#30c860", "#108038", 1),
    "diamante": ("Diamante", 780, 60, "#c8f4ff", "#70b8e0", 1),
    "opala": ("Opala", 160, 0, "#f0d8f0", "#a890c8", 0), "malaquita": ("Malaquita", 110, 0, "#38a878", "#186848", 0),
    "obsidiana": ("Obsidiana", 220, 0, "#383048", "#181020", 0), "pirita": ("Pirita", 130, 0, "#d8c058", "#988028", 0),
    "granito": ("Granito", 80, 0, "#a89c98", "#6c605c", 0), "marmore": ("Mármore", 120, 0, "#f0ece8", "#b8b0a8", 0),
    "turmalina": ("Turmalina", 240, 0, "#f078a8", "#40a868", 0), "pedra_estrela": ("Pedra-estrela", 550, 0, "#5868e0", "#f8e878", 0),
}
# nome, venda, desenho. Aparecem em geodos e, às vezes, ao cavar a terra da fazenda.
ARTEFATOS = {
    "vaso": ("Vaso antigo", 90, ["vidro", "#c87848", "#804020"]), "moeda": ("Moeda antiga", 120, ["gema", "#e8c048", "#987818"]),
    "osso": ("Osso pré-histórico", 140, ["osso", "#f4ecd8", "#b8a888"]), "ponta": ("Ponta de flecha", 60, ["gema", "#988878", "#605448"]),
    "ammonite": ("Fóssil espiral", 180, ["concha", "#c8b090", "#806848"]), "flauta": ("Flauta de osso", 150, ["osso", "#d8c8a0", "#907c58"]),
    "boneco": ("Boneco de barro", 170, ["cogumelo", "#c08858", "#805030"]), "chave_ant": ("Chave enferrujada", 80, ["picareta", "#a86838", "#684020"]),
    "ovo_dino": ("Ovo gigante fóssil", 450, ["ovo", "#a8c890", "#688858"]), "coroa": ("Coroa perdida", 1500, ["fatia2", "#ffd840", "#c03050"]),
}
# muda: nome da fruta, preço da muda, venda, energia, estações, desenho
FRUTIFERAS = {
    "cereja": ("Cereja", 1200, 85, 14, [0], ["redondo", "#d02040", "#801028"]),
    "jabuticaba": ("Jabuticaba", 1000, 70, 12, [0], ["cacho", "#38204c", "#180c24"]),
    "manga": ("Manga", 1800, 130, 25, [1], ["redondo", "#f8a030", "#d05030"]),
    "laranja": ("Laranja", 1500, 105, 18, [1], ["redondo", "#f89028", "#c06010"]),
    "caju": ("Caju", 1600, 125, 20, [2], ["pimenta", "#f07830", "#b04018"]),
    "maca": ("Maçã", 1500, 110, 18, [2], ["redondo", "#e04038", "#982020"]),
}
DIAS_ARVORE = 10
# nome, preço, produto, descrição do desenho: [cor, cor2, tamanho]
ANIMAIS = {
    "galinha": ("Galinha", 400, "ovo", ["#fff8ec", "#e04038", 0]), "pata": ("Pata", 700, "ovo_pata", ["#e8d8b8", "#f0a030", 0]),
    "coelho": ("Coelho", 2500, "pelo", ["#d8b8a0", "#f8d8c8", 0]), "vaca": ("Vaca", 1500, "leite", ["#f8f4ec", "#584038", 1]),
    "cabra": ("Cabra", 2200, "leite_cabra", ["#d8d0c0", "#a89880", 1]), "ovelha": ("Ovelha", 3500, "la", ["#f8f4f8", "#584858", 1]),
    "porca": ("Porquinha", 6000, "trufa", ["#f0a8a8", "#d07880", 1]),
}
MAX_ANIMAIS = 16
FRUTAS = ["morango", "melancia", "uva", "mirtilo", "abacaxi", "maracuja", "melao_neve", "amora", "framboesa", *FRUTIFERAS]
FLORES = ["tulipa", "girassol", "rosa_gelo"]
LEGUMES = [c for c in CULTURAS if c not in FRUTAS + FLORES + ["trigo", "cafe_grao"]]
# máquina: nome, o que faz, desenho, {entra: (quantidade, carvão, sai, minutos)}; entra "" = trabalha sozinha
DIA_MIN = DIA_FIM - DIA_INI
MAQUINAS = {
    "fornalha": ("Fornalha", "Derrete minério em barras. Usa 1 carvão.", ["maq", "#88808c", "#f08030"],
                 {"cobre": (5, 1, "barra_cobre", 60), "ferro": (5, 1, "barra_ferro", 120),
                  "ouro_min": (5, 1, "barra_ouro", 300), "iridio": (5, 1, "barra_iridio", 480)}),
    "conserveira": ("Conserveira", "Fruta vira geleia, legume vira conserva.", ["vidro", "#a8d0b0", "#589068"],
                    {**{f: (1, 0, "gel_" + f, 2 * DIA_MIN) for f in FRUTAS}, **{l: (1, 0, "con_" + l, 2 * DIA_MIN) for l in LEGUMES}}),
    "barril": ("Barril de suco", "Fruta vira suco especial. Grão de café vira café.", ["barril", "#a87040", "#6c4020"],
               {**{f: (1, 0, "suc_" + f, 4 * DIA_MIN) for f in FRUTAS}, "cafe_grao": (5, 0, "cafe", 120)}),
    "queijeira": ("Queijeira", "Leite vira queijo.", ["maq", "#c89858", "#ffd048"],
                  {"leite": (1, 0, "queijo", 200), "leite_cabra": (1, 0, "queijo_cabra", 200)}),
    "batedeira": ("Batedeira", "Ovo vira maionese, trigo vira farinha, trufa vira óleo.", ["maq", "#90b0c8", "#fff0b0"],
                  {"ovo": (1, 0, "maionese", 180), "ovo_pata": (1, 0, "maionese", 120), "trigo": (1, 0, "farinha", 60),
                   "trufa": (1, 0, "oleo_trufa", 360)}),
    "tear": ("Tear", "Lã e pelo viram tecido.", ["maq", "#b08050", "#8878d0"],
             {"la": (1, 0, "tecido", 240), "pelo": (1, 0, "tecido", 200)}),
    "colmeia": ("Colmeia", "Dá mel sozinha a cada 3 dias.", ["barril", "#f0b840", "#a87018"], {"": (0, 0, "mel", 3 * DIA_MIN)}),
}
# o que sai: ingredientes
RECEITAS = {
    "irrigador": {"cobre": 4, "ferro": 2, "pedra": 10},
    "bomba": {"carvao": 2, "ferro": 1},
    "fornalha": {"pedra": 25, "cobre": 10},
    "conserveira": {"madeira": 40, "pedra": 20, "carvao": 4},
    "barril": {"madeira": 30, "barra_cobre": 1, "barra_ferro": 1},
    "queijeira": {"madeira": 30, "pedra": 20, "barra_cobre": 1},
    "batedeira": {"madeira": 15, "pedra": 15, "barra_cobre": 1},
    "tear": {"madeira": 50, "fibra": 30, "barra_ferro": 1},
    "colmeia": {"madeira": 40, "carvao": 4, "barra_ferro": 1},
    "sopa": {"nabo": 1, "batata": 1},
    "peixe_assado": {"lambari": 2, "madeira": 2},
    "milho_assado": {"milho": 1, "madeira": 2},
    "geleia": {"amora": 3},
    "omelete": {"ovo": 2, "tomate": 1},
    "salada": {"alface": 2, "tomate": 1},
    "ensopado": {"cogumelo": 2, "batata": 1},
    "sushi": {"sardinha": 1, "alface": 1, "trigo": 1},
    "moqueca": {"tilapia": 1, "tomate": 1, "pimenta": 1},
    "feijoada": {"feijao": 3, "alho": 1, "couve": 1},
    "vitamina": {"leite": 1, "morango": 1},
    "bolo": {"farinha": 1, "ovo": 1, "morango": 2},
    "pizza": {"farinha": 1, "tomate": 1, "queijo": 1},
    "torta": {"abobora": 1, "pinhao": 2},
}
COLETA = [["flor_ipe", "alho_bravo", "dente_leao"], ["amora", "framboesa", "samambaia"],
          ["cogumelo", "castanha", "jaca_mini"], ["flor_ipe", "raiz_neve", "azevinho"]]

# ---- caverna profunda
ANDARES = 100
BIOMAS = [(1, "Galerias de terra"), (25, "Salões de gelo"), (50, "Fornalhas de lava"), (75, "Abismo de cristal")]
# nome, vida, dano, velocidade, andar inicial, andar final, [(item, chance)], [desenho, cor, cor2]
MONSTROS = {
    "gosma_verde": ("Gosma verde", 24, 6, 1.3, 1, 30, [("gosma", .8)], ["gosma", "#68d058", "#309030"]),
    "besouro": ("Besouro cascudo", 34, 7, 1.0, 1, 40, [("carapaca", .7)], ["besouro", "#48688c", "#283c58"]),
    "morcego": ("Morcego", 26, 8, 2.4, 8, 45, [("asa", .7)], ["morcego", "#6c5888", "#403058"]),
    "caranguejo": ("Caranguejo de pedra", 60, 10, 1.1, 15, 60, [("carapaca", .8), ("cobre", .5)], ["besouro", "#a07860", "#685040"]),
    "gosma_azul": ("Gosma gelada", 65, 11, 1.4, 25, 55, [("gosma", .9), ("agua_marinha", .04)], ["gosma", "#60b8f0", "#2870b0"]),
    "espectro": ("Espectro", 80, 13, 1.7, 30, 74, [("essencia", .5)], ["fantasma", "#d8e8ff", "#90a8d8"]),
    "gosma_vermelha": ("Gosma de lava", 110, 16, 1.6, 50, 85, [("gosma", .9), ("rubi", .04)], ["gosma", "#f06038", "#a02818"]),
    "golem": ("Golem de pedra", 170, 20, .9, 50, 100, [("pedra", 1), ("geodo", .4), ("ouro_min", .4)], ["golem", "#988c88", "#605450"]),
    "sombra": ("Sombra", 130, 18, 1.9, 55, 90, [("essencia", .8)], ["fantasma", "#403058", "#201430"]),
    "mumia": ("Múmia", 240, 22, 1.1, 75, 100, [("essencia", .9), ("moeda", .1)], ["golem", "#e8dcc0", "#a89470"]),
    "serpente": ("Serpente alada", 180, 24, 2.7, 75, 100, [("iridio", .5), ("bomba", .2)], ["morcego", "#38b080", "#186048"]),
    "gosma_roxa": ("Gosma do abismo", 210, 21, 1.7, 75, 100, [("gosma", 1), ("iridio", .5)], ["gosma", "#a858e0", "#602890"]),
}
BAUS = {10: ("bomba", 5), 20: ("topazio", 3), 30: ("barra_ferro", 4), 40: ("agua_marinha", 3), 50: ("feijoada", 5),
        60: ("diamante", 1), 70: ("barra_ouro", 4), 80: ("iridio", 12), 90: ("diamante", 4), 100: ("coroa", 1)}

ITENS = {}


def item(i, nome, venda, energia, cat, desc, desenho):
    ITENS[i] = {"n": nome, "v": venda, "e": energia, "c": cat, "d": desc, "f": desenho}


def nas_estacoes(l):
    return " e ".join(ESTACOES[e] for e in l)


for _i, (_n, _d) in FERRAMENTAS.items():
    item(_i, _n, 0, 0, "Ferramenta", _d, [_i, "#c8ccd4", "#8a5a30"])
for _i, c in CULTURAS.items():
    item("s_" + _i, "Semente de " + c[0].lower(), c[2] // 3, 0, "Semente", f"Cresce em {c[1]} dias. {nas_estacoes(c[5])}.",
         ["saco", "#e8d4a0", c[7][1]])
    item(_i, c[0], c[3], c[4], "Colheita", "Plantado na fazenda.", c[7])
for _i, a in FRUTIFERAS.items():
    item("m_" + _i, "Muda de " + a[0].lower(), a[1] // 3, 0, "Semente",
         f"Cresce em {DIAS_ARVORE} dias sem precisar de água. Dá fruta todo dia: {nas_estacoes(a[4])}.", ["muda", "#5cb84c", a[5][1]])
    item(_i, a[0], a[2], a[3], "Colheita", "Fruta de árvore.", a[5])
for _i, c in PEIXES.items():
    item(_i, c[0], c[1], c[2], "Peixe", "Pescado no lago.", c[7])
for _i, (_n, _v, _e, _d, _f) in OUTROS.items():
    item(_i, _n, _v, _e, "Feito" if _i in RECEITAS else "Comida" if _e else "Material", _d, _f)
for _i, c in MINERAIS.items():
    item(_i, c[0], c[1], 0, "Mineral", f"Na caverna, do andar {c[2]} em diante." if c[5] else "Dentro de geodos.", ["gema", c[3], c[4]])
for _i, (_n, _v, _f) in ARTEFATOS.items():
    item(_i, _n, _v, 0, "Artefato", "Em geodos ou cavando a terra da fazenda.", _f)
for _i, c in MAQUINAS.items():
    item(_i, c[0], 60, 0, "Máquina", c[1], c[2])
for _i in FRUTAS:
    _b = ITENS[_i]
    _n = _b["n"].lower()
    item("gel_" + _i, "Geleia de " + _n, _b["v"] * 2 + 40, _b["e"] * 2, "Artesanal", "Feita na conserveira.", ["vidro", *_b["f"][1:]])
    item("suc_" + _i, "Suco de " + _n, _b["v"] * 3, _b["e"] * 2, "Artesanal", "Feito no barril.", ["copo", *_b["f"][1:]])
for _i in LEGUMES:
    _b = ITENS[_i]
    item("con_" + _i, "Conserva de " + _b["n"].lower(), _b["v"] * 2 + 40, _b["e"] * 2, "Artesanal", "Feita na conserveira.",
         ["vidro", *_b["f"][1:]])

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
    "cida": {"n": "Cida do Rancho", "o": "Criadora de animais", "vis": ["#d8a078", "#a04c28", "#e0a850", "#486088", "#c89848"],
             "gosta": ["leite", "girassol", "queijo"], "odeia": ["carapaca", "peixe_assado"], "premio": ["feno", 15],
             "rota": [(6, 38, 27), (18, 49, 17), (21, 34, 21)],
             "falas": ["Bicho bem alimentado dá produto toda manhã. Compre feno comigo!", "Galinha é o melhor começo. Vaca é o melhor amor.", "Faça carinho neles. Eles sabem quem gosta deles."],
             "amigo": ["A primeira vaca que eu tive se chamava Estrela.", "Seus animais andam felizes. Dá pra ver de longe."]},
    "raul": {"n": "Raul Lanterna", "o": "Explorador da caverna", "vis": ["#c98a5e", "#484048", "#506070", "#38302c", "#f0c040"],
             "gosta": ["bomba", "diamante", "ensopado"], "odeia": ["tulipa", "alface"], "premio": ["bomba", 5],
             "rota": [(7, 59, 31), (18, 53, 16), (22, 64, 21)],
             "falas": ["A caverna tem cem andares. Eu parei no setenta e dois.", "Leve comida. Lá embaixo ela também cura.", "Quebre pedras até achar a escada. Ou use uma bomba."],
             "amigo": ["Do setenta e cinco pra baixo tem irídio. E coisas com dentes.", "Dizem que há uma coroa no fundo. Se achar, me mostre?"]},
    "helena": {"n": "Dra. Helena", "o": "Médica", "vis": ["#f0c8a0", "#403038", "#f4f8f8", "#4878a0", ""],
             "gosta": ["cafe", "mel", "salada"], "odeia": ["bomba", "gosma"], "premio": ["ensopado", 3],
             "rota": [(7, 59, 21), (12, 55, 14), (17, 49, 13), (21, 59, 21)],
             "falas": ["Desmaiar de sono não é descanso. Durma antes das duas!", "Está comendo direito? Verdura também é comida.", "Monstro não cobra consulta. Eu também não."],
             "amigo": ["Eu queria ser astronauta. Acabei remendando fazendeiro.", "Você me lembra por que escolhi este vale."]},
    "otto": {"n": "Seu Otto", "o": "Colecionador", "vis": ["#e8b890", "#d8d8dc", "#705848", "#403830", "#403830"],
             "gosta": ["ammonite", "moeda", "opala"], "odeia": ["pao", "feno"], "premio": ["geodo", 6],
             "rota": [(8, 54, 17), (16, 45, 12), (20, 65, 21)],
             "falas": ["Cada geodo é uma carta que a terra escreveu.", "Achou algo antigo cavando? Não jogue fora!", "Tenho catorze vasos quebrados. Todos importantes."],
             "amigo": ["Este vale já foi fundo de mar. Os fósseis não mentem.", "Um dia quero abrir um museu. Você corta a fita."]},
    "maya": {"n": "Maya", "o": "Astrônoma", "vis": ["#7a4c34", "#201828", "#4c4088", "#282840", ""],
             "gosta": ["pedra_estrela", "peixe_lua", "cafe"], "odeia": ["milho_assado", "fibra"], "premio": ["quartzo", 5],
             "rota": [(10, 41, 21), (16, 31, 20), (20, 36, 29)],
             "falas": ["Hoje o céu vai estar limpo. Ou não. Nuvem não me obedece.", "De dia eu durmo. Ou finjo que durmo.", "No inverno, peixe-lua sobe para ver as estrelas."],
             "amigo": ["Batizei uma estrela com o nome do vale.", "Você brilha mais que Sirius. Cientificamente falando."]},
    "davi": {"n": "Davi", "o": "Jogador de futebol", "vis": ["#a06a48", "#281c18", "#38a058", "#f0f0f0", ""],
             "gosta": ["vitamina", "omelete", "laranja"], "odeia": ["essencia", "cogumelo"], "premio": ["omelete", 3],
             "rota": [(7, 31, 26), (13, 49, 16), (18, 56, 13), (21, 42, 21)],
             "falas": ["Já corri o vale três vezes hoje!", "Topa uma aposta de corrida até o lago?", "Energia é tudo. Come bem que você rende."],
             "amigo": ["Vou ser profissional. Você vai ter ingresso de graça.", "Obrigado por acreditar em mim, de verdade."]},
    "iris": {"n": "Íris", "o": "Florista", "vis": ["#f6d6b8", "#b858a0", "#80c870", "#c87898", ""],
             "gosta": ["rosa_gelo", "tulipa", "mel"], "odeia": ["pedra", "carapaca"], "premio": ["s_tulipa", 8],
             "rota": [(8, 47, 12), (15, 51, 18), (21, 43, 21)],
             "falas": ["Tulipa na primavera, girassol no verão. Simples assim.", "Abelha feliz, flor feliz, mel feliz.", "Flor não serve pra nada. Por isso é tão boa."],
             "amigo": ["Deixei uma flor na sua porta. O vento deve ter levado.", "Você tem cheiro de terra molhada. É elogio!"]},
    "barto": {"n": "Capitão Barto", "o": "Marinheiro aposentado", "vis": ["#c98a5e", "#f0f0f0", "#304878", "#e8e0d0", "#f0f0f0"],
             "gosta": ["polvo", "sushi", "coral"], "odeia": ["leite", "trigo"], "premio": ["sardinha", 5],
             "rota": [(6, 36, 34), (14, 37, 28), (19, 50, 15)],
             "falas": ["Este lago é pequeno, mas já me deu cada susto...", "No verão, de manhã, aparece polvo. Juro pela barba.", "Navio tinha um. Agora tenho um banquinho."],
             "amigo": ["A maior onda que peguei foi de saudade.", "Se eu voltasse ao mar, levava você na tripulação."]},
    "tomas": {"n": "Tomás", "o": "Menino curioso", "vis": ["#e8b890", "#c87830", "#e04848", "#4870b0", "#4870b0"],
             "gosta": ["geleia", "quartzo", "bolo"], "odeia": ["alho", "quiabo"], "premio": ["framboesa", 8],
             "rota": [(8, 53, 13), (14, 32, 13), (17, 55, 17), (20, 58, 21)],
             "falas": ["É verdade que tem monstro na caverna? De quantos dentes?", "Achei uma pedra que parece um sapo. Ou um sapo que parece pedra.", "Quando eu crescer vou ter cem galinhas!"],
             "amigo": ["Você é meu adulto preferido. Não conta pra tia Nina.", "Fiz um mapa do tesouro. O tesouro é o seu quintal."]},
    "lurdes": {"n": "Vó Lurdes", "o": "Contadora de histórias", "vis": ["#8a5a3c", "#f0f0f4", "#a05878", "#584060", ""],
             "gosta": ["cereja", "tecido", "torta"], "odeia": ["bomba", "piranha"], "premio": ["torta", 1],
             "rota": [(8, 62, 21), (13, 55, 15), (18, 63, 21)],
             "falas": ["Senta aqui que eu conto do dia em que o lago congelou.", "No meu tempo a caverna tinha só vinte andares!", "Quem planta árvore, planta sombra pra neto."],
             "amigo": ["Você já é da família. Pega mais um pedaço.", "A coroa perdida? Era da minha tataravó. Fica com ela."]},
}
LOJAS = {
    "loja": {"m_" + i: a[1] for i, a in FRUTIFERAS.items()},
    "rancho": {"feno": 12},
    # o que cada lugar vende, com preço de compra (sementes entram pela estação)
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
    ["rancho", "Rancho da Cida", 36, 23, 6, 4, "#a05838"],
    ["moradia", "Casa de moradores", 34, 17, 5, 4, "#4c9088"],
    ["moradia", "Casa de moradores", 64, 17, 5, 4, "#b87840"],
    ["mina", "Caverna profunda", 59, 40, 3, 2, ""],
]
INICIO = (8.5, 8.6)
BOCA = (60.5, 42.5)              # em frente à caverna profunda
PASTO = (17, 3, 29, 7)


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
              (48, 13, 56, 17), (33, 21, 68, 21), (33, 27, 42, 27), (35, 30, 36, 32), (11, 30, 12, 34)]:
        ret(*r, ",")
    ret(*PASTO, "g")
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
RESERVADO = {(x, y) for n in NPCS.values() for _, x, y in n["rota"]} | {(int(BOCA[0]) + d, int(BOCA[1])) for d in (-1, 0, 1)}
# objeto: vida, ferramenta, item que dá, quantidade
OBJETOS = {"arvore": (6, "machado", "madeira", 6), "mato": (1, "machado", "fibra", 2),
           "pedra": (3, "picareta", "pedra", 3), "cobre": (4, "picareta", "cobre", 2),
           "ferro": (7, "picareta", "ferro", 2), "ouro_min": (11, "picareta", "ouro_min", 2),
           "iridio": (18, "picareta", "iridio", 2), "geodo": (5, "picareta", "geodo", 1),
           "irrigador": (1, "picareta", "irrigador", 1)}
OBJETOS |= {i: (6, "picareta", i, 1) for i, c in MINERAIS.items() if c[5]}
OBJETOS |= {i: (1, "picareta", i, 1) for i in MAQUINAS}
SOLIDOS = set(OBJETOS) - {"mato"} | {"frutifera", "escada", "saida", "bau"}
ZONAS = {"floresta": (3, 30, 21, 50, "."), "fazenda": (3, 9, 28, 26, "f"), "mina": (54, 34, 66, 49, "c"),
         "praia": (22, 31, 50, 49, "s"), "vale": (22, 3, 69, 27, ".")}


def chave(x, y):
    return f"{x},{y}"


def bloqueado(obj, x, y, mapa=MAPA):
    return (not (0 <= x < len(mapa[0]) and 0 <= y < len(mapa)) or mapa[y][x] in "#~" or (mapa is MAPA and (x, y) in FIXO)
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


# ---------------------------------------------------------------- caverna profunda
class Andar:
    """Um andar sorteado na hora. Existe enquanto houver alguém nele."""
    prox = 0

    def __init__(self, n):
        self.n, self.obj, self.mon, self.mudou = n, {}, {}, set()
        larg, alt = 30, 24
        g = [["#"] * larg for _ in range(alt)]
        x, y = larg // 2, alt // 2
        self.ini = (x + .5, y + .5)
        chao = {(x + a, y + b) for a in (-1, 0, 1) for b in (-1, 0, 1)}
        while len(chao) < 270:                       # passeio sorteado: o chão fica sempre ligado
            dx, dy = random.choice(((1, 0), (-1, 0), (0, 1), (0, -1)))
            x, y = max(2, min(larg - 3, x + dx)), max(2, min(alt - 3, y + dy))
            chao |= {(x, y), (x + 1, y)} if x < larg - 3 else {(x, y)}
        for a, b in chao:
            g[b][a] = "c"
        self.mapa = ["".join(l) for l in g]
        cx, cy = larg // 2, alt // 2
        livres = [q for q in chao if max(abs(q[0] - cx), abs(q[1] - cy)) > 1]
        random.shuffle(livres)
        self.obj[chave(cx, cy - 1)] = {"k": "saida"}
        if n in BAUS:
            self.obj[chave(*livres.pop())] = {"k": "bau"}
        pesos = {"pedra": 60, "cobre": 14 if n < 50 else 4, "ferro": 0 if n < 20 else 14, "geodo": 5,
                 "ouro_min": 0 if n < 45 else 12, "iridio": 0 if n < 75 else 3 + (n - 75) // 4,
                 **{i: 2 for i, c in MINERAIS.items() if c[5] and n >= c[2]}}
        for k in random.choices(list(pesos), list(pesos.values()), k=60):
            self.obj[chave(*livres.pop())] = {"k": k, "hp": OBJETOS[k][0]}
        tipos = [i for i, m in MONSTROS.items() if m[4] <= n <= m[5]]
        longe = [q for q in livres if math.hypot(q[0] - cx, q[1] - cy) > 5]
        for a, b in longe[:3 + n // 15]:
            Andar.prox += 1
            k = random.choice(tipos)
            self.mon[Andar.prox] = {"k": k, "hp": MONSTROS[k][1], "x": a + .5, "y": b + .5, "bate": 0}

    def tem_escada(self):
        return any(o["k"] == "escada" for o in self.obj.values())

    def abrir_escada(self, c, chance):
        """Depois de tirar uma pedra ou monstro de c: talvez apareça a escada."""
        if self.n < ANDARES and c not in self.obj and not self.tem_escada() and (
                random.random() < chance or not any(o["k"] in OBJETOS for o in self.obj.values())):
            self.obj[c] = {"k": "escada"}
            self.mudou.add(c)
            return True

    def mover(self, m, dx, dy):
        for ex, ey in ((dx, 0), (0, dy)):
            if not bloqueado(self.obj, int(m["x"] + ex), int(m["y"] + ey), self.mapa):
                m["x"] += ex
                m["y"] += ey

    def tique(self, gente, dt, agora):
        for m in self.mon.values():
            alvo = min(gente, key=lambda c: math.hypot(c.p["x"] - m["x"], c.p["y"] - m["y"]))
            dx, dy = alvo.p["x"] - m["x"], alvo.p["y"] - m["y"]
            d = math.hypot(dx, dy)
            _, _, dano, vel, *_ = MONSTROS[m["k"]]
            if .55 < d < 7:
                self.mover(m, dx / d * vel * dt, dy / d * vel * dt)
            if d < .85 and agora > m["bate"]:
                m["bate"] = agora + 1
                alvo.ferir(dano)
        lista = {"t": "mon", "n": self.n, "l": [[i, m["k"], round(m["x"], 2), round(m["y"], 2),
                                                 round(m["hp"] / MONSTROS[m["k"]][1], 2)] for i, m in self.mon.items()]}
        for c in gente:
            if c.andar is self:
                c.enviar(lista)
                if self.mudou:
                    c.enviar({"t": "celc", "n": self.n, "o": {k: self.obj.get(k) for k in self.mudou}})
        self.mudou = set()


# ---------------------------------------------------------------- mundo
class Fazenda:
    """Um mundo compartilhado. Quem entra com o mesmo nome de fazenda joga junto."""

    def __init__(self, codigo, salvo=None):
        self.codigo = codigo
        self.on = {}            # id público -> Conexao
        self.mudou_solo, self.mudou_obj = set(), set()
        self.sujo = False
        self.ultimo = None
        self.andares = {}
        self.bichos = salvo.get("bichos", []) if salvo else []
        if salvo:
            self.dia, self.minuto, self.clima = salvo["dia"], salvo["minuto"], salvo["clima"]
            self.solo, self.obj, self.jog = salvo["solo"], salvo["obj"], salvo["jog"]
            for c in list(self.obj):                 # o mapa pode ter mudado desde o save
                x, y = map(int, c.split(","))
                if MAPA[y][x] in "#~,g" or (x, y) in FIXO or (x, y) in RESERVADO:
                    del self.obj[c]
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
        tmp.write_text(json.dumps({c: getattr(self, c) for c in ("dia", "minuto", "clima", "solo", "obj", "jog", "bichos")},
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
        minerios = ["pedra", "cobre", "ferro", "ouro_min", "ametista", "geodo"]
        for _ in range(max(0, 60 - self.contar("mina", minerios))):
            self.espalhar(random.choices(minerios, [50, 25, 12, 4, 3, 6])[0], "mina", 1)
        if self.contar("floresta", ["arvore"]) < 60:
            self.espalhar("arvore", "floresta", 5)
        self.espalhar("mato", "fazenda", 2)
        for i in COLETA[self.estacao]:
            self.espalhar("col", "floresta", 4, i)
        self.espalhar("col", "praia", 6, "concha")
        self.espalhar("col", "praia", 2, "coral")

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
        for b in self.bichos:
            b["prod"] = b["prod"] or int(b["comeu"]) * (2 if b["am"] >= 20 else 1)
            b["comeu"], b["carinho"] = 0, 0
        for c, o in self.obj.items():
            if o["k"] == "frutifera":
                o["d"] += 1
                if o["d"] >= DIAS_ARVORE and est in FRUTIFERAS[o["i"]][4]:
                    o["pr"] = min(3, o["pr"] + 1)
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
            p["dorme"], p["hoje"], p["vida"] = False, {}, 100
        for i, n in self.npc.items():
            x, y = self.ponto(i)
            n.update(x=x + .5, y=y + .5, alvo=(x, y), cam=[])
        self.mudou_solo.clear(), self.mudou_obj.clear()
        for c in self.on.values():
            c.p["x"], c.p["y"] = INICIO
            c.pesca = c.andar = None
            c.enviar({"t": "mundo", **self.estado(), "x": INICIO[0], "y": INICIO[1], "novo": 1})
            c.mudou = True
        self.salvar()

    def estado(self):
        return {"dia": self.dia, "h": self.minuto, "clima": self.clima, "solo": self.solo, "obj": self.obj,
                "bichos": self.bichos}

    def agora(self):
        """Minutos do jogo desde o primeiro dia (para as máquinas)."""
        return self.dia * DIA_MIN + int(self.minuto) - DIA_INI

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
        for n, a in list(self.andares.items()):
            gente = [c for c in self.on.values() if c.andar is a]
            if gente:
                a.tique(gente, dt, agora)
            else:
                del self.andares[n]
        if self.mudou_solo or self.mudou_obj:
            self.todos({"t": "cel", "s": {k: self.solo.get(k) for k in self.mudou_solo},
                        "o": {k: self.obj.get(k) for k in self.mudou_obj}})
            self.mudou_solo.clear(), self.mudou_obj.clear()
        m = {"t": "t", "h": int(self.minuto),
             "j": [[i, round(c.p["x"], 2), round(c.p["y"], 2), c.p["d"], c.item, int(bool(c.pesca)),
                    c.andar.n if c.andar else 0]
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
        self.f = self.p = self.pesca = self.andar = None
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
        for k, v in (("vida", 100), ("fundo", 1), ("baus", []), ("col", [])):   # saves antigos
            self.p.setdefault(k, v)
        self.p["ferr"].setdefault("espada", 0)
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
        if self.andar:
            self.andar, (self.p["x"], self.p["y"]) = None, BOCA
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
            self.enviar({"t": "eu", **{k: self.p[k] for k in ("inv", "ouro", "en", "ferr", "am", "hoje", "vida", "fundo", "baus", "col")}})

    # ---- mochila
    def dar(self, i, q=1):
        self.p["inv"][i] = self.p["inv"].get(i, 0) + q
        if i not in self.p["col"]:
            self.p["col"].append(i)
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
        if self.andar or not any(t in tipos and math.hypot(x + .5 - px, y + .5 - py) < 3 for (x, y), t in FIXO.items()):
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
        if t in ("mov", "agir", "comer", "comprar", "vender", "fabricar", "melhorar", "presente", "descer", "animal", "cuidar", "geodo") and self.p["dorme"]:
            return
        if t in ("mov", "agir", "comer", "comprar", "vender", "fabricar", "melhorar", "presente", "descer", "animal", "cuidar", "geodo", "item", "dormir", "chat"):
            getattr(self, "m_" + t)(m)

    def m_mov(self, m):
        p, agora = self.p, time.monotonic()
        x, y = float(m["x"]), float(m["y"])
        if not (0 <= x < L and 0 <= y < A):      # também barra NaN
            raise ValueError("fora do mapa")
        self.folga = min(3.0, self.folga + (agora - self.t_mov) * VEL * 1.3)
        self.t_mov = agora
        dist = math.hypot(x - p["x"], y - p["y"])
        if dist > self.folga or bloqueado(self.andar.obj if self.andar else self.f.obj, int(x), int(y),
                                            self.andar.mapa if self.andar else MAPA):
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
        if self.p["en"] >= 100 and self.p["vida"] >= 100:
            raise Recusa("Você já está com a energia e a vida cheias.")
        self.tirar(i)
        self.p["en"] = min(100, self.p["en"] + ITENS[i]["e"])
        self.p["vida"] = min(100, self.p["vida"] + (ITENS[i]["e"] + 1) // 2)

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

    def m_geodo(self, m):
        self.perto("ferraria")
        if not self.p["inv"].get("geodo"):
            raise Recusa("Você não tem geodos. Eles saem das pedras da caverna.")
        self.pagar(25)
        self.tirar("geodo")
        op = list(MINERAIS) + list(ARTEFATOS)
        self.dar(random.choices(op, [1000 / ITENS[i]["v"] for i in op])[0])

    # ---- animais
    def m_animal(self, m):
        nome, preco, *_ = ANIMAIS[m["k"]]
        self.perto("rancho")
        if len(self.f.bichos) >= MAX_ANIMAIS:
            raise Recusa(f"O pasto só comporta {MAX_ANIMAIS} animais.")
        self.pagar(preco)
        self.f.bichos.append({"k": m["k"], "am": 0, "prod": 0, "comeu": 0, "carinho": 0})
        self.f.todos({"t": "bichos", "l": self.f.bichos})
        self.aviso(f"{nome} já está no pasto ao lado da sua casa!")

    def m_cuidar(self, m):
        x0, y0, x1, y1 = PASTO
        if self.andar or not (x0 - 2 <= self.p["x"] <= x1 + 3 and y0 - 2 <= self.p["y"] <= y1 + 3):
            raise Recusa("Chegue mais perto do pasto.")
        b = self.f.bichos[inteiro(m["i"], 0, len(self.f.bichos) - 1)]
        nome, _, prod, _ = ANIMAIS[b["k"]]
        if b["prod"]:
            q, b["prod"] = b["prod"], 0
            self.dar(prod, q)
        elif not b["comeu"] and self.p["inv"].get("feno"):
            self.tirar("feno")
            b["comeu"] = 1
            self.aviso(f"{nome} comeu o feno. Amanhã tem {ITENS[prod]['n'].lower()}!")
        elif not b["carinho"]:
            b["carinho"], b["am"] = 1, b["am"] + 1
            self.aviso(f"{nome} adorou o carinho." + ("" if b["comeu"] else " Mas está com fome: traga feno do rancho."))
        else:
            self.aviso(f"{nome} está feliz." if b["comeu"] else f"{nome} está com fome. Compre feno no rancho.")
        self.f.todos({"t": "bichos", "l": self.f.bichos})

    # ---- caverna profunda
    def ir_andar(self, n):
        a = self.f.andares.get(n)
        if not a:
            a = self.f.andares[n] = Andar(n)
        self.andar, self.folga = a, 0
        self.p["x"], self.p["y"] = a.ini
        self.p["fundo"] = max(self.p["fundo"], n)
        self.mudou = True
        self.enviar({"t": "andar", "n": n, "mapa": a.mapa, "obj": a.obj, "x": a.ini[0], "y": a.ini[1]})

    def subir(self):
        self.andar, self.folga = None, 0
        self.p["x"], self.p["y"] = BOCA
        self.enviar({"t": "andar", "n": 0, "x": BOCA[0], "y": BOCA[1]})

    def m_descer(self, m):
        n = inteiro(m["n"], 1, ANDARES)
        self.perto("mina")
        if n != 1 and (n % 5 or n > self.p["fundo"]):
            raise Recusa("O elevador ainda não chega nesse andar.")
        self.ir_andar(n)

    def ferir(self, dano):
        self.p["vida"] = max(0, self.p["vida"] - dano)
        self.mudou = True
        self.enviar({"t": "dano", "q": dano})
        if not self.p["vida"]:
            perda = min(1000, self.p["ouro"] // 10)
            self.p["ouro"] -= perda
            self.p["vida"] = 50
            self.subir()
            self.aviso(f"Você desmaiou na caverna. Raul te trouxe para fora e {perda} moedas se perderam.")

    def atacar(self, m, i, dano):
        a = self.andar
        m["hp"] -= dano
        d = math.hypot(m["x"] - self.p["x"], m["y"] - self.p["y"]) or 1
        a.mover(m, (m["x"] - self.p["x"]) / d * .7, (m["y"] - self.p["y"]) / d * .7)
        if m["hp"] <= 0:
            del a.mon[i]
            for it, ch in MONSTROS[m["k"]][6]:
                if random.random() < ch:
                    self.dar(it)
            a.abrir_escada(chave(int(m["x"]), int(m["y"])), .15)

    def agir_caverna(self, x, y, i):
        a, p, c = self.andar, self.p, chave(x, y)
        o = a.obj.get(c)
        if o and o["k"] == "saida":
            return self.subir()
        if o and o["k"] == "escada":
            return self.ir_andar(a.n + 1)
        if o and o["k"] == "bau":
            if a.n in p["baus"]:
                raise Recusa("Você já pegou o tesouro deste baú.")
            p["baus"].append(a.n)
            return self.dar(*BAUS[a.n])
        if i == "espada":
            for k, m in list(a.mon.items()):
                if math.hypot(m["x"] - x - .5, m["y"] - y - .5) < 1.15 or math.hypot(m["x"] - p["x"], m["y"] - p["y"]) < .7:
                    self.atacar(m, k, GOLPE[p["ferr"]["espada"]])
        elif i == "bomba":
            self.tirar("bomba")
            for b, q in list(a.obj.items()):
                bx, by = map(int, b.split(","))
                if q["k"] in OBJETOS and math.hypot(bx - x, by - y) < 2.9:
                    self.quebrou(a.obj, a.mudou, b, q)
            for k, m in list(a.mon.items()):
                if math.hypot(m["x"] - x - .5, m["y"] - y - .5) < 3:
                    self.atacar(m, k, 80)
            for q in self.f.on.values():
                if q.andar is a:
                    q.enviar({"t": "bum", "x": x, "y": y})
        elif i == "picareta" and o:
            self.bater(i, a.obj, a.mudou, c, o)
        elif o and i in FERRAMENTAS:
            raise Recusa("Use: picareta.")

    def quebrou(self, obj, mudou, c, o):
        _, _, it, q = OBJETOS[o["k"]]
        del obj[c]
        mudou.add(c)
        self.dar(it, q)
        if o["k"] == "arvore" and random.random() < .3:
            self.dar("pinhao")
        if o["k"] == "pedra" and random.random() < .25:
            self.dar("carvao")
        if self.andar and self.andar.abrir_escada(c, .07):
            self.aviso("Uma escada apareceu!")

    def bater(self, i, obj, mudou, c, o):
        if o["k"] not in OBJETOS:
            return
        ferr = OBJETOS[o["k"]][1]
        if ferr != i:
            raise Recusa(f"Use: {ITENS[ferr]['n'].lower()}.")
        if o.get("i"):
            raise Recusa("Espere a máquina terminar e recolha antes de tirar.")
        self.gastar(2)
        o["hp"] -= 1 + self.p["ferr"][i]
        mudou.add(c)
        if o["hp"] <= 0:
            self.quebrou(obj, mudou, c, o)

    # ---- máquinas
    def maquina(self, c, o, i):
        """Devolve True se a máquina usou a ação."""
        f, (nome, desc, _, entra) = self.f, MAQUINAS[o["k"]]
        if o.get("i"):
            falta = o["pronto"] - f.agora()
            if falta > 0:
                if i == "picareta" and "" in entra:      # colmeia pode ser retirada vazia
                    o["i"] = None
                    return False
                raise Recusa(f"{nome}: pronto em {falta // DIA_MIN} dias e {falta % DIA_MIN // 60} horas do jogo.")
            self.dar(o["i"])
            o["i"] = None
            i = ""
        elif i == "picareta":
            return False
        if i in entra:
            q, carvao, sai, minutos = entra[i]
            if carvao and self.p["inv"].get("carvao", 0) < carvao:
                raise Recusa("Falta carvão.")
            if q:
                self.tirar(i, q)
            if carvao:
                self.tirar("carvao", carvao)
            o["i"], o["pronto"] = sai, f.agora() + minutos
        elif i:
            raise Recusa(f"{nome}: {desc} Segure o item certo.")
        f.mudou_obj.add(c)
        return True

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
        if self.andar or math.hypot(n["x"] - self.p["x"], n["y"] - self.p["y"]) > 3.5:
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
        if self.andar:
            return self.agir_caverna(x, y, i)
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
        if o and o["k"] in MAQUINAS and self.maquina(c, o, i):
            return
        if o and o["k"] == "frutifera":
            if o["pr"]:
                q, o["pr"] = o["pr"], 0
                f.mudou_obj.add(c)
                return self.dar(o["i"], q)
            if i != "machado":
                falta = DIAS_ARVORE - o["d"]
                raise Recusa(f"Faltam {falta} dias para esta árvore crescer." if falta > 0 else "Sem frutas por enquanto.")
            self.gastar(2)
            del f.obj[c]
            f.mudou_obj.add(c)
            return self.dar("madeira", 4)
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
        elif i == "irrigador" or i in MAQUINAS or i[:2] == "m_":
            if MAPA[y][x] != "f" or o or (s and s["c"]) or \
                    any(int(j.p["x"]) == x and int(j.p["y"]) == y for j in f.on.values()):
                raise Recusa("Coloque em um quadrado livre da fazenda.")
            self.tirar(i)
            f.solo.pop(c, None)
            if i[:2] == "m_":
                f.obj[c] = {"k": "frutifera", "i": i[2:], "d": 0, "pr": 0}
            else:
                f.obj[c] = {"k": i, "hp": 1}
            if i in MAQUINAS and "" in MAQUINAS[i][3]:
                self.maquina(c, f.obj[c], "")
            f.mudou_obj.add(c), f.mudou_solo.add(c)

    def gastar(self, q):
        if self.p["en"] < q:
            raise Recusa("Você está sem energia! Coma algo (menu > Mochila) ou durma em casa.")
        self.p["en"] -= q
        self.mudou = True

    def ferramenta(self, i, x, y, c, o):
        if i == "espada":
            return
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
                if i == "enxada" and random.random() < .03:
                    self.dar(random.choice([k for k, v in ARTEFATOS.items() if v[1] < 200]))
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
            self.bater(i, f.obj, f.mudou_obj, c, o)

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
    print(f"Valley das Fazendas no ar: http://127.0.0.1:{porta}  (saves em {PASTA})", flush=True)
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
<meta name="theme-color" content="#2b1d33"><title>Valley das Fazendas</title>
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
.col{display:flex;flex-wrap:wrap;gap:6px}.col img{width:36px;height:36px;background:var(--papel2);border-radius:6px;padding:3px}.col .falta{background:none;filter:brightness(0);opacity:.25}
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
<h1>Valley das Fazendas</h1><p>Plante, pesque, crie animais e explore a caverna. Sozinho ou com até 8 pessoas.</p>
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
espada:["..........33",".........331","........331.",".......331..","......331...",".22..331....","..22331.....","...221......","...m22......","..m..22.....",".m.........."],
bomba:["........r3..",".......m....","....11m.....","..1111111...",".113111111..",".131111112..",".111111112..",".111111122..","..1111122...","...22222...."],
barra:["............","............","....1111111.","...13333312.","..133333122.","..11111122..",".111111122..",".11111122...",".2222222...."],
ovo:["............","....1111....","...113111...","..11311111..","..13111111..",".1111111112.",".1111111112.",".1111111122.","..11111222..","...222222..."],
osso:["............",".........1..",".......1111.",".......1112.","......1112..",".....112....","....112.....","..1112......",".1112.......",".1112.......","...2........"],
fatia2:["............","1....1....1.","11..111..11.","111111111111","113111211122","121111111122","111112111222","222222222222"],
muda:["............","....11..11..","...1111111..","....11111...","..11.m1.....",".1111m......","..11.m......",".....m......","...22222....","...22222....","....222....."],
polvo:["............","....1111....","..11311111..","..13111112..","..1k111k12..","..11111112..","..11111122..",".1.12.12.1..",".1.1..1..12.","..2.2..2...."],
barril:["............","...111111...","..13111112..",".2222222222.",".1311111112.",".1311kk1112.",".1311kk1112.",".2222222222.","..13111112..","...111111..."],
maq:["............","..11111111..",".1311111112.",".1311111112.",".11kkkkkk12.",".11k2222k12.",".11k2222k12.",".11kkkkkk12.",".1111111122.","..k......k.."],
copo:["......r.....",".....r......","..bbbrbbbb..","..b11r111b..","..b131111b..","..b131121b..","...b1121b...","...b1121b...","....bbbb...."],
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
  if(t=="."||t=="f"||t=="g"){r(X,Y,T,T,G[0]);if(t=="f"){c.fillStyle=e==3?"rgba(150,130,120,.18)":"rgba(150,100,40,.16)";c.fillRect(X,Y,T,T)}
   pinta(6,[G[1],G[2]]);if(rnd(x,y,50)>.8){const a=X+3+Math.floor(rnd(x,y,51)*9),b=Y+4+Math.floor(rnd(x,y,52)*8);r(a,b,1,3,G[1]);r(a+2,b-1,1,4,G[1]);r(a+4,b,1,3,G[1]);
    if(t=="g"){const[a,b,q,d]=D.pasto,m="#a87444",k="#6c4424";if(y==b||y==d&&(x<22||x>24)){const Z=y==b?Y+1:Y+12;r(X,Z,T,2,m);r(X,Z+2,T,1,k);r(X+7,Z-3,2,7,k)}if(x==a||x==q){const Z=x==a?X:X+14;r(Z,Y,2,T,m);r(Z,Y+6,2,3,k)}}
    if(t=="."&&e<2&&rnd(x,y,53)>.5)r(a+2,b-2,1,1,["#fff","#ffd428","#f08ab0"][x%3])}}
  else if(t==","){r(X,Y,T,T,e==3?"#c8b8a8":"#d8b480");pinta(7,e==3?["#b4a494","#dccfc2"]:["#c49c68","#e8cc9c"],2);
   for(const[dx,dy]of[[0,-1],[0,1],[-1,0],[1,0]])if(".fg".includes(em(dx,dy)))for(let i=0;i<T;i++)if(rnd(x*16+i,y,dx+dy*2)>.4)r(dx?(dx<0?X:X+15):X+i,dy?(dy<0?Y:Y+15):Y+i,1,1,G[0])}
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
 if(k=="geodo"){bola(c,8,9,6,"#a07858");bola(c,7,7,3,"#c09c78")}else if(k!="pedra"){const[,a,b]=D.itens[k].f;for(const[x,y]of[[4,8],[9,5],[10,10],[6,12]]){c.fillStyle=b;c.fillRect(x,y,3,3);c.fillStyle=a;c.fillRect(x,y,2,2)}}})}
// ---- caverna: chão, escadas, monstros, animais
const BIO=[["#6c5c64","#5c4c56","#54464e","#7a6a70"],["#8cb0cc","#78a0c0","#4c6c90","#b0d0e4"],["#6c3c34","#5c302c","#3c2024","#a04c30"],["#4c3c70","#403060","#281c44","#7c5cb0"]];
const bio=n=>D.biomas.filter(b=>n>=b[0]).length-1;
function chaoCav(A){return A.img||=tela(A.mapa[0].length*T,A.mapa.length*T,c=>{const B=BIO[bio(A.n)],r=(x,y,w,a,q)=>{c.fillStyle=q;c.fillRect(x,y,w,a)};
 A.mapa.forEach((l,y)=>[...l].forEach((q,x)=>{const X=x*T,Y=y*T;if(q=="c"){r(X,Y,T,T,B[0]);for(let i=0;i<6;i++)r(X+Math.floor(rnd(x,y,i+A.n)*14),Y+Math.floor(rnd(y,x,i)*14),2,1,i&1?B[1]:B[3]+"60")}
  else{r(X,Y,T,T,"#17101f");if(A.mapa[y+1]?.[x]=="c"){r(X,Y,T,T,B[2]);r(X,Y,T,3,B[3]);for(let i=0;i<4;i++)r(X+Math.floor(rnd(x,y,i)*12),Y+4+Math.floor(rnd(y,x,i)*10),4,1,"rgba(0,0,0,.3)")}else if(A.mapa[y-1]?.[x]=="c")r(X,Y,T,2,B[2])}}))})}
const cExtra={};
function extra(k){return cExtra[k]||=tela(16,16,c=>{const r=(x,y,w,a,q)=>{c.fillStyle=q;c.fillRect(x,y,w,a)},o="#2b1d33";
 if(k=="bau"){r(1,3,14,12,o);r(2,4,12,4,"#d09038");r(2,9,12,5,"#a86828");r(6,7,4,4,"#ffd848")}
 else if(k=="escada"){r(1,1,14,14,"#0c0814");r(4,1,1,14,"#c08848");r(11,1,1,14,"#c08848");for(let y=3;y<15;y+=3)r(4,y,8,1,"#e0a860")}
 else{r(3,-1,2,17,"#8a5a30");r(11,-1,2,17,"#8a5a30");for(let y=1;y<16;y+=3)r(3,y,10,2,"#c08848");r(6,0,4,1,"#fff6c0");r(5,1,6,1,"#fff6c0")}})}
const cMon={};
function monstro(k,q){return cMon[k+q]||=tela(18,18,c=>{const[f,a,b]=D.monstros[k][7],o="#1c1226",r=(x,y,w,h,q)=>{c.fillStyle=q;c.fillRect(x,y,w,h)},olho=(x,y,q="#fff")=>{r(x,y,2,2,q);r(x+1,y,1,2,o)};
 if(f=="gosma"){const d=q?1:0;r(2-d,9+d,14+2*d,8-d,o);r(4,6+d,10,3,o);r(3-d,10+d,12+2*d,6-d,a);r(5,7+d,8,4,a);r(3-d,14,12+2*d,2,b);r(5,8+d,2,2,"#ffffffa0");olho(6,11+d);olho(10,11+d)}
 else if(f=="morcego"){const y=q?3:8;r(0,y,6,5,o);r(12,y,6,5,o);r(1,y+1,5,3,a);r(12,y+1,5,3,a);r(5,5,8,8,o);r(6,6,6,6,a);r(6,10,6,2,b);r(6,3,2,3,o);r(10,3,2,3,o);olho(6,7,"#ffe060");olho(10,7,"#ffe060");r(7,11,1,2,"#fff");r(10,11,1,2,"#fff")}
 else if(f=="besouro"){r(2,6,14,10,o);r(3,7,12,8,a);r(3,12,12,3,b);r(8,7,1,8,o);r(4,8,3,1,"#ffffff80");for(const x of[3,8,13])r(x+(q?1:0),16,2,2,o);olho(4,12);olho(11,12)}
 else if(f=="fantasma"){const d=q?1:0;r(3,2+d,12,14,o);r(4,3+d,10,12,a);r(4,12+d,10,3,b);for(const x of[5,9,12])r(x,14+d,2,2,o);olho(6,7+d,"#f04858");olho(10,7+d,"#f04858")}
 else{r(3,1,12,8,o);r(4,2,10,6,a);r(1,7,16,8,o);r(2,8,14,6,a);r(2,12,14,2,b);r(4,15,4,3,o);r(10,15,4,3,o);r(5,15,2,2-(q?1:0),b);r(11,15,2,1+(q?1:0),b);olho(6,4,"#ffd040");olho(10,4,"#ffd040");r(5,9,3,1,b);r(10,10,4,1,b)}})}
const cBi={};
function bicho(k,q){return cBi[k+q]||=tela(24,20,c=>{const[a,b,g]=D.animais[k][3],o="#2b1d33",r=(x,y,w,h,q)=>{c.fillStyle=q;c.fillRect(x,y,w,h)};
 if(!g){r(6,8,11,9,o);r(7,9,9,7,a);r(13,3,7,8,o);r(14,4,5,6,a);r(17,6,1,1,o);r(8,17,2,2-q,o);r(13,17,2,1+q,o);r(8,12,5,2,b+"70");
  if(k=="coelho"){r(14,-1,2,5,o);r(17,-1,2,5,o);r(15,0,1,4,b);r(5,12,3,3,b)}else{r(20,7,2,2,"#f0a030");if(k=="galinha"){r(14,2,4,2,b);r(18,9,2,2,b)}else r(20,7,3,2,b)}}
 else{r(3,5,15,11,o);r(4,6,13,9,a);r(15,2,8,8,o);r(16,3,6,6,k=="ovelha"?b:a);r(20,5,1,1,k=="ovelha"?"#fff":o);r(4,15,3,4-q,o);r(9,15,2,3+q,o);r(14,15,3,4-q,o);
  if(k=="vaca"){r(6,7,4,4,b);r(12,10,3,4,b);r(20,7,2,2,"#f0b0a8")}else if(k=="ovelha"){for(const x of[4,8,12])r(x,5,3,2,"#fff");r(15,2,4,3,a)}else if(k=="cabra"){r(16,0,1,3,"#786850");r(19,0,1,3,"#786850");r(20,9,2,3,b)}else{r(21,6,2,2,b);r(2,7,2,2,b)}}})}
// passeio dos animais: só enfeite, cada tela calcula o seu
function posBicho(i,t){const[a,b,c,d]=D.pasto,u=t/1000,f=i*2.4,l=(v,m,n)=>m+(n-m)*(.5+.5*v);
 const x=l(Math.sin(u*.09+f)*.6+Math.sin(u*.05+f*3)*.4,a+1,c),y=l(Math.sin(u*.07+f*2)*.6+Math.cos(u*.043+f)*.4,b+1.2,d);
 return{x,y,m:Math.cos(u*.09+f)*.6+Math.cos(u*.05+f*3)*.3>0?1:-1}}
function predio(p){const[k,n,,,w,a,cor]=p;return p.img||=tela(w*T+8,a*T+18,c=>{const L=w*T,A=a*T,r=(x,y,w,a,q)=>{c.fillStyle=q;c.fillRect(x,y,w,a)},o="#2b1d33";c.translate(4,18);
 if(k=="caixa"){r(0,-2,L,A+2,o);r(1,-1,L-2,A,"#a06a38");r(1,-1,L-2,4,"#c08848");r(1,8,L-2,1,"#6c4420");r(13,1,6,5,"#f5b91f");return}
 if(k=="mina"){for(let i=0;i<L;i++){const z=Math.round(Math.sin(i/L*3.14)*(A+12));r(i,A-z,1,z,o);if(z>3)r(i,A-z+2,1,z-2,i%5?"#6c5c64":"#5c4c56")}r(14,2,20,A-2,"#0c0814");r(12,0,3,A,"#8a5a30");r(33,0,3,A,"#8a5a30");r(10,-3,28,4,"#a87444");r(22,2,4,5,"#ffd860");return}
 const t=A*.5;r(1,t-6,L-2,A-t+6,o);r(2,t-6,L-4,A-t+5,"#f0dcb4");for(let y=t;y<A-2;y+=5)r(2,y,L-4,1,"#d8bc8c");r(2,A-5,L-4,4,"#8c7c84");
 for(let y=-16;y<t+2;y++){const q=Math.max(0,Math.floor((-6-y)*.9));r(-4+q,y,L+8-2*q,1,o);r(-3+q,y,L+6-2*q,1,cor);if((y+16)%5==4)r(-3+q,y,L+6-2*q,1,"rgba(0,0,0,.25)");else if((y+16)%5==0)r(-3+q,y,L+6-2*q,1,"rgba(255,255,255,.18)")}
 const d=(w>>1)*T;r(d,A-22,T,22,o);r(d+1,A-21,T-2,20,"#7a4a28");r(d+3,A-18,T-6,7,"#94603a");r(d+11,A-10,2,2,"#f5b91f");
 for(const x of[8,L-22])if(Math.abs(x-d)>14){r(x,A-24,14,13,o);r(x+1,A-23,12,11,"#9cd4ec");r(x+6,A-23,2,11,"#7a4a28");r(x+1,A-18,12,1,"#7a4a28");r(x-1,A-11,16,3,"#7a4a28")}
 const s={loja:"s_nabo",ferraria:"picareta",padaria:"pao",rancho:"leite"}[k];if(s){r(d-3,t-14,22,20,o);r(d-2,t-13,20,18,"#fbeed0");c.drawImage(icone(s),d+1,t-11)}
})}

// ---------------------------------------------------------------- estado
let ws,eu={inv:{},ouro:0,en:100,ferr:{},am:{},hoje:{}},id=0,M=null,js={},ns={},quem={},sel="enxada",painel=null,sub="Como jogar",pesca=null,balao={},dentro=false,x=0,y=0,dir=0,anda=0,anim=0,golpe=0,tentar=0;
const envia=m=>ws?.readyState==1&&ws.send(JSON.stringify(m));
let AND=null,mons={},tremor=0,bums=[];const objs=()=>AND?AND.obj:M.obj,mapa=()=>AND?AND.mapa:D.mapa,agora=()=>M.dia*1200+M.h-360;
const est=()=>M?Math.floor(M.dia/D.dias)%4:0;
const solido=(a,b)=>{const t=mapa()[b]?.[a];if(!t||t=="#"||t=="~")return true;if(!AND&&D.predios.some(p=>a>=p[2]&&a<p[2]+p[4]&&b>=p[3]&&b<p[3]+p[5]))return true;return D.solidos.includes(M&&objs()[a+","+b]?.k)};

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
 mundo(m){M=m;AND=null;mons={};x=m.x;y=m.y;ns={};if(m.novo&&m.t=="mundo"){$("sono").hidden=true;aviso(`Dia ${m.dia%D.dias+1} de ${D.estacoes[est()]}. ${({sol:"Tempo bom.",chuva:"Está chovendo: não precisa regar!",neve:"Está nevando."})[m.clima]}`)}hud()},
 t(m){if(!M)return;const a=Math.floor(M.h/10);M.h=m.h;if(Math.floor(m.h/10)!=a)hud();
  const vivos={};for(const[i,X,Y,d,it,p,an]of m.j){vivos[i]=1;const j=js[i]||={x:X,y:Y};Object.assign(j,{X,Y,d,it,p,an})}for(const i in js)if(!vivos[i])delete js[i];
  m.n.forEach(([X,Y,d],k)=>{const n=ns[k]||={x:X,y:Y};Object.assign(n,{X,Y,d})})},
 cel(m){for(const k in m.s)m.s[k]?M.solo[k]=m.s[k]:delete M.solo[k];for(const k in m.o){if(m.o[k]){if(M.obj[k])m.o[k].treme=performance.now();M.obj[k]=m.o[k]}else delete M.obj[k]}},
 celc(m){if(!AND||AND.n!=m.n)return;for(const k in m.o){if(m.o[k]){if(AND.obj[k])m.o[k].treme=performance.now();AND.obj[k]=m.o[k]}else delete AND.obj[k]}},
 andar(m){fechar();fecharFala();x=m.x;y=m.y;mons={};pesca=null;botao();const b=AND?bio(AND.n):-1;AND=m.n?m:null;if(AND&&bio(m.n)!=b)aviso(`Andar ${m.n}: ${D.biomas[bio(m.n)][1]}`);hud()},
 mon(m){if(!AND||AND.n!=m.n)return;const v={};for(const[i,k,X,Y,hp]of m.l){v[i]=1;const o=mons[i]||={x:X,y:Y,hp};if(hp<o.hp)o.dor=performance.now();Object.assign(o,{k,X,Y,hp})}for(const i in mons)if(!v[i])delete mons[i]},
 dano(m){tremor=performance.now();navigator.vibrate?.(60)},bum(m){bums.push({...m,t:performance.now()})},bichos(m){if(M)M.bichos=m.l},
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
function hud(){if(!M)return;$("hud").replaceChildren(h("b",{},hora(M.h)),` · ${AND?"Andar "+AND.n:D.estacoes[est()]+", dia "+(M.dia%D.dias+1)}`,h("br"),`${({sol:"Sol",chuva:"Chuva",neve:"Neve"})[M.clima]} · ${eu.ouro} moedas`,h("div",{id:"barra",role:"meter","aria-label":"Energia","aria-valuenow":eu.en,"aria-valuemin":0,"aria-valuemax":100},h("i")),h("small",{},`Energia ${eu.en} · `,h("span",{class:eu.vida<35?"cora":""},`Vida ${eu.vida}`)));
 const i=$("barra").firstChild;i.style.width=eu.en+"%";if(eu.en<25)i.style.background="#e05040"}
const daMao=()=>[...Object.keys(D.ferramentas),...Object.keys(eu.inv)];
function barra(){const s=$("mochila").scrollLeft;$("mochila").replaceChildren(...daMao().map(i=>h("button",{class:"it","aria-label":D.itens[i].n+(eu.inv[i]?" x"+eu.inv[i]:""),title:D.itens[i].n,"aria-pressed":i==sel,"data-i":i,onclick(){escolher(i);this.blur()}},foto(i),eu.inv[i]?h("span",{},eu.inv[i]):null)));$("mochila").scrollLeft=s;$("nomeitem").textContent=D.itens[sel].n+(D.ferramentas[sel]&&eu.ferr[sel]?" de "+D.niveis[eu.ferr[sel]].toLowerCase():"")}
function escolher(i){sel=i;envia({t:"item",i});barra();botao();$("mochila").querySelector(`[data-i="${i}"]`)?.scrollIntoView({block:"nearest",inline:"nearest"})}
function botao(){$("acao").textContent=pesca?(pesca.mordeu?"PUXE!":"..."):"Usar"}
const ABAS=["Mochila","Fabricar","Coleção","Amizades","Jogadores","Wiki"];
function abrir(a){if(a=="caixa")a="Vender";if(a=="casa")a="Casa";if(a=="loja")a="Loja";if(a=="ferraria")a="Ferraria";if(a=="padaria")a="Padaria";if(a=="rancho")a="Rancho";if(a=="mina")a="Caverna";painel=a;$("painel").hidden=false;pintar();$("abas").querySelector("[aria-selected=true]")?.focus()}
function fechar(){painel=null;$("painel").hidden=true}
const linha=(i,t,s,...b)=>h("div",{class:"l"},typeof i=="string"?foto(i):i,h("div",{},h("b",{},t),h("small",{},s)),h("div",{class:"bt"},...b));
const bt=(t,f,off,c)=>h("button",{onclick:f,disabled:!!off,class:c||""},t);
const nomeQ=r=>Object.entries(r).map(([i,q])=>`${q} ${D.itens[i].n.toLowerCase()} (tem ${eu.inv[i]||0})`).join(", ");
const coracoes=p=>{const n=Math.floor((p||0)/100);return h("span",{class:"cora","aria-label":n+" de 10 corações"},"♥".repeat(n)+"♡".repeat(10-n))};
const imgDe=c=>h("img",{class:"px",alt:"",src:c.toDataURL()});
function rosto(v){const c=gente(v,0,0);return h("img",{class:"px",alt:"",src:tela(14,14,q=>q.drawImage(c,-1,0)).toDataURL()})}
const TELAS={
 Mochila(){const l=Object.keys(eu.inv);return[h("h2",{},"Mochila"),...Object.keys(D.ferramentas).map(i=>linha(i,`${D.itens[i].n} (${D.niveis[eu.ferr[i]||0].toLowerCase()})`,D.itens[i].d)),
  ...l.map(i=>{const t=D.itens[i];return linha(i,`${t.n} x${eu.inv[i]}`,`${t.d} Vale ${t.v} moedas.${t.e?` Dá ${t.e} de energia e ${Math.ceil(t.e/2)} de vida.`:""}`,t.e?bt("Comer",()=>envia({t:"comer",i}),eu.en>=100&&eu.vida>=100):null,bt("Segurar",()=>{escolher(i);fechar()}))})]},
 Fabricar(){return[h("h2",{},"Fabricar e cozinhar"),...Object.entries(D.receitas).map(([i,r])=>linha(i,D.itens[i].n,`${nomeQ(r)}. ${D.itens[i].d}${D.itens[i].e?` Dá ${D.itens[i].e} de energia.`:""}`,bt("Fazer",()=>envia({t:"fabricar",i}),Object.entries(r).some(([k,q])=>(eu.inv[k]||0)<q),"p")))]},
 "Coleção"(){const c=new Set(eu.col),T_=Object.entries(D.itens).filter(([,t])=>t.c!="Ferramenta"&&t.c!="Semente"),g={};for(const e of T_)(g[e[1].c]||=[]).push(e);
  return[h("h2",{},`Coleção: ${T_.filter(([i])=>c.has(i)).length} de ${T_.length}`),h("p",{},"Tudo que você já conseguiu aparece colorido."),...Object.entries(g).flatMap(([n,l])=>[h("h3",{},`${n} (${l.filter(([i])=>c.has(i)).length}/${l.length})`),h("div",{class:"col"},...l.map(([i,t])=>{const f=foto(i),v=c.has(i);f.alt=v?t.n:"Não descoberto";f.title=f.alt;if(!v)f.className+=" falta";return f}))])]},
 Rancho(){return[h("h2",{},"Comprar animais"),h("p",{},`Você tem ${eu.ouro} moedas. Animais no pasto: ${M.bichos.length} de ${D.maxani}. Eles são de todos da fazenda.`),...Object.entries(D.animais).map(([k,a])=>linha(imgDe(bicho(k,0)),`${a[0]}: ${a[1]} moedas`,`Dá ${D.itens[a[2]].n.toLowerCase()} (vale ${D.itens[a[2]].v}) no dia seguinte a comer feno.`,bt("Comprar",()=>envia({t:"animal",k}),eu.ouro<a[1]||M.bichos.length>=D.maxani,"p"))),...compra("rancho","Comida",[["feno",D.lojas.rancho.feno,"Cada animal come 1 por dia."]])]},
 Caverna(){const l=[1];for(let n=5;n<=eu.fundo;n+=5)l.push(n);return[h("h2",{},"Caverna profunda"),h("p",{},`São ${D.andares} andares. Você chegou ao ${eu.fundo}. O elevador para a cada 5 andares visitados. Leve espada, picareta e comida.`),h("div",{class:"lin"},...l.map(n=>bt("Andar "+n,()=>envia({t:"descer",n}),0,n==l[l.length-1]?"p":"")))]},
 Amizades(){return[h("h2",{},"Amizades"),h("p",{},"Converse todo dia e dê um presente por dia. Com 3 corações, a pessoa te dá um presente e conta coisas novas."),...Object.entries(D.npcs).map(([i,n])=>{const g=eu.hoje[i]||[0,0],e=linha(rosto(n.vis),n.n,`${n.o}. ${g[0]?"Já conversou hoje":"Ainda não conversou hoje"}, ${g[1]?"presente dado.":"sem presente hoje."}`);e.children[1].append(coracoes(eu.am[i]));return e})]},
 Jogadores(){const u=location.origin+location.pathname+"?fazenda="+encodeURIComponent($("faz").value.toLowerCase());return[h("h2",{},"Jogadores online"),...Object.values(quem).map(j=>linha(rosto(visual(j.vis)),j.n+(j.id==id?" (você)":""),j.dorme?"Dormindo":"No vale")),h("h3",{},"Chamar amigos"),h("p",{},"Mande este link. Quem abrir entra na sua fazenda."),h("input",{readOnly:true,value:u,"aria-label":"Link da fazenda",onfocus(){this.select()}}),h("p",{},bt("Copiar link",async()=>{try{await navigator.clipboard.writeText(u);aviso("Link copiado.")}catch{aviso("Segure o link para copiar.")}},0,"p")," ",bt("Sair da fazenda",()=>{fechar();voltar("")}))]},
 Loja(){return[...compra("loja","Loja da Jurema",Object.entries(D.culturas).filter(([,c])=>c[5].includes(est())).map(([i,c])=>["s_"+i,c[2],`Cresce em ${c[1]} dias. A colheita vale ${c[3]}.${c[6]?` Dá de novo a cada ${c[6]} dias.`:""}`])),...compra("loja","Mudas de árvores",Object.entries(D.lojas.loja).map(([i,p])=>[i,p,D.itens[i].d])),...TELAS.Vender()]},
 Padaria(){return compra("padaria","Padaria do Bené",Object.entries(D.lojas.padaria).map(([i,p])=>[i,p,`Dá ${D.itens[i].e} de energia.`]))},
 Ferraria(){return[h("h2",{},"Melhorar ferramentas"),h("p",{},"Cada nível dá mais força, ou alcança mais quadrados na enxada e no regador. Na vara, atrai peixes raros. Na espada, dá mais dano."),...Object.keys(D.ferramentas).map(i=>{const n=eu.ferr[i]||0,m=D.melhorias[n];return linha(i,`${D.itens[i].n} (${D.niveis[n].toLowerCase()})`,m?`Para ${D.niveis[n+1].toLowerCase()}: ${m[2]} moedas e ${nomeQ({[m[0]]:m[1]})}`:"Nível máximo.",m?bt("Melhorar",()=>envia({t:"melhorar",i}),eu.ouro<m[2]||(eu.inv[m[0]]||0)<m[1],"p"):null)}),h("h2",{},"Abrir geodos"),linha("geodo",`Você tem ${eu.inv.geodo||0} geodos`,"Cada um custa 25 moedas para abrir e tem um mineral ou artefato dentro.",bt("Abrir",()=>envia({t:"geodo"}),!eu.inv.geodo||eu.ouro<25,"p")),...compra("ferraria","Comprar materiais",Object.entries(D.lojas.ferraria).map(([i,p])=>[i,p,D.itens[i].d]))]},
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
const lugar=(X,Y)=>X<30&&Y<28?"na fazenda":X<22&&Y>29?"na floresta":Y>29&&Y<50&&X<50?"no lago":X>47&&X<57&&Y>12&&Y<18?"na praça":X>32&&Y<28?"na vila":"na estrada";
const porCat=(...c)=>Object.entries(D.itens).filter(([,t])=>c.includes(t.c)).map(([i,t])=>linha(i,t.n,`${t.d} Vende por ${t.v}.${t.e?` Energia ${t.e}.`:""}`));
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
  txt("Vida e desmaio","Monstros tiram vida. Comer e dormir recuperam. Se a vida acabar, você volta para a entrada da caverna e perde 10% das moedas (no máximo 1000)."),
  txt("Coleção","A aba Coleção do Menu mostra tudo que você já conseguiu e o que ainda falta."),
  txt("Multiplayer",`Até ${D.maxon} jogadores online por fazenda. Mande o link que aparece em Menu > Jogadores.`)],
 Plantas:()=>Object.entries(D.culturas).map(([i,c])=>linha(i,c[0],`${ests(c[5])}. Cresce em ${c[1]} dias regados${c[6]?`, depois dá de novo a cada ${c[6]}`:""}. Semente ${c[2]}, vende por ${c[3]}. Energia ${c[4]}.`)),
 Peixes:()=>Object.entries(D.peixes).map(([i,p])=>linha(i,p[0],`${ests(p[3])}, das ${p[4]}:00 às ${p[5]%24}:00. ${p[6]>=20?"Comum":p[6]>=10?"Incomum":p[6]>1?"Raro":"Lendário"}. Vende por ${p[1]}. Energia ${p[2]}.`)),
 Personagens:()=>Object.values(D.npcs).map(n=>linha(rosto(n.vis),n.n,`${n.o}. Ama: ${nomes(n.gosta)}. Não gosta: ${nomes(n.odeia)}. Onde fica: ${n.rota.map(([a,X,Y])=>`${a}:00 ${lugar(X,Y)}`).join(", ")}. Com 3 corações dá ${n.premio[1]}x ${D.itens[n.premio[0]].n.toLowerCase()}.`)),
 Caverna:()=>[txt("Como funciona",`A caverna tem ${D.andares} andares e muda toda vez que você entra. Quebre pedras ou vença monstros até a escada aparecer. A escada com luz, no meio do andar, leva de volta para fora.`),txt("Elevador","A cada 5 andares visitados, a entrada passa a levar direto até lá."),txt("Bomba","Quebra todas as pedras em volta e tira 80 de vida dos monstros. Feita com 2 carvões e 1 minério de ferro."),
  ...D.biomas.map(([n,b],k)=>txt(`${b} (andares ${n} a ${(D.biomas[k+1]?.[0]||D.andares+1)-1})`,"Monstros: "+Object.values(D.monstros).filter(m=>m[4]<(D.biomas[k+1]?.[0]||999)&&m[5]>=n).map(m=>m[0]).join(", ")+".")),
  txt("Minérios","Cobre desde o começo, ferro do andar 20, ouro do 45 e irídio do 75."),...Object.entries(D.baus).map(([n,[i,q]])=>linha(i,`Baú do andar ${n}`,`${q}x ${D.itens[i].n}. Uma vez por jogador.`))],
 Monstros:()=>Object.entries(D.monstros).map(([k,m])=>linha(imgDe(monstro(k,0)),m[0],`Andares ${m[4]} a ${m[5]}. Vida ${m[1]}, dano ${m[2]}. Deixa: ${m[6].map(([i,c])=>D.itens[i].n.toLowerCase()+" ("+Math.round(c*100)+"%)").join(", ")}.`)),
 Animais:()=>[txt("Como cuidar","Compre animais e feno no Rancho da Cida. No pasto, ao lado da sua casa, use qualquer item perto do animal: ele come o feno, e no dia seguinte você recolhe o produto. Com 20 carinhos, ele dá 2 por dia."),...Object.entries(D.animais).map(([k,a])=>linha(imgDe(bicho(k,0)),a[0],`Custa ${a[1]}. Dá ${D.itens[a[2]].n.toLowerCase()}, que vale ${D.itens[a[2]].v}.`))],
 "Máquinas":()=>[txt("Como usar","Fabrique no Menu, coloque na terra da fazenda e use segurando o ingrediente. Quando aparecer o balão com o item, use de novo para recolher. A picareta tira a máquina do lugar."),...Object.entries(D.maquinas).map(([i,m])=>{const e=Object.entries(m[3]);return linha(i,m[0],m[1]+" "+(e.length>6?`Leva ${e[0][1][3]/1200} dias. Vende por 2x mais 40 na conserveira e por 3x no barril.`:e.map(([a,[q,,s,t]])=>`${a?q+" "+D.itens[a].n.toLowerCase()+" → ":""}${D.itens[s].n.toLowerCase()} (${t>=1200?t/1200+" dias":t/60+" h"})`).join("; ")+"."))})],
 "Árvores":()=>[txt("Como plantar",`Compre a muda na Loja da Jurema e coloque na terra da fazenda. Cresce em ${D.diasarv} dias sem água e dá 1 fruta por dia na estação certa, guardando até 3.`),...Object.entries(D.frutiferas).map(([i,a])=>linha(i,a[0],`${ests(a[4])}. Muda ${a[1]}, fruta vende por ${a[2]}. Energia ${a[3]}.`))],
 Minerais:()=>porCat("Mineral"),Artefatos:()=>porCat("Artefato"),Artesanais:()=>porCat("Artesanal"),
 Receitas:()=>Object.entries(D.receitas).map(([i,r])=>linha(i,D.itens[i].n,`${Object.entries(r).map(([k,q])=>q+" "+D.itens[k].n.toLowerCase()).join(" + ")}. Vende por ${D.itens[i].v}.${D.itens[i].e?` Energia ${D.itens[i].e}.`:""} ${D.itens[i].d}`)),
 Ferramentas:()=>[...Object.keys(D.ferramentas).map(i=>linha(i,D.itens[i].n,D.itens[i].d)),...D.melhorias.map((m,k)=>linha(m[0],"Nível "+D.niveis[k+1].toLowerCase(),`${m[1]} ${D.itens[m[0]].n.toLowerCase()} e ${m[2]} moedas na Ferraria.`))],
 Itens:()=>porCat("Material","Comida"),
 Lugares:()=>[txt("Fazenda (noroeste)","Sua casa, a caixa de vendas e a única terra onde dá para plantar."),txt("Pasto (norte da fazenda)","Onde ficam os animais, ao lado da caixa de vendas."),txt("Vila (nordeste)","Loja de sementes, Ferraria, Padaria, Rancho, a praça e as casas dos moradores."),txt("Lago (centro-sul)","Pesca no píer ou na margem. A areia tem conchas."),txt("Floresta (sudoeste)","Árvores que voltam a crescer e coisas para catar no chão, que mudam com a estação."),txt("Mina (sudeste)","Pedras e minérios sem monstros. As rochas voltam toda manhã. Lá dentro fica a entrada da caverna profunda.")]};
function wiki(){const lista=h("div"),b=h("div",{id:"subs"}),q=h("input",{type:"search",placeholder:"Procurar na Wiki","aria-label":"Procurar na Wiki"});
 const lim=s=>s.normalize("NFD").replace(/[\u0300-\u036f]/g,"").toLowerCase();
 const ver=()=>{const p=lim(q.value.trim());[...b.children].forEach(e=>e.setAttribute("aria-pressed",!p&&e.textContent==sub));
  if(!p)return lista.replaceChildren(...WIKI[sub]());
  const r=[];for(const s in WIKI){const a=WIKI[s]().filter(e=>lim(e.textContent).includes(p));if(a.length)r.push(h("h3",{},s),...a)}
  lista.replaceChildren(...(r.length?r:[h("p",{},"Nada encontrado. Tente outra palavra.")]))};
 b.append(...Object.keys(WIKI).map(s=>h("button",{onclick(){sub=s;q.value="";ver()}},s)));q.oninput=ver;ver();return[h("h2",{},"Wiki do Vale"),q,b,lista]}

// ---------------------------------------------------------------- controles
const relogio=()=>performance.now();
const tec={},eixo={x:0,y:0};
const livre=()=>dentro&&!painel&&$("chatf").hidden&&$("sono").hidden;
function mandaPos(){const s=x.toFixed(2)+","+y.toFixed(2)+dir;if(s!=mandou&&dentro){mandou=s;envia({t:"mov",x:+x.toFixed(3),y:+y.toFixed(3),d:dir})}}
function agir(a,b){if(!livre()||!M)return;if(!$("falacx").hidden){fecharFala();return}golpe=performance.now();
 if(a==null){const v=[[0,1],[-1,0],[1,0],[0,-1]][dir],k=Math.floor(x)+","+Math.floor(y),s=AND?null:M.solo[k];
  if(objs()[k]?.k=="col"||s?.c&&s.d>=D.culturas[s.c][1]){a=Math.floor(x);b=Math.floor(y)}else{a=Math.floor(x+v[0]);b=Math.floor(y+v[1])}}
 else if(a!=Math.floor(x)||b!=Math.floor(y)){const dx=a+.5-x,dy=b+.5-y;dir=Math.abs(dx)>Math.abs(dy)?(dx>0?2:1):(dy>0?0:3)}
 mandaPos();if(!AND&&!pesca){const i=M.bichos.findIndex((_,i)=>{const p=posBicho(i,relogio());return Math.hypot(p.x-a-.5,p.y-b-.7)<1.1});if(i>=0)return envia({t:"cuidar",i})}
 if(a>=0&&b>=0&&a<W&&b<H)envia({t:"agir",x:a,y:b,i:sel})}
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
 for(const o of[...Object.values(js),...Object.values(ns),...Object.values(mons)]){const f=Math.min(1,dt*9),ax=o.X-o.x,ay=o.Y-o.y;o.m=Math.hypot(ax,ay)>.03;if(Math.hypot(ax,ay)>5){o.x=o.X;o.y=o.Y}else{o.x+=ax*f;o.y+=ay*f}}
 const MW=mapa()[0].length,MH=mapa().length;const lim=(v,n,m)=>m<n?(m-n)/2:Math.max(0,Math.min(m-n,v)),cx=Math.round(lim(x*T-vw/2,vw,MW*T)*z)/z,cy=Math.round(lim(y*T-va/2,va,MH*T)*z)/z;cam={x:cx,y:cy,z,r};
 g.setTransform(1,0,0,1,0,0);g.fillStyle="#1c1424";g.fillRect(0,0,w,a);const tr=t-tremor<220?Math.sin(t/12)*2:0;g.setTransform(z,0,0,z,(tr-cx)*z,-cy*z);g.imageSmoothingEnabled=false;
 const e=est();g.drawImage(AND?chaoCav(AND):fazerChao(e),0,0);
 const x0=Math.floor(cx/T)-1,x1=x0+vw/T+3,y0=Math.floor(cy/T)-1,y1=y0+va/T+5;
 const vis_=(X,Y)=>X>=x0-1&&X<=x1&&Y>=y0&&Y<=y1;
 if(!AND){g.fillStyle="rgba(255,255,255,.5)";for(let Y=Math.max(0,y0);Y<Math.min(H,y1);Y++)for(let X=Math.max(0,x0);X<Math.min(W,x1);X++)if(D.mapa[Y][X]=="~"){const f=(t/900+rnd(X,Y)*6)%6;if(f<1)g.fillRect(X*T+3+rnd(Y,X)*6,Y*T+4+rnd(X,Y,2)*8,Math.round(4*Math.sin(f*3.14))+1,1)}
 for(const k in M.solo){const[X,Y]=k.split(",").map(Number);if(!vis_(X,Y))continue;const s=M.solo[k];g.fillStyle=s.a?"#5c3c30":"#94643c";g.fillRect(X*T,Y*T,T,T);g.fillStyle=s.a?"#482c24":"#7c5030";for(let i=2;i<T;i+=4)g.fillRect(X*T+1,Y*T+i,T-2,1)}}
 // alvo
 if(livre()){const v=[[0,1],[-1,0],[1,0],[0,-1]][dir];g.strokeStyle="rgba(255,255,255,.6)";g.lineWidth=1;g.strokeRect(Math.floor(x+v[0])*T+.5,Math.floor(y+v[1])*T+.5,T-1,T-1)}
 const F_=[];const poe=(b,f)=>F_.push([b,f]);
 const sombra=(X,Y,r)=>{g.fillStyle="rgba(30,16,40,.25)";g.beginPath();g.ellipse(X,Y,r,r*.4,0,0,7);g.fill()};
 if(!AND){for(const p of D.predios){const[k,,X,Y,pw,pa]=p;poe(Y+pa-.2,()=>{if(k=="ipe"){sombra(X*T+8,Y*T+13,14);g.drawImage(arvore(e==2?0:e,1),X*T-20,Y*T-56,56,72)}else g.drawImage(predio(p),X*T-4,Y*T-18)})}
 for(const k in M.solo){const s=M.solo[k];if(!s.c)continue;const[X,Y]=k.split(",").map(Number);if(!vis_(X,Y))continue;poe(Y+.75,()=>planta(X*T,Y*T,s.c,s.d,t))}
  M.bichos.forEach((b,i)=>{const p=posBicho(i,t);poe(p.y,()=>{const px=p.x*T,py=p.y*T;sombra(px,py+1,8);g.save();g.translate(px,py);g.scale(p.m,1);g.drawImage(bicho(b.k,Math.floor(t/300+i)%2),-12,-17);g.restore();if(b.prod)balaoItem(D.animais[b.k][2],px,py-20,t)})})}
 else for(const i in mons){const o=mons[i];poe(o.y+.2,()=>{const px=o.x*T,py=o.y*T,v=D.monstros[o.k][7][0]=="morcego"?-6+Math.sin(t/150)*2:0;sombra(px,py+5,6);g.save();if(t-(o.dor||-999)<130)g.filter="brightness(2.2)";g.drawImage(monstro(o.k,Math.floor(t/260+ +i)%2),px-9,py-12+v);g.restore();if(o.hp<1){g.fillStyle="#1c1226";g.fillRect(px-8,py-17+v,16,3);g.fillStyle="#e84848";g.fillRect(px-7,py-16+v,14*o.hp,1)}})}
 for(const k in objs()){const o=objs()[k],[X,Y]=k.split(",").map(Number);if(!vis_(X,Y))continue;const q=t-(o.treme||-999)<200?Math.round(Math.sin(t/20)):0;
  poe(Y+.8,()=>{const px=X*T+q,py=Y*T;if(o.k=="arvore"){sombra(px+8,py+13,10);const v=rnd(X,Y,3);g.drawImage(arvore(e,v>.88?1:v>.8?2:0),px-9,py-28)}
   else if(o.k=="mato"){const G=e==3?["#a8b8a0","#c8d4c0"]:e==2?["#a87c30","#c89c48"]:["#3c8438","#5ca84c"];for(let i=0;i<7;i++){g.fillStyle=G[i&1];g.fillRect(px+2+i*2,py+6+(i*5%4),1,9-(i*5%4))}}
   else if(o.k=="col"){sombra(px+8,py+13,5);g.drawImage(icone(o.i),px+1,py+Math.round(Math.sin(t/400+X)))}
   else if(o.k=="bau"){g.drawImage(extra(o.k),px,py);if(eu.baus?.includes(AND?.n)){g.fillStyle="rgba(20,10,30,.45)";g.fillRect(px+1,py+3,14,12)}}
   else if(o.k=="escada"||o.k=="saida")g.drawImage(extra(o.k),px,py)
   else if(o.k=="frutifera"){const f=Math.min(1,o.d/D.diasarv);sombra(px+8,py+13,4+6*f);const w=34*(.35+.65*f),q=44*(.35+.65*f);g.drawImage(arvore(e,0),px+8-w/2,py+15-q,w,q);for(let i=0;i<o.pr;i++)g.drawImage(icone(o.i),px-7+i*10,py-22+(i&1)*7,10,10)}
   else if(D.maquinas[o.k]){sombra(px+8,py+14,7);const v=o.i&&o.pronto>agora()?Math.sin(t/90)*.5:0;g.drawImage(icone(o.k),px,py-2+v,16,17-v);if(o.i&&o.pronto<=agora())balaoItem(o.i,px+8,py-3,t)}
   else if(o.k=="irrigador"){sombra(px+8,py+14,6);g.drawImage(icone("irrigador"),px+1,py+1)}
   else{sombra(px+8,py+14,7);g.drawImage(rocha(o.k),px,py)}})}
 const boneco=(v,X,Y,d,m,nome,o)=>poe(Y,()=>{const px=Math.round(X*T*z)/z,py=Math.round(Y*T*z)/z;sombra(px,py+4,6);const q=m?Math.floor(t/130)%4:0;
  const it=o.it&&D.itens[o.it],des=it&&(()=>{const ba=o.golpe&&t-o.golpe<180?1:0,s=d==1?-1:1;g.save();g.translate(px+(d==1?-6:6)+(d==2?ba*3:d==1?-ba*3:0),py-7+(d==0?ba*4:d==3?-ba*3:0));g.scale(s,1);g.rotate(ba*.7);g.drawImage(icone(o.it),-5,-6,11,11);g.restore()});
  if(d==3)des&&des();g.drawImage(gente(v,d,q),px-8,py-19);if(d!=3)des&&des();
  if(o.p){g.strokeStyle="#fff";g.lineWidth=.5;const f=[[0,1.6],[-1.6,0],[1.6,0],[0,-1.6]][d];g.beginPath();g.moveTo(px+6,py-12);g.quadraticCurveTo(px+f[0]*8,py-16,px+f[0]*T,py+f[1]*T);g.stroke();g.fillStyle="#e04038";g.fillRect(px+f[0]*T-1,py+f[1]*T-1+Math.sin(t/200),3,3)}});
 const nomes_=[];
 for(const i in js){if(i==id)continue;const j=js[i],q=quem[i];if(!q||q.dorme||j.an!=(AND?.n||0))continue;boneco(visual(q.vis),j.x,j.y,j.d,j.m,q.n,j);nomes_.push([q.n,j.x,j.y,i])}
 boneco(visual(quem[id]?.vis||vis),x,y,dir,anda,"",{it:sel,golpe,p:pesca});nomes_.push(["",x,y,id]);
 if(!AND)Object.values(D.npcs).forEach((n,k)=>{const o=ns[k];if(o){boneco(n.vis,o.x,o.y,o.d,o.m,n.n,{});nomes_.push([n.n,o.x,o.y])}});
 F_.sort((p,q)=>p[0]-q[0]).forEach(f=>f[1]());
 bums=bums.filter(b=>t-b.t<450);for(const b of bums){const f=(t-b.t)/450;g.globalAlpha=1-f;bola(g,Math.round(b.x*T+8),Math.round(b.y*T+8),Math.round(46*Math.sqrt(f))+1,f<.4?"#fff0a0":"#f08030");g.globalAlpha=1}
 // luz
 const cave=AND||y>32&&x>53,min=M.h,esc=Math.max(cave?.45:0,min<18*60?0:Math.min(.68,(min-18*60)/240*.68),M.clima=="chuva"?.18:0);
 if(esc>0){const lw=Math.ceil(vw/2)+1,la=Math.ceil(va/2)+1;if(luz.width!=lw||luz.height!=la){luz.width=lw;luz.height=la}lg.globalCompositeOperation="source-over";lg.clearRect(0,0,lw,la);lg.fillStyle=`rgba(22,16,62,${esc})`;lg.fillRect(0,0,lw,la);lg.globalCompositeOperation="destination-out";
  const br=(X,Y,R)=>{const q=lg.createRadialGradient(X,Y,0,X,Y,R);q.addColorStop(0,"rgba(0,0,0,.8)");q.addColorStop(1,"rgba(0,0,0,0)");lg.fillStyle=q;lg.fillRect(X-R,Y-R,R*2,R*2)};
  if(esc>.2){br((x*T-cx)/2,(y*T-8-cy)/2,34);for(const i in js)if(i!=id&&js[i].an==(AND?.n||0))br((js[i].x*T-cx)/2,(js[i].y*T-8-cy)/2,30);if(!AND&&min>18*60)for(const p of D.predios)if(p[4]>3)br(((p[2]+p[4]/2)*T-cx)/2,((p[3]+p[5])*T-8-cy)/2,38)}
  g.imageSmoothingEnabled=true;g.drawImage(luz,cx,cy,lw*2,la*2);g.imageSmoothingEnabled=false}
 if(M.clima!="sol"&&!cave){const nv=M.clima=="neve";g.fillStyle=nv?"rgba(255,255,255,.85)":"rgba(170,205,240,.55)";for(let i=0;i<110;i++){const v=nv?22:210,X=(rnd(i,1)*vw+t/1000*(nv?8:-30)+(nv?Math.sin(t/700+i)*6:0))%vw,Y=(rnd(1,i)*va+t/1000*v*(.7+rnd(i,i)*.6))%va;g.fillRect(cx+(X+vw)%vw,cy+Y,1,nv?1:6)}}
 // textos em resolução cheia
 g.setTransform(1,0,0,1,0,0);g.textAlign="center";const tm=12*r;g.lineJoin="round";
 for(const[n,X,Y,i]of nomes_){const px=(X*T-cx)*z,py=(Y*T-21-cy)*z;const pe=Math.hypot(X-x,Y-y)<6;g.font=`700 ${tm}px "Trebuchet MS",sans-serif`;
  if(n&&pe){g.strokeStyle="#2b1d33";g.lineWidth=3*r;g.strokeText(n,px,py);g.fillStyle=i?"#fff":"#ffe08a";g.fillText(n,px,py)}
  const b=i&&balao[i];if(b&&b.ate>t){const s=b.m.length>34?b.m.slice(0,33)+"…":b.m,bw=g.measureText(s).width+14*r;g.fillStyle="#fbeed0";g.fillRect(px-bw/2,py-tm*2.6,bw,tm*1.6);g.strokeStyle="#6b3f2e";g.lineWidth=2*r;g.strokeRect(px-bw/2,py-tm*2.6,bw,tm*1.6);g.fillStyle="#3b2433";g.fillText(s,px,py-tm*1.45)}}
 if(pesca?.mordeu){g.font=`900 ${44*r}px "Trebuchet MS",sans-serif`;g.strokeStyle="#2b1d33";g.lineWidth=8*r;g.fillStyle="#ffd428";const px=(x*T-cx)*z,py=(y*T-24-cy)*z+Math.sin(t/60)*3*r;g.strokeText("!",px,py);g.fillText("!",px,py)}
}
function balaoItem(i,X,Y,t){Y+=Math.sin(t/300);g.fillStyle="#6b3f2e";g.fillRect(X-8,Y-16,16,15);g.fillStyle="#fbeed0";g.fillRect(X-7,Y-15,14,13);g.drawImage(icone(i),X-6,Y-15,12,12)}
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
    "npcs": NPCS, "frutiferas": FRUTIFERAS, "diasarv": DIAS_ARVORE, "animais": ANIMAIS, "pasto": PASTO, "maxani": MAX_ANIMAIS,
    "maquinas": MAQUINAS, "monstros": MONSTROS, "biomas": BIOMAS, "andares": ANDARES, "baus": BAUS, "golpe": GOLPE, "coleta": COLETA, "estacoes": ESTACOES, "dias": DIAS_ESTACAO, "vel": VEL, "maxon": MAX_ONLINE,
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
        for t in list(RECEITAS) + [i for r in RECEITAS.values() for i in r] + [i for l in COLETA for i in l] + \
                [i for m in MAQUINAS.values() for k, v in m[3].items() for i in (k or v[2], v[2])] + \
                [d[0] for m in MONSTROS.values() for d in m[6]] + [b[0] for b in BAUS.values()] + [i for n in NPCS.values() for i in n["gosta"] + n["odeia"] + [n["premio"][0]]]:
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
        # frutífera, máquina, animal
        a.p["x"], a.p["y"], f.obj, f.solo = 10.5, 10.5, {}, {}
        a.p["inv"] = {"m_manga": 1, "fornalha": 1, "cobre": 5, "carvao": 1, "geodo": 1}
        agir(a, 10, 11, "m_manga"), agir(a, 11, 10, "fornalha"), agir(a, 11, 10, "cobre")
        assert "cobre" not in a.p["inv"] and "carvao" not in a.p["inv"]
        recusa(agir, a, 11, 10, "picareta")
        f.dia, f.obj["10,11"]["d"] = 70, DIAS_ARVORE
        f.novo_dia()
        f.obj = {k: v for k, v in f.obj.items() if k in ("10,11", "11,10")}
        a.p["x"], a.p["y"] = 10.5, 10.5
        agir(a, 10, 11, "enxada"), agir(a, 11, 10, "enxada")
        assert a.p["inv"]["manga"] == 1 and a.p["inv"]["barra_cobre"] == 1
        a.p.update(x=39.5, y=27.5, ouro=1000)
        a.receber({"t": "animal", "k": "galinha"}), a.receber({"t": "comprar", "l": "rancho", "i": "feno", "q": 1})
        recusa(a.receber, {"t": "cuidar", "i": 0})
        a.p["x"], a.p["y"] = 20.5, 8.5
        a.receber({"t": "cuidar", "i": 0})
        f.novo_dia()
        a.p["x"], a.p["y"] = 20.5, 8.5
        a.receber({"t": "cuidar", "i": 0})
        assert a.p["inv"]["ovo"] == 1
        a.p["x"], a.p["y"] = 52.5, 11.5
        a.receber({"t": "geodo"})
        assert "geodo" not in a.p["inv"]
        # caverna: todos os andares nascem jogáveis; elevador, luta, bomba, escada, baú e desmaio
        for n in range(1, ANDARES + 1):
            an = Andar(n)
            cx, cy = map(int, an.ini)
            assert not bloqueado(an.obj, cx, cy, an.mapa) and an.mon and (n in BAUS) == any(
                o["k"] == "bau" for o in an.obj.values())
        a.p["x"], a.p["y"] = BOCA
        recusa(a.receber, {"t": "descer", "n": 5})
        a.receber({"t": "descer", "n": 1})
        an = a.andar
        cx, cy = map(int, an.ini)
        an.mon = {1: {"k": "gosma_verde", "hp": 24, "x": cx + 1.5, "y": cy + .5, "bate": 0}}
        f.tique(.1)
        assert a.p["vida"] < 100 or an.mon[1]["x"] < cx + 1.5
        an.mon[1].update(x=cx + 1.5, hp=5)
        agir(a, cx + 1, cy, "espada")
        assert not an.mon
        an.obj = {chave(cx + 1, cy): {"k": "pedra", "hp": 3}}
        a.p["inv"]["bomba"] = 1
        agir(a, cx, cy, "bomba")
        assert an.obj[chave(cx + 1, cy)]["k"] == "escada", "sem pedras, a escada tem que aparecer"
        agir(a, cx + 1, cy, "espada")
        assert a.andar.n == 2 and a.p["fundo"] == 2
        a.ir_andar(10)
        a.andar.obj[chave(cx + 1, cy)] = {"k": "bau"}
        agir(a, cx + 1, cy, "espada")
        assert a.p["inv"]["bomba"] == 5
        recusa(agir, a, cx + 1, cy, "espada")
        a.ferir(999)
        assert a.andar is None and a.p["vida"] == 50 and (a.p["x"], a.p["y"]) == BOCA
        # amizade: um presente por dia; prêmio uma vez só
        f.minuto = DIA_INI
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
