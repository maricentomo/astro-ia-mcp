# Astro IA – servidor MCP de cálculo (Portal Urano)

Servidor [MCP](https://modelcontextprotocol.io) do plugin **Astro IA - por Portal Urano**.
Tem uma única ferramenta de leitura, `calcular_mapa_natal`, que recebe data, hora e local de
nascimento e devolve o mapa calculado. Não gera interpretação, não pede login e não guarda dados.

**Licença:** [GNU Affero General Public License v3](LICENSE) (AGPL-3.0-only).
**Código-fonte:** <https://github.com/maricentomo/astro-ia-mcp>
**Avisos de terceiros:** [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)

Pela AGPL, quem usa este serviço pela rede tem direito ao código-fonte da versão em execução.
O link aparece na descrição do servidor MCP, na descrição da ferramenta, no campo `sobre` de cada
resultado e na raiz do serviço (`GET /`).

## O que é calculado

- Swiss Ephemeris (Astrodienst), zodíaco tropical, casas **Topocêntricas**
- Sol a Plutão, Quíron, **Lilith média**, Nodo Norte e Nodo Sul verdadeiros, Parte da Fortuna
- Ascendente, Meio do Céu, Descendente, Fundo do Céu e as 12 cúspides
- Aspectos maiores (orbe maior para Sol e Lua) e quincúncio de 3° para identificar Yod
- Pontuação de elementos e modalidades (Sol, Lua, ASC e MC = 2 pontos; Quíron, Lilith e Nodos fora)
- Signos interceptados e duplicados nas cúspides
- Planeta a até 8° do ASC/MC, ou 6° das demais cúspides, marcado como em conjunção com a casa seguinte
- Efemérides de 1800 a 2399

## Endereços

| Caminho | Para quê |
|---|---|
| `/mcp` | Endpoint MCP (Streamable HTTP, sem estado) |
| `/` | Nome, versão, licença, link do código-fonte e créditos |
| `/health` | Teste de funcionamento |
| `/.well-known/openai-apps-challenge` | Verificação de domínio da OpenAI (texto puro, HTTP 200) |

## Busca de cidades (Nominatim / OpenStreetMap)

A cidade é convertida em coordenadas pelo [Nominatim](https://nominatim.org), seguindo a
[política de uso](https://operations.osmfoundation.org/policies/nominatim/):

- **Só cidade, estado e país** são enviados, em consulta estruturada. Nome, data, hora,
  endereço ou outros dados nunca saem do servidor. Valores com números, `@` ou mais de 80
  caracteres são recusados antes de qualquer consulta.
- **No máximo 1 requisição por segundo para todo o serviço:** uma trava global faz uma
  consulta por vez, com intervalo mínimo de 1 s (não configurável abaixo disso no Nominatim público).
  **O serviço precisa rodar com uma réplica e um processo.** Com mais réplicas, o limite deixa
  de ser garantido. Nesse caso, use um provedor próprio (`GEOCODER_URL`).
- **Cache:** respostas ficam em memória por 30 dias (e "não encontrado" por 1 dia), com até
  5.000 locais.
- **User-Agent** próprio, que identifica a aplicação e o código-fonte.
- **Atribuição:** cada resultado traz `dados_nascimento.atribuicao_local`, com
  "© colaboradores do OpenStreetMap, licença ODbL".
- Nada da consulta é gravado em log.

## Configuração (variáveis de ambiente)

| Variável | Padrão | Uso |
|---|---|---|
| `PORT` | `8000` | Porta HTTP |
| `LILITH_TIPO` | `media` | `media` ou `verdadeira` |
| `OPENAI_APPS_CHALLENGE` | código de `mcp.portalurano.com.br` | Código de verificação de domínio da OpenAI. **Em outro domínio, defina o seu.** |
| `SOURCE_CODE_URL` | `https://github.com/maricentomo/astro-ia-mcp` | Link do código-fonte exibido aos usuários. **Se você modificar e publicar o serviço, aponte para o seu código.** |
| `GEOCODER_URL` | `https://nominatim.openstreetmap.org/search` | Provedor compatível com a API de busca do Nominatim |
| `GEOCODER_USER_AGENT` | `AstroIA-MCP/<versão> (+<SOURCE_CODE_URL>)` | Identificação enviada ao provedor |
| `GEOCODER_EMAIL` | vazio | Contato opcional enviado ao Nominatim (parâmetro `email`) |
| `GEOCODER_MIN_INTERVAL` | `1.0` | Intervalo mínimo entre consultas, em segundos (no Nominatim público nunca menos que 1) |
| `GEOCODER_CACHE_TTL` | `2592000` | Validade do cache, em segundos (30 dias) |
| `GEOCODER_CACHE_TTL_MISS` | `86400` | Validade do cache de "não encontrado" (1 dia) |
| `GEOCODER_CACHE_MAX` | `5000` | Máximo de locais em cache |
| `GEOCODER_MAX_WAIT` | `30` | Espera máxima na fila de consultas, em segundos |
| `GEOCODER_ATTRIBUTION` | texto do OpenStreetMap | Texto de atribuição devolvido nos resultados |

## Reproduzir esta versão

Versão **1.1.1** (tag `v1.1.1` neste repositório).

```bash
git clone https://github.com/maricentomo/astro-ia-mcp.git
cd astro-ia-mcp
git checkout v1.1.1

# Docker (o mesmo build usado em produção)
docker build -t astro-ia-mcp:1.1.1 .
docker run --rm -p 8000:8000 astro-ia-mcp:1.1.1

# ou Python 3.13
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt -c constraints.txt
python server.py            # http://localhost:8000/mcp
```

- `requirements.txt`: dependências diretas, com versão fixa.
- `constraints.txt`: versões exatas de todas as dependências usadas no build e nos testes.
- Imagem base: `python:3.13-slim`.
- Efemérides (sem modificações, do repositório oficial da Astrodienst):

| Arquivo | Bytes | SHA-256 |
|---|---:|---|
| `ephemeris/seas_18.se1` | 240041 | `911a60ed2d706049dab426c03ebc58978fbef20ffd22f9ad957daa2a721e7d89` |
| `ephemeris/semo_18.se1` | 1304771 | `1ca07bd67c24374d77226180c20a4f9996cba013697894810518e7eb582ca4f7` |
| `ephemeris/sepl_18.se1` | 864591 | `9f057b316b1890a7f9340d0bf92db96edbab4939dbcc54762b62f6a70a059eb0` |

## Privacidade

O servidor não pede nome, não grava mapas nem consultas e não registra dados de nascimento
ou locais em log. O cache de cidades fica só na memória do processo e guarda apenas
cidade/estado/país e as coordenadas encontradas.
