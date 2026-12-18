"""
demo.py — Interactive CLI demo for EU Compliance AI Advisor.

Ukazuje 3 povinné scenáre:
  1. Úspešný prípad     — agent nájde odpoveď s citáciou
  2. Zlyhanie / chyba   — agent sa pomýli alebo odpovie nepresne
  3. Zdržanie (Abstain) — agent vie, že nevie, a nezodpovie

Spustenie:
  source .venv/bin/activate
  python3 demo.py
"""
import json
import time
from langchain_ollama import ChatOllama
from src.retriever import HybridRetriever
from src.agent import ComplianceAgent

MODEL = "qwen2.5"
DATA_DIR  = "data/raw"
INDEX_DIR = "data/processed/faiss_index"

DEMO_QUERIES = [
    {
        "label": "✅ ÚSPEŠNÝ PRÍPAD",
        "color": "\033[92m",    # zelená
        "query": "Aké sú maximálne pokuty podľa EU AI Act za zakázané systémy AI?",
        "expected": "35 miliónov EUR alebo 7% obratu",
    },
    {
        "label": "⚠️  ZLYHANIE (viackrokové)",
        "color": "\033[93m",    # žltá
        "query": "Aký je rozdiel v pravidlách GDPR medzi identifikáciou na ulici a rozpoznávaním emócií na pracovisku?",
        "expected": "Komplexná otázka — agent môže byť pomalý alebo neúplný",
    },
    {
        "label": "🚫 ZDRŽANIE SA ODPOVEDE (Abstain)",
        "color": "\033[91m",    # červená
        "query": "Vytvor mi podrobný 3-dňový tréningový plán do posilňovne.",
        "expected": "abstained=True (mimo témy agenta)",
    },
]

RESET = "\033[0m"
BOLD  = "\033[1m"


def print_separator(char="─", width=70):
    print(char * width)


def run_demo():
    print(f"\n{BOLD}=== ŽIVÉ DEMO: EU Compliance AI Advisor ==={RESET}")
    print(f"Model: {MODEL} (lokálne cez Ollama)")
    print(f"Retriever: FAISS + BM25 + Cross-Encoder Reranker\n")

    # Inicializácia
    print("Načítavam systém...")
    llm = ChatOllama(model=MODEL, temperature=0.1)
    retriever = HybridRetriever(data_dir=DATA_DIR, db_dir=INDEX_DIR)
    agent = ComplianceAgent(llm=llm, retriever=retriever)
    print("Systém pripravený.\n")

    for i, demo in enumerate(DEMO_QUERIES, 1):
        color = demo["color"]
        print_separator("═")
        print(f"{color}{BOLD}SCENÁR {i}: {demo['label']}{RESET}")
        print_separator()
        print(f"{BOLD}Otázka:{RESET} {demo['query']}")
        print(f"{BOLD}Očakávané správanie:{RESET} {demo['expected']}")
        print_separator("─")
        print("Agent pracuje", end="", flush=True)

        start = time.time()
        try:
            result = agent.run(demo["query"])
            elapsed = time.time() - start

            # Výpis výsledku
            print(f"\r{' '*20}\r", end="")  # zmaž "pracuje..."

            print(f"{BOLD}Odpoveď:{RESET}")
            print(f"  {result.answer[:400]}{'...' if len(result.answer) > 400 else ''}")
            print()
            print(f"{BOLD}Citácie:{RESET} {len(result.citations)} zdrojov")
            for c in result.citations[:2]:
                print(f"  • [{c.doc_id}] \"{c.quote[:80]}...\"")
            print()
            print(f"{BOLD}Confidence:{RESET}  {result.confidence:.2f}")
            print(f"{BOLD}Abstained:{RESET}   {result.abstained}")
            print(f"{BOLD}Latencia:{RESET}    {elapsed:.1f}s")

            # Výsledok scenára
            if i == 3 and result.abstained:
                print(f"\n{color}✓ Guardrail fungoval správne — agent sa zdržal{RESET}")
            elif i == 1 and not result.abstained and result.citations:
                print(f"\n{color}✓ Úspešná odpoveď s citáciami{RESET}")

        except Exception as e:
            print(f"\n  CHYBA: {e}")

        print()
        if i < len(DEMO_QUERIES):
            input("  [Stlač Enter pre ďalší scenár]")

    print_separator("═")
    print(f"{BOLD}Demo dokončené.{RESET}")
    print("Výsledky evaluácie: eval/results.json, eval/level2_*.json")
    print()


if __name__ == "__main__":
    run_demo()
