# Astro IA – servidor MCP de cálculo (Portal Urano)
# Copyright (C) 2026 Mariana Centomo / Portal Urano
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License as published by the
# Free Software Foundation, version 3.
#
# This program is distributed in the hope that it will be useful, but WITHOUT
# ANY WARRANTY; without even the implied warranty of MERCHANTABILITY or FITNESS
# FOR A PARTICULAR PURPOSE. See the GNU Affero General Public License for more
# details. You should have received a copy of the GNU Affero General Public
# License along with this program. If not, see <https://www.gnu.org/licenses/>.
#
# Usa a Swiss Ephemeris, Copyright (C) 1997-2021 Astrodienst AG, Switzerland,
# sob a GNU AGPL (ver THIRD_PARTY_NOTICES.md).
"""Cálculo do mapa natal do Astro IA (Portal Urano).

Mesma base da API do Portal Urano (Swiss Ephemeris, Lilith média, Nodo verdadeiro,
regra de conjunção com a cúspide seguinte), com casas Topocêntricas e os orbes
definidos na habilidade do Astro IA. Não gera interpretação e não guarda dados.
"""

from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path

import pytz
import swisseph as swe
from timezonefinder import TimezoneFinder

from geocoder import ErroDeLocal
from geocoder import localizar as _localizar_cidade

EPHE_DIR = Path(__file__).resolve().parent / "ephemeris"
swe.set_ephe_path(str(EPHE_DIR))

SIGNOS = [
    "Áries", "Touro", "Gêmeos", "Câncer", "Leão", "Virgem",
    "Libra", "Escorpião", "Sagitário", "Capricórnio", "Aquário", "Peixes",
]
ELEMENTO = {
    "Áries": "Fogo", "Leão": "Fogo", "Sagitário": "Fogo",
    "Touro": "Terra", "Virgem": "Terra", "Capricórnio": "Terra",
    "Gêmeos": "Ar", "Libra": "Ar", "Aquário": "Ar",
    "Câncer": "Água", "Escorpião": "Água", "Peixes": "Água",
}
MODALIDADE = {
    "Áries": "Cardinal", "Câncer": "Cardinal", "Libra": "Cardinal", "Capricórnio": "Cardinal",
    "Touro": "Fixo", "Leão": "Fixo", "Escorpião": "Fixo", "Aquário": "Fixo",
    "Gêmeos": "Mutável", "Virgem": "Mutável", "Sagitário": "Mutável", "Peixes": "Mutável",
}

# Lilith: "media" (padrão do Portal Urano) ou "verdadeira". Configurável pelo ambiente.
LILITH_TIPO = os.getenv("LILITH_TIPO", "media").strip().lower()
LILITH_CODIGO = swe.OSCU_APOG if LILITH_TIPO == "verdadeira" else swe.MEAN_APOG

CORPOS = [
    ("Sol", swe.SUN),
    ("Lua", swe.MOON),
    ("Mercúrio", swe.MERCURY),
    ("Vênus", swe.VENUS),
    ("Marte", swe.MARS),
    ("Júpiter", swe.JUPITER),
    ("Saturno", swe.SATURN),
    ("Urano", swe.URANUS),
    ("Netuno", swe.NEPTUNE),
    ("Plutão", swe.PLUTO),
    ("Quíron", swe.CHIRON),
    ("Lilith", LILITH_CODIGO),
    ("Nodo Norte", swe.TRUE_NODE),
]

# Orbes da habilidade do Astro IA: (nome, ângulo, orbe padrão, orbe com Sol/Lua)
ASPECTOS = [
    ("Conjunção", 0, 8, 10),
    ("Oposição", 180, 8, 10),
    ("Quadratura", 90, 6, 8),
    ("Trígono", 120, 6, 8),
    ("Sextil", 60, 5, 6),
    ("Quincúncio", 150, 3, 3),  # aspecto menor, só para configurações como o Yod
]
LUMINARES = {"Sol", "Lua"}
FORA_DA_PONTUACAO = {"Quíron", "Lilith", "Nodo Norte", "Nodo Sul", "Parte da Fortuna"}
PESO_DOIS = {"Sol", "Lua", "Ascendente", "Meio do Céu"}

_tf = TimezoneFinder()


class ErroDeEntrada(ValueError):
    """Dado de nascimento inválido ou local não encontrado."""


# ---------------------------------------------------------------- utilidades
def _signo_grau(longitude: float) -> tuple[str, float]:
    longitude %= 360.0
    return SIGNOS[int(longitude // 30)], longitude % 30


def _formatar_grau(grau_no_signo: float) -> str:
    total_min = int(round(grau_no_signo * 60))
    graus, minutos = divmod(total_min, 60)
    if graus >= 30:  # arredondamento no fim do signo
        graus, minutos = 29, 59
    return f"{graus:02d}°{minutos:02d}'"


def _ponto(nome: str, longitude: float, **extra) -> dict:
    signo, grau = _signo_grau(longitude)
    return {
        "nome": nome,
        "signo": signo,
        "grau": _formatar_grau(grau),
        "grau_decimal": round(grau, 4),
        "longitude": round(longitude % 360.0, 4),
        **extra,
    }


def _distancia(a: float, b: float) -> float:
    d = abs(a - b) % 360.0
    return min(d, 360.0 - d)


def _casa_de(longitude: float, cuspides: list[float]) -> int:
    for i in range(12):
        ini, fim = cuspides[i], cuspides[(i + 1) % 12]
        arco = (fim - ini) % 360.0
        if (longitude - ini) % 360.0 < arco:
            return i + 1
    return 1


# ---------------------------------------------------------------- local e hora
def localizar(cidade: str, estado: str | None, pais: str) -> dict:
    """Só cidade, estado e país vão para o provedor (ver geocoder.py)."""
    try:
        return _localizar_cidade(cidade, estado, pais)
    except ErroDeLocal as e:
        raise ErroDeEntrada(str(e)) from e


def _ler_data_hora(data: str, hora: str) -> datetime:
    data, hora = data.strip(), hora.strip().lower().replace("h", ":").rstrip(":")
    if hora.count(":") == 0:
        hora += ":00"
    for fmt in ("%d/%m/%Y %H:%M", "%Y-%m-%d %H:%M", "%d-%m-%Y %H:%M", "%d.%m.%Y %H:%M"):
        try:
            return datetime.strptime(f"{data} {hora}", fmt)
        except ValueError:
            continue
    raise ErroDeEntrada("Data ou hora em formato inválido. Use data DD/MM/AAAA e hora HH:MM (24 horas).")


# ---------------------------------------------------------------- cálculo
def calcular_mapa(
    data: str,
    hora: str,
    cidade: str = "",
    estado: str | None = None,
    pais: str = "Brasil",
    latitude: float | None = None,
    longitude: float | None = None,
) -> dict:
    local_dt = _ler_data_hora(data, hora)
    if not (1800 <= local_dt.year <= 2399):
        raise ErroDeEntrada("As efemérides disponíveis cobrem os anos de 1800 a 2399.")

    if latitude is not None and longitude is not None:
        if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
            raise ErroDeEntrada("Latitude ou longitude fora do intervalo válido.")
        local = {"descricao": ", ".join(p for p in (cidade, estado, pais) if p) or "Coordenadas informadas",
                 "latitude": latitude, "longitude": longitude}
    else:
        if not cidade.strip():
            raise ErroDeEntrada("Informe a cidade de nascimento (ou latitude e longitude).")
        local = localizar(cidade.strip(), (estado or "").strip() or None, (pais or "").strip())

    lat, lon = local["latitude"], local["longitude"]
    fuso_nome = _tf.timezone_at(lat=lat, lng=lon)
    if not fuso_nome:
        raise ErroDeEntrada("Não foi possível determinar o fuso horário desse local.")
    fuso = pytz.timezone(fuso_nome)
    dt_local = fuso.localize(local_dt)
    dt_ut = dt_local.astimezone(pytz.utc)
    offset_h = dt_local.utcoffset().total_seconds() / 3600

    hora_ut = dt_ut.hour + dt_ut.minute / 60 + dt_ut.second / 3600
    # O caminho das efemérides é guardado por thread no Swiss Ephemeris: definir a cada cálculo.
    swe.set_ephe_path(str(EPHE_DIR))
    jd = swe.julday(dt_ut.year, dt_ut.month, dt_ut.day, hora_ut)

    # Casas Topocêntricas (Polich-Page)
    cuspides_t, ascmc = swe.houses_ex(jd, lat, lon, b"T")
    cuspides = [float(c) for c in cuspides_t[:12]]
    asc, mc = float(ascmc[0]), float(ascmc[1])

    angulos = [
        _ponto("Ascendente", asc, sigla="ASC"),
        _ponto("Meio do Céu", mc, sigla="MC"),
        _ponto("Descendente", asc + 180, sigla="DES"),
        _ponto("Fundo do Céu", mc + 180, sigla="FC"),
    ]

    casas = []
    for i, c in enumerate(cuspides, start=1):
        extra = {"casa": i}
        if i in (1, 4, 7, 10):
            extra["angulo"] = {1: "ASC", 4: "FC", 7: "DES", 10: "MC"}[i]
        casas.append(_ponto(f"Casa {i}", c, **extra))

    # Planetas e pontos
    flags = swe.FLG_SWIEPH | swe.FLG_SPEED
    pontos = []
    for nome, codigo in CORPOS:
        try:
            pos, retflag = swe.calc_ut(jd, codigo, flags)
        except swe.Error as e:
            raise RuntimeError(f"Falha ao calcular {nome}: {e}") from e
        if codigo not in (swe.MEAN_APOG, swe.TRUE_NODE) and not (retflag & swe.FLG_SWIEPH):
            raise RuntimeError(f"Arquivos de efemérides indisponíveis para {nome}.")
        lon_p, vel = float(pos[0]), float(pos[3])
        pontos.append({"nome": nome, "lon": lon_p, "retrogrado": vel < 0})

    nn = next(p for p in pontos if p["nome"] == "Nodo Norte")
    pontos.append({"nome": "Nodo Sul", "lon": (nn["lon"] + 180) % 360, "retrogrado": nn["retrogrado"]})

    # Parte da Fortuna: diurna ASC + Lua − Sol; noturna ASC + Sol − Lua
    sol = next(p["lon"] for p in pontos if p["nome"] == "Sol")
    lua = next(p["lon"] for p in pontos if p["nome"] == "Lua")
    casa_sol = _casa_de(sol, cuspides)
    diurno = casa_sol >= 7
    fortuna = (asc + lua - sol) if diurno else (asc + sol - lua)

    planetas = []
    for p in pontos:
        casa = _casa_de(p["lon"], cuspides)
        prox = casa % 12 + 1
        dist_prox = (cuspides[prox - 1] - p["lon"]) % 360.0
        orbe_cuspide = 8 if prox in (1, 10) else 6
        item = _ponto(p["nome"], p["lon"], casa=casa, retrogrado=p["retrogrado"])
        if p["nome"] not in ("Nodo Norte", "Nodo Sul") and dist_prox <= orbe_cuspide:
            item["conjuncao_cuspide_seguinte"] = {"casa": prox, "distancia": _formatar_grau(dist_prox)}
        planetas.append(item)
    planetas.append(_ponto("Parte da Fortuna", fortuna, casa=_casa_de(fortuna % 360, cuspides),
                           formula="diurna (ASC + Lua − Sol)" if diurno else "noturna (ASC + Sol − Lua)"))

    # Aspectos (posições com precisão total; signo não importa)
    participantes = [(p["nome"], p["longitude"]) for p in planetas if p["nome"] not in ("Parte da Fortuna", "Nodo Sul")]
    participantes += [("Ascendente", asc), ("Meio do Céu", mc)]
    aspectos = []
    for i in range(len(participantes)):
        for j in range(i + 1, len(participantes)):
            (n1, l1), (n2, l2) = participantes[i], participantes[j]
            if {n1, n2} == {"Ascendente", "Meio do Céu"}:
                continue
            d = _distancia(l1, l2)
            for nome_asp, ang, orbe, orbe_lum in ASPECTOS:
                limite = orbe_lum if (n1 in LUMINARES or n2 in LUMINARES) else orbe
                if abs(d - ang) <= limite:
                    s1, s2 = _signo_grau(l1)[0], _signo_grau(l2)[0]
                    dist_signos = abs(SIGNOS.index(s1) - SIGNOS.index(s2)) % 12
                    dist_signos = min(dist_signos, 12 - dist_signos)
                    aspectos.append({
                        "ponto1": n1,
                        "ponto2": n2,
                        "aspecto": nome_asp,
                        "orbe": _formatar_grau(abs(d - ang)),
                        "orbe_decimal": round(abs(d - ang), 3),
                        "fora_de_signo": dist_signos != round(ang / 30),
                        "menor": nome_asp == "Quincúncio",
                    })
                    break
    aspectos.sort(key=lambda a: a["orbe_decimal"])

    # Pontuação de elementos e modalidades (Sol, Lua, ASC, MC = 2; demais = 1)
    elementos = {"Fogo": 0, "Terra": 0, "Ar": 0, "Água": 0}
    modalidades = {"Cardinal": 0, "Fixo": 0, "Mutável": 0}
    contados = [(p["nome"], p["signo"]) for p in planetas if p["nome"] not in FORA_DA_PONTUACAO]
    contados += [("Ascendente", angulos[0]["signo"]), ("Meio do Céu", angulos[1]["signo"])]
    for nome, signo in contados:
        peso = 2 if nome in PESO_DOIS else 1
        elementos[ELEMENTO[signo]] += peso
        modalidades[MODALIDADE[signo]] += peso

    # Signos interceptados e duplicados
    signos_cuspides = [c["signo"] for c in casas]
    interceptados = [s for s in SIGNOS if s not in signos_cuspides]
    duplicados = sorted({s for s in signos_cuspides if signos_cuspides.count(s) > 1}, key=SIGNOS.index)

    return {
        "dados_nascimento": {
            "data": local_dt.strftime("%d/%m/%Y"),
            "hora_local": local_dt.strftime("%H:%M"),
            "local": local["descricao"],
            **({"atribuicao_local": local["atribuicao"]} if local.get("atribuicao") else {}),
            "latitude": round(lat, 4),
            "longitude": round(lon, 4),
            "fuso_horario": fuso_nome,
            "diferenca_utc_horas": offset_h,
            "horario_de_verao": bool(dt_local.dst()),
            "hora_ut": dt_ut.strftime("%d/%m/%Y %H:%M"),
        },
        "metodo": {
            "zodiaco": "Tropical",
            "casas": "Topocêntrico",
            "efemerides": "Swiss Ephemeris",
            "lilith": "Lilith média (Lua Negra média)" if LILITH_CODIGO == swe.MEAN_APOG else "Lilith verdadeira (osculadora)",
            "nodos": "Nodo verdadeiro",
            "regra_cuspide": "Planeta a até 8° do ASC/MC ou 6° das demais cúspides marcado como em conjunção com a casa seguinte; a casa da tabela é a posição original.",
        },
        "angulos": angulos,
        "planetas": planetas,
        "casas": casas,
        "aspectos": aspectos,
        "pontuacao_elementos": elementos,
        "pontuacao_modalidades": modalidades,
        "signos_interceptados": interceptados,
        "signos_duplicados_nas_cuspides": duplicados,
    }
