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
"""Busca de cidades (geocodificação) dentro da política de uso do Nominatim.

https://operations.osmfoundation.org/policies/nominatim/

- Envia somente cidade, estado e país (consulta estruturada). Nunca nome, data,
  hora, endereço ou qualquer outro dado do usuário.
- No máximo 1 requisição por segundo para todo o processo (trava global, uma
  requisição por vez). O serviço deve rodar com UMA réplica e UM worker.
- Cache em memória das respostas (inclusive de "não encontrado").
- User-Agent próprio que identifica a aplicação; provedor configurável.
- Atribuição ao OpenStreetMap devolvida junto com o resultado.
- Nada da consulta é gravado em log.
"""

from __future__ import annotations

import os
import re
import threading
import time
import unicodedata
from collections import OrderedDict

import requests

VERSAO = "1.1.1"
CODIGO_FONTE = os.getenv("SOURCE_CODE_URL", "https://github.com/maricentomo/astro-ia-mcp").strip()

NOMINATIM_PUBLICO = "https://nominatim.openstreetmap.org/search"
GEOCODER_URL = os.getenv("GEOCODER_URL", NOMINATIM_PUBLICO).strip()
GEOCODER_USER_AGENT = os.getenv(
    "GEOCODER_USER_AGENT", f"AstroIA-MCP/{VERSAO} (+{CODIGO_FONTE})"
).strip()
GEOCODER_EMAIL = os.getenv("GEOCODER_EMAIL", "").strip()  # contato opcional aceito pelo Nominatim
GEOCODER_ATRIBUICAO = os.getenv(
    "GEOCODER_ATTRIBUTION",
    "Localização: dados © colaboradores do OpenStreetMap, licença ODbL "
    "(https://www.openstreetmap.org/copyright), pesquisa via Nominatim.",
).strip()

_intervalo = float(os.getenv("GEOCODER_MIN_INTERVAL", "1.0"))
# No Nominatim público o limite é de 1 requisição por segundo: nunca menos que isso.
GEOCODER_MIN_INTERVAL = max(_intervalo, 1.0) if "nominatim.openstreetmap.org" in GEOCODER_URL else max(_intervalo, 0.0)
CACHE_TTL = float(os.getenv("GEOCODER_CACHE_TTL", str(30 * 24 * 3600)))      # 30 dias
CACHE_TTL_NAO_ENCONTRADO = float(os.getenv("GEOCODER_CACHE_TTL_MISS", str(24 * 3600)))  # 1 dia
CACHE_MAX = int(os.getenv("GEOCODER_CACHE_MAX", "5000"))
ESPERA_MAXIMA = float(os.getenv("GEOCODER_MAX_WAIT", "30"))
TAMANHO_MAXIMO = 80

# Só letras, espaços e pontuação comum de nomes de lugar. Sem dígitos, @, barras etc.,
# para que um endereço, telefone ou e-mail nunca seja enviado ao provedor.
_PERMITIDO = re.compile(r"^[^\W\d_]+(?:[ '’.\-(),][^\W\d_]*)*$", re.UNICODE)


class ErroDeLocal(ValueError):
    """Local inválido, não encontrado ou provedor indisponível."""


_cache: OrderedDict[tuple, tuple[float, dict | None]] = OrderedDict()
_cache_trava = threading.Lock()
_rede_trava = threading.Lock()   # uma requisição por vez, para todo o processo
_ultima_requisicao = 0.0


def _limpar_campo(valor: str | None, campo: str, obrigatorio: bool = False) -> str:
    """campo: "cidade", "estado" ou "país"."""
    valor = " ".join((valor or "").split())
    if not valor:
        if obrigatorio:
            raise ErroDeLocal(f"Informe o nome da {campo}." if campo == "cidade" else f"Informe o nome do {campo}.")
        return ""
    if len(valor) > TAMANHO_MAXIMO:
        raise ErroDeLocal(f"Nome de {campo} muito longo. Informe apenas o nome, sem endereço.")
    if not _PERMITIDO.match(valor):
        raise ErroDeLocal(
            f"Nome de {campo} inválido. Informe apenas os nomes da cidade, do estado e do país, "
            "sem números, endereço ou outros dados."
        )
    return valor


def _chave(cidade: str, estado: str, pais: str) -> tuple:
    def norm(s: str) -> str:
        s = unicodedata.normalize("NFKD", s.casefold())
        return "".join(c for c in s if not unicodedata.combining(c))
    return (norm(cidade), norm(estado), norm(pais))


def _ler_cache(chave: tuple):
    with _cache_trava:
        item = _cache.get(chave)
        if item is None:
            return False, None
        expira, valor = item
        if expira < time.monotonic():
            del _cache[chave]
            return False, None
        _cache.move_to_end(chave)
        return True, valor


def _gravar_cache(chave: tuple, valor: dict | None) -> None:
    ttl = CACHE_TTL if valor is not None else CACHE_TTL_NAO_ENCONTRADO
    with _cache_trava:
        _cache[chave] = (time.monotonic() + ttl, valor)
        _cache.move_to_end(chave)
        while len(_cache) > CACHE_MAX:
            _cache.popitem(last=False)


def _consultar_provedor(cidade: str, estado: str, pais: str) -> dict | None:
    global _ultima_requisicao
    params = {"city": cidade, "format": "jsonv2", "limit": 1, "accept-language": "pt-BR"}
    if estado:
        params["state"] = estado
    if pais:
        params["country"] = pais
    if GEOCODER_EMAIL:
        params["email"] = GEOCODER_EMAIL

    espera = GEOCODER_MIN_INTERVAL - (time.monotonic() - _ultima_requisicao)
    if espera > 0:
        time.sleep(espera)
    try:
        r = requests.get(GEOCODER_URL, params=params, headers={"User-Agent": GEOCODER_USER_AGENT}, timeout=15)
    except requests.RequestException as e:
        raise ErroDeLocal("O serviço de localização não respondeu. Tente novamente em instantes.") from e
    finally:
        _ultima_requisicao = time.monotonic()

    if r.status_code in (403, 429):
        raise ErroDeLocal("O serviço de localização está limitando as consultas agora. Tente novamente mais tarde.")
    if r.status_code != 200:
        raise ErroDeLocal("O serviço de localização está indisponível. Tente novamente em instantes.")
    try:
        dados = r.json()
    except ValueError as e:
        raise ErroDeLocal("Resposta inválida do serviço de localização.") from e
    if not dados:
        return None
    item = dados[0]
    return {
        "descricao": item.get("display_name") or ", ".join(p for p in (cidade, estado, pais) if p),
        "latitude": float(item["lat"]),
        "longitude": float(item["lon"]),
    }


def localizar(cidade: str, estado: str | None = None, pais: str | None = None) -> dict:
    """Devolve {descricao, latitude, longitude, atribuicao} para cidade/estado/país."""
    cidade = _limpar_campo(cidade, "cidade", obrigatorio=True)
    estado = _limpar_campo(estado, "estado")
    pais = _limpar_campo(pais, "país")
    chave = _chave(cidade, estado, pais)

    achou, valor = _ler_cache(chave)
    if not achou:
        if not _rede_trava.acquire(timeout=ESPERA_MAXIMA):
            raise ErroDeLocal("Muitas consultas de localização ao mesmo tempo. Tente novamente em instantes.")
        try:
            achou, valor = _ler_cache(chave)  # outra chamada pode ter buscado enquanto esperávamos
            if not achou:
                valor = _consultar_provedor(cidade, estado, pais)
                _gravar_cache(chave, valor)
        finally:
            _rede_trava.release()

    if valor is None:
        # Sem repetir o nome do lugar: a mensagem de erro pode ir para logs.
        raise ErroDeLocal("Local não encontrado. Confira a grafia da cidade, do estado e do país.")
    return {**valor, "atribuicao": GEOCODER_ATRIBUICAO}
