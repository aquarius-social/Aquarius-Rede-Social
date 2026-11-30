"""O 'porto' do modelo de linguagem + o adaptador real (Claude).

`Modelo` é o contrato que o agente usa; `ModeloClaude` é a implementação sobre a
Claude API — Sonnet 5 como principal, com fall-back NATIVO Claude→Claude (Opus 4.8)
em caso de recusa. Uma chave só (ANTHROPIC_API_KEY).

O `anthropic` é importado preguiçosamente (dentro do __init__): a suíte usa um
modelo fake e não precisa da dependência nem da chave.
"""
from __future__ import annotations

import logging
import os
from dataclasses import dataclass, field
from typing import Any, Protocol

log = logging.getLogger("prometeus.modelo")

# Padrões da decisão travada (Sonnet 5 + fall-back Opus 4.8). Trocáveis por env
# no Cloud Run SEM redeploy de código: PROMETEUS_MODELO e PROMETEUS_MODELO_FALLBACK
# (string vazia desliga o fall-back).
MODELO_PRINCIPAL = "claude-sonnet-5"
MODELO_FALLBACK = "claude-opus-4-8"
BETA_FALLBACK = "server-side-fallback-2026-06-01"


@dataclass
class ChamadaFerramenta:
    id: str
    nome: str
    args: dict


@dataclass
class RespostaModelo:
    texto: str = ""
    chamadas: list[ChamadaFerramenta] = field(default_factory=list)
    parou_por: str = "end_turn"  # 'tool_use' | 'end_turn' | 'refusal'


class Modelo(Protocol):
    def conversar(
        self, *, system: str, mensagens: list[dict], ferramentas: list[dict]
    ) -> RespostaModelo:
        """Uma ida ao modelo: devolve texto e/ou chamadas de ferramenta."""
        ...


class ModeloClaude:
    def __init__(
        self,
        api_key: str | None = None,
        modelo: str | None = None,
        max_tokens: int = 4096,
        fallback: str | None = None,
        cliente: Any = None,
    ) -> None:
        if cliente is None:
            import anthropic  # dependência só de runtime

            cliente = anthropic.Anthropic(
                api_key=api_key or os.environ["ANTHROPIC_API_KEY"]
            )
        self._cliente = cliente
        self.modelo = modelo or os.environ.get("PROMETEUS_MODELO") or MODELO_PRINCIPAL
        fb = fallback if fallback is not None else os.environ.get(
            "PROMETEUS_MODELO_FALLBACK", MODELO_FALLBACK)
        # O fall-back só vale se o par estiver em `allowed_fallback_models` do
        # modelo principal. Se a API recusar (400), desligamos o fall-back e
        # seguimos SEM ele — melhor responder sem rede de segurança do que
        # derrubar todo o chat por um par não aceito.
        self.fallback: str | None = fb or None
        self.max_tokens = max_tokens

    def _criar(self, **kw):
        if self.fallback:
            try:
                return self._cliente.beta.messages.create(
                    betas=[BETA_FALLBACK],
                    fallbacks=[{"model": self.fallback}],
                    **kw,
                )
            except Exception as e:  # noqa: BLE001 — só o 400 é tratado aqui
                if getattr(e, "status_code", None) != 400:
                    raise
                log.warning(
                    "fall-back %s recusado para %s (%s) — seguindo sem fall-back",
                    self.fallback, self.modelo, e)
                self.fallback = None
        return self._cliente.beta.messages.create(**kw)

    def conversar(self, *, system, mensagens, ferramentas) -> RespostaModelo:
        resp = self._criar(
            model=self.modelo,
            max_tokens=self.max_tokens,
            system=system,
            messages=mensagens,
            tools=ferramentas,
        )
        if resp.stop_reason == "refusal":
            return RespostaModelo(texto=_texto(resp), parou_por="refusal")
        chamadas = [
            ChamadaFerramenta(id=b.id, nome=b.name, args=dict(b.input))
            for b in resp.content
            if b.type == "tool_use"
        ]
        return RespostaModelo(
            texto=_texto(resp),
            chamadas=chamadas,
            parou_por="tool_use" if chamadas else "end_turn",
        )


def _texto(resp: Any) -> str:
    return "".join(b.text for b in resp.content if b.type == "text")
