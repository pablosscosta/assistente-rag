"""Compare local LLMs on real questions, with the same prompt and sources the API uses.

The results are recorded in docs/adr/0004-llm-e-embeddings.md. Run it from backend/, with the
virtualenv active, the database loaded (load_bot) and the models pulled in Ollama:

    python ../scripts/compare_llms.py gemma3:4b qwen2.5:3b
"""

import os
import sys
import time

sys.path.insert(0, ".")
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "assistente_rag.settings")
import django

django.setup()
from openai import OpenAI  # noqa: E402

from bots.models import Bot  # noqa: E402
from chat.prompt import build_system_prompt  # noqa: E402
from knowledge.embeddings import get_embedder  # noqa: E402
from knowledge.search import search  # noqa: E402

QUESTIONS = [
    ("livraria", "Quanto custa o frete?"),
    ("livraria", "Ganhei um livro de presente, posso trocar?"),
    ("clinica", "Quanto custa castrar uma gata?"),
]
client = OpenAI(base_url="http://localhost:11434/v1", api_key="x")

prompts = []
for slug, question in QUESTIONS:
    bot = Bot.objects.get(slug=slug)
    results = search(bot, question, get_embedder(), limit=4)
    sources = [result for result in results if result.distance <= bot.max_distance]
    prompts.append((question, build_system_prompt(bot.name, sources)))

for model in sys.argv[1:]:
    # Warm up so loading the model from disk does not count against the first question.
    client.chat.completions.create(
        model=model, messages=[{"role": "user", "content": "oi"}], max_tokens=1
    )
    print(f"=== {model}")
    for question, system in prompts:
        start = time.perf_counter()
        first = None
        text = ""
        stream = client.chat.completions.create(
            model=model,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": question}],
            stream=True,
        )
        for event in stream:
            if event.choices and event.choices[0].delta.content:
                if first is None:
                    first = time.perf_counter() - start
                text += event.choices[0].delta.content
        total = time.perf_counter() - start
        print(f"  {question}  -> primeiro texto {first:.1f}s, total {total:.1f}s")
        print(f"     {' '.join(text.split())[:260]}")
