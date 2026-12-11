# Avisos de terceiros

Este projeto é distribuído sob a **GNU Affero General Public License v3** (arquivo [`LICENSE`](LICENSE)).
Ele inclui ou usa os componentes abaixo, cada um sob a sua própria licença.

## Swiss Ephemeris (incluída: arquivos de efemérides)

- **Arquivos incluídos:** `ephemeris/seas_18.se1`, `ephemeris/semo_18.se1`, `ephemeris/sepl_18.se1`
- **Origem:** repositório oficial da Astrodienst, <https://github.com/aloistr/swisseph/tree/master/ephe>,
  sem modificações (somas SHA-256 no [`README.md`](README.md#reproduzir-esta-versão)).
- **Copyright:** © 1997–2021 Astrodienst AG, Switzerland. Autores: Dieter Koch e Alois Treindl.
- **Licença:** licenciamento duplo da Astrodienst (GNU AGPL ou Swiss Ephemeris Professional License).
  Este projeto adota a **GNU AGPL**, e por isso o projeto inteiro é distribuído sob a AGPL v3.
  O aviso de licença original é preservado em [`licenses/swisseph-LICENSE.txt`](licenses/swisseph-LICENSE.txt).
- Os nomes dos autores e da Astrodienst não são usados para promover este software.

## pyswisseph (dependência instalada via pip)

- Ligação Python para a Swiss Ephemeris, de Stanislas Marquis (astrorigin).
- **Licença:** GNU AGPL v3. <https://github.com/astrorigin/pyswisseph>

## Localização: OpenStreetMap / Nominatim (serviço externo consultado)

- Os nomes de lugar e as coordenadas vêm do **OpenStreetMap**, © colaboradores do OpenStreetMap,
  disponíveis sob a **Open Database License (ODbL) 1.0**: <https://www.openstreetmap.org/copyright>.
- A busca é feita no Nominatim, seguindo a política de uso
  <https://operations.osmfoundation.org/policies/nominatim/> (detalhes no `README.md`).
  A atribuição é devolvida em cada resultado no campo `dados_nascimento.atribuicao_local`.

## Fusos horários: timezonefinder (dependência instalada via pip)

- **Código:** licença MIT, © Jannik Kissinger. <https://github.com/jannikmi/timezonefinder>
- **Dados (`timezonefinder-data`):** derivados de *timezone-boundary-builder*
  (<https://github.com/evansiroky/timezone-boundary-builder>), que contém informações do
  OpenStreetMap, disponíveis sob a **ODbL**: <https://opendatacommons.org/licenses/odbl/1-0/>.

## Demais dependências (instaladas via pip, não incluídas neste repositório)

Versões exatas em [`constraints.txt`](constraints.txt).

| Pacote | Licença |
|---|---|
| mcp, mcp-types (Model Context Protocol Python SDK) | MIT |
| pytz (inclui a base de fusos IANA, domínio público) | MIT |
| requests | Apache-2.0 |
| uvicorn | BSD-3-Clause |
| starlette, sse-starlette | BSD-3-Clause |
| pydantic, pydantic_core | MIT |
| anyio, h11, PyJWT, jsonschema, jsonschema-specifications, referencing, rpds-py, attrs, truststore, urllib3, charset-normalizer, annotated-types, typing-inspection | MIT |
| numpy | BSD-3-Clause (com partes 0BSD, MIT, Zlib, CC0-1.0) |
| idna, click, httpcore2, httpx2, pycparser | BSD-3-Clause |
| cryptography | Apache-2.0 OR BSD-3-Clause |
| flatbuffers, opentelemetry-api | Apache-2.0 |
| python-multipart | Apache-2.0 |
| certifi | MPL-2.0 |
| typing_extensions | PSF-2.0 |
| cffi | MIT-0 |

As licenças completas dessas dependências acompanham cada pacote instalado.
