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
"""Servidor MCP do Astro IA (Portal Urano).

Uma única ferramenta de leitura: calcular_mapa_natal.
Transporte: Streamable HTTP em /mcp. Sem login (auth "none"). Não guarda dados.
Código-fonte (GNU AGPL v3): veja SOURCE_CODE_URL / README.md.
"""

from __future__ import annotations

import logging
import os
import traceback
from typing import Annotated, Any

import uvicorn
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import Field
from starlette.requests import Request
from starlette.responses import JSONResponse, PlainTextResponse

from astro import ErroDeEntrada, calcular_mapa
from geocoder import CODIGO_FONTE, GEOCODER_ATRIBUICAO, VERSAO

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("astro-ia-mcp")

LICENCA = "GNU AGPL v3 (AGPL-3.0-only)"
AVISO_FONTE = (
    f"Software livre sob a {LICENCA}. Código-fonte desta versão ({VERSAO}): {CODIGO_FONTE}"
)
SOBRE = {
    "nome": "Astro IA – servidor MCP de cálculo (Portal Urano)",
    "versao": VERSAO,
    "licenca": LICENCA,
    "codigo_fonte": CODIGO_FONTE,
    "creditos": [
        "Swiss Ephemeris, Copyright (C) 1997-2021 Astrodienst AG, Switzerland (GNU AGPL).",
        GEOCODER_ATRIBUICAO,
        "Fusos horários: timezonefinder (dados de timezone-boundary-builder, © colaboradores do OpenStreetMap, ODbL).",
    ],
}

server = MCPServer(
    name="astro-ia-portal-urano",
    title="Astro IA - por Portal Urano",
    instructions=(
        "Calcula mapas natais com Swiss Ephemeris, zodíaco tropical e casas Topocêntricas. "
        "Devolve posições, casas, ângulos, aspectos e pontuações; a interpretação é feita pelo Astro IA. "
        f"{AVISO_FONTE}. A localização vem do OpenStreetMap (ODbL) via Nominatim."
    ),
    website_url="https://portalurano.com.br",
    version=VERSAO,
)


@server.tool(
    name="calcular_mapa_natal",
    title="Calcular mapa natal",
    description=(
        "Use quando o usuário informar data, hora e local de nascimento e quiser o mapa astral (mapa natal). "
        "Calcula com Swiss Ephemeris, zodíaco tropical e casas Topocêntricas: Sol a Plutão, Quíron, Lilith média, "
        "Nodo Norte e Sul (verdadeiros), Parte da Fortuna, Ascendente, Meio do Céu, Descendente, Fundo do Céu, "
        "as 12 cúspides, aspectos com os orbes do Astro IA, pontuação de elementos e modalidades e signos "
        "interceptados ou duplicados. Não pede nome, não guarda os dados e não gera interpretação. "
        "Envie em cidade, estado e país apenas os nomes dos lugares, nunca endereço ou outros dados pessoais. "
        "Se o local devolvido não for o esperado, confirme com o usuário e chame de novo com estado e país. "
        "Ao citar o local encontrado, mencione a atribuição do OpenStreetMap que vem no resultado. "
        f"{AVISO_FONTE}."
    ),
    annotations=ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=True),
    structured_output=True,
)
def calcular_mapa_natal(
    data: Annotated[str, Field(description="Data de nascimento no formato DD/MM/AAAA, por exemplo 25/03/1985.")],
    hora: Annotated[str, Field(description="Hora local de nascimento no formato HH:MM (24 horas), por exemplo 14:30.")],
    cidade: Annotated[str, Field(description="Somente o nome da cidade de nascimento, por exemplo Campinas.", max_length=80)],
    estado: Annotated[str | None, Field(description="Somente o nome ou a sigla do estado, por exemplo SP.", max_length=80)] = None,
    pais: Annotated[str, Field(description="Somente o nome do país. Padrão: Brasil.", max_length=80)] = "Brasil",
) -> dict[str, Any]:
    try:
        resultado = calcular_mapa(data=data, hora=hora, cidade=cidade, estado=estado, pais=pais)
    except ErroDeEntrada as e:
        # Erro de dado do usuário: a mensagem volta para o ChatGPT pedir a correção.
        raise ToolError(str(e)) from e
    except Exception as e:
        # Só o tipo do erro e onde ocorreu: nenhum dado de nascimento ou local no log.
        quadro = traceback.extract_tb(e.__traceback__)[-1]
        log.error("Falha no cálculo: %s em %s:%s", type(e).__name__, os.path.basename(quadro.filename), quadro.lineno)
        raise ToolError("Não foi possível calcular o mapa agora. Tente novamente em instantes.") from None
    resultado["sobre"] = SOBRE
    return resultado


@server.custom_route("/", methods=["GET"], include_in_schema=False)
async def raiz(_: Request) -> JSONResponse:
    return JSONResponse({
        **SOBRE,
        "endpoints": {"mcp": "/mcp", "saude": "/health"},
        "aviso": AVISO_FONTE,
    })


@server.custom_route("/health", methods=["GET"], include_in_schema=False)
async def health(_: Request) -> JSONResponse:
    return JSONResponse({"status": "ok", "versao": VERSAO})


# Código de verificação de domínio da OpenAI para mcp.portalurano.com.br.
# É público por natureza (a OpenAI o lê nesta URL). Quem publicar outra instância
# deste código num domínio próprio deve definir OPENAI_APPS_CHALLENGE com o seu código.
OPENAI_APPS_CHALLENGE_PADRAO = "nPRHe8ApgrZztM1lGCdCelYST4Q9Krr0DXROIVP-FLY"


@server.custom_route("/.well-known/openai-apps-challenge", methods=["GET"], include_in_schema=False)
async def openai_challenge(_: Request) -> PlainTextResponse:
    token = os.getenv("OPENAI_APPS_CHALLENGE", "").strip() or OPENAI_APPS_CHALLENGE_PADRAO
    return PlainTextResponse(token, status_code=200, media_type="text/plain")


app = server.streamable_http_app(json_response=True, stateless_http=True, host="0.0.0.0")

if __name__ == "__main__":
    # Um único processo: o limite de 1 requisição/s ao Nominatim é controlado dentro dele.
    uvicorn.run(app, host="0.0.0.0", port=int(os.getenv("PORT", "8000")), workers=1,
                proxy_headers=True, forwarded_allow_ips="*")
