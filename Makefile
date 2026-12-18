.PHONY: install eval eval2 graphs demo clean

install:
	python3 -m venv .venv
	source .venv/bin/activate && pip install -r requirements.txt
	@echo "✓ Inštalácia dokončená. Nezabudni spustiť: ollama pull qwen2.5"

eval:
	source .venv/bin/activate && python3 run_eval.py

eval2:
	source .venv/bin/activate && python3 run_eval_level2.py

graphs:
	source .venv/bin/activate && python3 generate_graphs.py

pareto:
	source .venv/bin/activate && python3 pareto_benchmark.py

demo:
	source .venv/bin/activate && python3 demo.py

clean:
	rm -rf data/processed/faiss_index
	rm -f eval/results.json eval/level2_*.json eval/graph_*.png
	@echo "✓ Výsledky a index vymazané."
