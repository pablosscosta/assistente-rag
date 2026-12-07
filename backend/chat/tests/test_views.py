import json
from typing import Any

import pytest
from asgiref.sync import async_to_sync
from django.http import HttpResponseBase
from django.test import AsyncClient, RequestFactory, override_settings

from bots.models import Bot
from chat.limits import client_ip
from conftest import BotPackageFactory, FakeLLM, HashingEmbedder
from knowledge.ingestion import load_bot_package

pytestmark = pytest.mark.django_db

LIVRARIA_ORIGIN = "https://livraria.exemplo"
LIVRARIA_DOCS = {
    "trocas.md": "# Trocas\n\n## Prazo\nTrocas de livros em até trinta dias com nota fiscal.",
    "frete.md": "# Entregas\n\n## Frete\nFrete grátis para pedidos acima de 150 reais.",
}
CLINICA_DOCS = {"vacinas.md": "# Vacinação\n\n## Horário\nVacinas para cães e gatos."}

Events = list[tuple[str, dict[str, Any]]]


@pytest.fixture(autouse=True)
def bots(
    make_bot_package: BotPackageFactory,
    embedder: HashingEmbedder,
    llm: FakeLLM,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("chat.views.get_embedder", lambda: embedder)
    monkeypatch.setattr("chat.views.get_llm", lambda: llm)
    for slug, name, docs in (
        ("livraria", "Livraria Página Viva", LIVRARIA_DOCS),
        ("clinica", "Clínica Bem-Estar", CLINICA_DOCS),
    ):
        manifest = {
            "slug": slug,
            "name": name,
            "allowed_origins": [f"https://{slug}.exemplo"],
            # The hashing embedder is cruder than a real model: unrelated texts sit near 1.0.
            "max_distance": 0.9,
            "suggested_questions": [f"Pergunta sobre {name}?"],
        }
        load_bot_package(make_bot_package(slug, docs=docs, manifest=manifest), embedder)


def request_chat(
    slug: str = "livraria",
    payload: object = None,
    origin: str | None = LIVRARIA_ORIGIN,
    method: str = "post",
    headers: dict[str, str] | None = None,
) -> tuple[HttpResponseBase, Events]:
    async def run() -> tuple[HttpResponseBase, bytes]:
        all_headers = {**(headers or {}), **({"Origin": origin} if origin else {})}
        response = await getattr(AsyncClient(), method)(
            f"/api/bots/{slug}/chat",
            data=json.dumps(payload) if payload is not None else None,
            content_type="application/json",
            headers=all_headers,
        )
        if response.streaming:
            return response, b"".join([part async for part in response.streaming_content])
        return response, response.content

    response, content = async_to_sync(run)()
    return response, parse_events(content) if response.streaming else []


def parse_events(content: bytes) -> Events:
    events = []
    for block in content.decode().strip().split("\n\n"):
        lines = dict(line.split(": ", 1) for line in block.splitlines())
        events.append((lines["event"], json.loads(lines["data"])))
    return events


def answer_text(events: Events) -> str:
    return "".join(data["text"] for name, data in events if name == "token")


def test_answer_streams_sources_then_text_then_done(llm: FakeLLM) -> None:
    response, events = request_chat(payload={"question": "trocas de livros com nota fiscal?"})

    assert response.status_code == 200
    assert response["Content-Type"].startswith("text/event-stream")
    assert response["Access-Control-Allow-Origin"] == LIVRARIA_ORIGIN
    assert [name for name, _ in events] == ["sources", "token", "token", "done"]
    sources = events[0][1]["sources"]
    assert sources[0] == {"number": 1, "label": "Trocas > Prazo", "source_path": "docs/trocas.md"}
    assert answer_text(events) == "Resposta de teste."
    assert events[-1] == ("done", {"answered": True})
    system, messages = llm.calls[0]
    assert "Trocas de livros em até trinta dias" in system
    assert messages[-1].content == "trocas de livros com nota fiscal?"


def test_history_is_forwarded_to_the_model(llm: FakeLLM) -> None:
    history = [
        {"role": "user", "content": "qual o prazo de troca?"},
        {"role": "assistant", "content": "Trinta dias [1]."},
    ]

    request_chat(payload={"question": "e com nota fiscal?", "history": history})

    _, messages = llm.calls[0]
    assert [(message.role, message.content) for message in messages] == [
        ("user", "qual o prazo de troca?"),
        ("assistant", "Trinta dias [1]."),
        ("user", "e com nota fiscal?"),
    ]


def test_question_without_close_documents_is_answered_without_the_model(llm: FakeLLM) -> None:
    response, events = request_chat(payload={"question": "qual a previsão do tempo amanhã?"})

    assert response.status_code == 200
    assert events[0] == ("sources", {"sources": []})
    assert "Não encontrei essa informação nos documentos de Livraria Página Viva" in answer_text(
        events
    )
    assert events[-1] == ("done", {"answered": False})
    assert llm.calls == []


def test_unrelated_question_after_a_valid_one_is_refused_without_the_model(llm: FakeLLM) -> None:
    history = [
        {"role": "user", "content": "qual o prazo de trocas de livros?"},
        {"role": "assistant", "content": "Trinta dias [1]."},
    ]

    _, events = request_chat(
        payload={"question": "qual a previsão do tempo amanhã?", "history": history}
    )

    assert events[0] == ("sources", {"sources": []})
    assert events[-1] == ("done", {"answered": False})
    assert llm.calls == []


def test_a_bot_never_answers_from_another_bots_documents(llm: FakeLLM) -> None:
    _, events = request_chat(payload={"question": "vacinas cães gatos"})

    assert events[0] == ("sources", {"sources": []})
    assert llm.calls == []


def test_model_failure_becomes_an_error_event(llm: FakeLLM) -> None:
    llm.fail = True

    _, events = request_chat(payload={"question": "trocas de livros com nota fiscal?"})

    assert events[0][0] == "sources"
    assert events[-1][0] == "error"
    assert "Não consegui gerar a resposta" in events[-1][1]["message"]


def test_origin_not_listed_by_the_bot_is_refused(llm: FakeLLM) -> None:
    response, _ = request_chat(payload={"question": "frete?"}, origin="https://clinica.exemplo")

    assert response.status_code == 403
    assert "Access-Control-Allow-Origin" not in response
    assert llm.calls == []


def test_requests_without_origin_are_allowed_without_cors_headers() -> None:
    response, events = request_chat(payload={"question": "frete grátis?"}, origin=None)

    assert response.status_code == 200
    assert "Access-Control-Allow-Origin" not in response
    assert events[-1][0] == "done"


def test_preflight_lists_what_the_browser_may_send() -> None:
    response, _ = request_chat(method="options")

    assert response.status_code == 204
    assert response["Access-Control-Allow-Origin"] == LIVRARIA_ORIGIN
    assert response["Access-Control-Allow-Methods"] == "POST, OPTIONS"
    assert response["Access-Control-Allow-Headers"] == "Content-Type"


def test_other_methods_are_not_allowed() -> None:
    response, _ = request_chat(method="get")

    assert response.status_code == 405
    assert response["Allow"] == "POST, OPTIONS"


@pytest.mark.parametrize("slug", ["inexistente", "inativo"])
def test_unknown_or_inactive_bot_is_not_found(slug: str) -> None:
    Bot.objects.create(slug="inativo", name="Inativo", is_active=False)

    response, _ = request_chat(slug=slug, payload={"question": "oi"})

    assert response.status_code == 404


def test_invalid_question_returns_a_readable_error_the_widget_can_read() -> None:
    response, _ = request_chat(payload={"question": ""})

    assert response.status_code == 400
    assert json.loads(response.content) == {"error": "Escreva uma pergunta."}
    assert response["Access-Control-Allow-Origin"] == LIVRARIA_ORIGIN


@override_settings(CHAT_RATE_LIMIT_PER_MINUTE=2)
def test_too_many_questions_from_one_visitor_are_limited(llm: FakeLLM) -> None:
    for question in ("frete grátis?", "trocas de livros?"):
        assert request_chat(payload={"question": question})[0].status_code == 200

    response, _ = request_chat(payload={"question": "nota fiscal?"})

    assert response.status_code == 429
    assert "Muitas perguntas" in json.loads(response.content)["error"]
    assert 0 < int(response["Retry-After"]) <= 60
    assert len(llm.calls) == 2


@override_settings(CHAT_DAILY_LIMIT_PER_BOT=1)
def test_daily_limit_is_counted_per_bot() -> None:
    assert request_chat(payload={"question": "frete grátis?"})[0].status_code == 200

    limited, _ = request_chat(payload={"question": "trocas de livros?"})
    other_bot, _ = request_chat(
        slug="clinica", payload={"question": "vacinas?"}, origin="https://clinica.exemplo"
    )

    assert limited.status_code == 429
    assert "limite de perguntas de hoje" in json.loads(limited.content)["error"]
    assert other_bot.status_code == 200


@pytest.mark.parametrize(
    ("trusted_proxies", "forwarded_for", "expected"),
    [
        (0, "203.0.113.9", "127.0.0.1"),
        (1, "203.0.113.9", "203.0.113.9"),
        (1, "1.2.3.4, 203.0.113.9", "203.0.113.9"),
        (2, "203.0.113.9", "127.0.0.1"),
    ],
)
def test_client_ip_trusts_forwarded_for_only_as_far_as_our_proxies(
    trusted_proxies: int, forwarded_for: str, expected: str
) -> None:
    request = RequestFactory().post(
        "/", headers={"X-Forwarded-For": forwarded_for}, REMOTE_ADDR="127.0.0.1"
    )

    with override_settings(CHAT_TRUSTED_PROXIES=trusted_proxies):
        assert client_ip(request) == expected


def get_bot_info(slug: str = "livraria", origin: str | None = LIVRARIA_ORIGIN, method: str = "get"):
    async def run() -> HttpResponseBase:
        headers = {"Origin": origin} if origin else {}
        return await getattr(AsyncClient(), method)(f"/api/bots/{slug}/", headers=headers)

    return async_to_sync(run)()


def test_bot_info_gives_the_widget_its_name_and_suggestions() -> None:
    response = get_bot_info()

    assert response.status_code == 200
    assert json.loads(response.content) == {
        "name": "Livraria Página Viva",
        "suggested_questions": ["Pergunta sobre Livraria Página Viva?"],
    }
    assert response["Access-Control-Allow-Origin"] == LIVRARIA_ORIGIN


def test_bot_info_follows_the_same_origin_rules_as_the_chat() -> None:
    assert get_bot_info(origin="https://clinica.exemplo").status_code == 403
    assert get_bot_info(slug="inexistente").status_code == 404
    assert get_bot_info(method="post").status_code == 405


def test_repeated_question_is_answered_from_the_cache(llm: FakeLLM) -> None:
    _, first = request_chat(payload={"question": "Frete grátis?"})

    _, second = request_chat(payload={"question": "  frete GRÁTIS  "})

    assert len(llm.calls) == 1
    assert answer_text(second) == answer_text(first) == "Resposta de teste."
    assert second[0] == first[0]
    assert second[-1] == ("done", {"answered": True})


@override_settings(CHAT_DAILY_LIMIT_PER_BOT=1)
def test_cached_answers_do_not_count_against_the_daily_limit() -> None:
    assert request_chat(payload={"question": "frete grátis?"})[0].status_code == 200

    cached, _ = request_chat(payload={"question": "frete grátis?"})
    new_question, _ = request_chat(payload={"question": "trocas de livros?"})

    assert cached.status_code == 200
    assert new_question.status_code == 429


@override_settings(CHAT_RATE_LIMIT_PER_MINUTE=1)
def test_cached_answers_still_count_against_the_per_minute_limit() -> None:
    assert request_chat(payload={"question": "frete grátis?"})[0].status_code == 200

    response, _ = request_chat(payload={"question": "frete grátis?"})

    assert response.status_code == 429


def test_follow_up_questions_are_never_served_from_the_cache(llm: FakeLLM) -> None:
    request_chat(payload={"question": "frete grátis?"})
    history = [
        {"role": "user", "content": "trocas de livros?"},
        {"role": "assistant", "content": "Em até trinta dias [1]."},
    ]

    request_chat(payload={"question": "frete grátis?", "history": history})

    assert len(llm.calls) == 2


def test_changing_the_documents_starts_a_fresh_cache(
    llm: FakeLLM, make_bot_package: BotPackageFactory, embedder: HashingEmbedder
) -> None:
    request_chat(payload={"question": "frete grátis?"})
    changed = {
        **LIVRARIA_DOCS,
        "frete.md": "# Entregas\n\n## Frete\nFrete grátis acima de 200 reais.",
    }
    manifest = {
        "slug": "livraria",
        "name": "Livraria Página Viva",
        "allowed_origins": [LIVRARIA_ORIGIN],
        "max_distance": 0.9,
    }
    load_bot_package(make_bot_package("livraria", docs=changed, manifest=manifest), embedder)

    request_chat(payload={"question": "frete grátis?"})

    assert len(llm.calls) == 2


def test_reloading_unchanged_documents_keeps_the_cache(
    llm: FakeLLM, make_bot_package: BotPackageFactory, embedder: HashingEmbedder
) -> None:
    """On the free hosting, load_bot runs at every wake-up; the cache must survive it."""
    request_chat(payload={"question": "frete grátis?"})
    manifest = {
        "slug": "livraria",
        "name": "Livraria Página Viva",
        "allowed_origins": [LIVRARIA_ORIGIN],
        "max_distance": 0.9,
    }
    load_bot_package(make_bot_package("livraria", docs=LIVRARIA_DOCS, manifest=manifest), embedder)

    request_chat(payload={"question": "frete grátis?"})

    assert len(llm.calls) == 1
