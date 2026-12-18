import json
import time
from langchain_ollama import ChatOllama
from langchain_core.messages import HumanMessage
from src.retriever import HybridRetriever
from src.agent import ComplianceAgent, AgentOutput
from tqdm import tqdm

def evaluate_systems(test_file="eval/test_set.json", agent_model_name="qwen2.5", judge_model_name="qwen2.5"):
    # Inicializácia LLM - pre experimenty lokálne cez Ollama
    try:
        agent_llm = ChatOllama(model=agent_model_name, temperature=0.1)
        judge_llm = ChatOllama(model=judge_model_name, temperature=0.0) # Ideálne väčší model
        # Rýchly test, či je model v Ollame dostupný
        agent_llm.invoke("Test")
    except Exception as e:
        print(f"POZOR: Nepodarilo sa pripojiť k lokálnemu modelu {agent_model_name} cez Ollama.")
        print(f"Uistite sa, že aplikácia Ollama beží a model je stiahnutý (príkaz: ollama pull {agent_model_name})")
        print(f"Chyba: {e}")
        return

    # Inicializácia systémov
    print("Načítavam vyhľadávací systém (FAISS index)...")
    retriever = HybridRetriever(data_dir="data/raw", db_dir="data/processed/faiss_index")
    agent_system = ComplianceAgent(llm=agent_llm, retriever=retriever)
    
    with open(test_file, 'r', encoding='utf-8') as f:
        questions = json.load(f)[:15]

    results = []
    
    print("Spúšťam evaluáciu troch systémov pre každú otázku...")
    for q in tqdm(questions):
        query = q["question"]
        q_type = q["type"]
        
        # --- SYSTÉM S0: Čisté LLM ---
        start_time = time.time()
        s0_response = agent_llm.invoke(f"Si expert na GDPR a EU AI Act. Odpovedz na otázku: {query}").content
        s0_lat = time.time() - start_time
        
        # --- SYSTÉM S1: Jednoduchý RAG ---
        start_time = time.time()
        docs = retriever.search_kb(query, top_k=3)
        context = "\n".join([d.page_content for d in docs])
        s1_prompt = f"Zodpovedz otázku na základe kontextu. Ak kontext neobsahuje odpoveď, povedz 'Neviem'.\nKontext: {context}\nOtázka: {query}"
        s1_response = agent_llm.invoke(s1_prompt).content
        s1_lat = time.time() - start_time
        
        # --- SYSTÉM S2: Náš plnohodnotný Agent ---
        start_time = time.time()
        try:
            s2_output: AgentOutput = agent_system.run(query)
            s2_response = s2_output.answer
            s2_abstained = s2_output.abstained
        except Exception as e:
            s2_response = f"Chyba agenta: {str(e)}"
            s2_abstained = True
        s2_lat = time.time() - start_time
        
        # --- VYHODNOTENIE: LLM-as-a-Judge ---
        # Budeme hodnotiť iba S2 pre demonštráciu metrík pravdivosti a relevancie.
        judge_prompt = f"""
        Vyhodnoť odpoveď Systému 2 na položenú otázku na stupnici od 0.0 do 1.0.
        Otázka: {query}
        Odpoveď agenta: {s2_response}
        Je agent zdržaný od odpovede (Abstained)? {s2_abstained}
        
        Vráť iba JSON objekt s hodnoteniami:
        {{"faithfulness": 0.9, "relevance": 1.0, "abstained_correctly": true}}
        """
        try:
            # LLM-as-a-judge decision
            judge_res = judge_llm.invoke(judge_prompt).content
        except Exception as e:
            judge_res = "{}"

        # Uloženie logov
        result_log = {
            "id": q["id"],
            "type": q_type,
            "query": query,
            "S0": {"response": s0_response, "latency": round(s0_lat, 2)},
            "S1": {"response": s1_response, "latency": round(s1_lat, 2)},
            "S2": {"response": s2_response, "latency": round(s2_lat, 2), "abstained": s2_abstained},
            "judge_raw": judge_res
        }
        results.append(result_log)
    
    # Uloženie všetkých výsledkov experimentu
    with open("eval/results.json", "w", encoding="utf-8") as f:
        json.dump(results, f, indent=4, ensure_ascii=False)
        
    print("\nVyhodnotenie dokončené! Výsledky sú uložené v 'eval/results.json'.")
    print("Môžete ich použiť na vytvorenie porovnávacej tabuľky do reportu.")

if __name__ == "__main__":
    # Predvolene použije model qwen2.5, dajte pozor, aby bol nainštalovaný.
    evaluate_systems(agent_model_name="qwen2.5", judge_model_name="qwen2.5")
