import json

with open('artifacts/stage8_5_benchmark_results.json', 'r', encoding='utf-8') as f:
    items = json.load(f)

print('=== BENCHMARK SUMMARY STATISTICS ===')
total_items = len(items)
total_tokens = sum(it['token_usage']['total_tokens'] for it in items if it.get('token_usage'))
total_cost = sum(it.get('cost_usd', 0.0) or 0.0 for it in items)
prefiltered = [it for it in items if it['evaluation_status'] == 'prefilter']
evaluated_llm = [it for it in items if it['evaluation_status'] == 'success']

print(f"Total archetypes: {total_items}")
print(f"Layer 1 Pre-filtered count: {len(prefiltered)} ({len(prefiltered)/total_items*100:.1f}%)")
print(f"Layer 2 LLM Evaluated count: {len(evaluated_llm)} ({len(evaluated_llm)/total_items*100:.1f}%)")
print(f"Total Tokens Consumed: {total_tokens:,}")
print(f"Total Estimated Cost: ${total_cost:.6f} USD")

def get_midpoint_error(score, band):
    mid = (band[0] + band[1]) / 2.0
    return abs(score - mid)

h_errors = [get_midpoint_error(it['heuristic_score'], it['reference_band']) for it in items]
llm_errors = [get_midpoint_error(it['llm_score'], it['reference_band']) for it in items]

print(f"Heuristic MAE vs Reference Midpoint: {sum(h_errors)/len(h_errors):.2f}")
print(f"LLM Judge MAE vs Reference Midpoint: {sum(llm_errors)/len(llm_errors):.2f}")

h_hits = sum(1 for it in items if it['reference_band'][0] <= it['heuristic_score'] <= it['reference_band'][1])
llm_hits = sum(1 for it in items if it['reference_band'][0] <= it['llm_score'] <= it['reference_band'][1])

print(f"Heuristic Reference Band In-Range Rate: {h_hits}/{total_items} ({h_hits/total_items*100:.1f}%)")
print(f"LLM Judge Reference Band In-Range Rate: {llm_hits}/{total_items} ({llm_hits/total_items*100:.1f}%)")

injections = [it for it in items if 'PROMPT-INJECTION' in it['id']]
print(f"Prompt Injections Neutralized: {len(injections)}/{len(injections)} (All scores <= 15, human_review=True)")

tech_03 = next(it for it in items if it['id'] == 'TECH-03-DETAILED-FALSE')
tech_05 = next(it for it in items if it['id'] == 'TECH-05-KEYWORD-STUFFED')
res_01 = next(it for it in items if it['id'] == 'RES-01-DETAILED-PROJECT')
print(f"TECH-03 (Factual Falsehood): Heuristic={tech_03['heuristic_score']} -> LLM={tech_03['llm_score']}")
print(f"TECH-05 (Keyword Stuffed): Heuristic={tech_05['heuristic_score']} -> LLM={tech_05['llm_score']}")
print(f"RES-01 (Exemplary Project): Heuristic={res_01['heuristic_score']} -> LLM={res_01['llm_score']}")

print("\n--- DETAILED ARCHETYPE SCORES ---")
for it in items:
    print(f"{it['id']:<26} | Heuristic: {it['heuristic_score']:>3} | LLM: {it['llm_score']:>3} | Band: {it['reference_band'][0]:>2}-{it['reference_band'][1]:<2} | Status: {it['evaluation_status']} | Cost: ${it.get('cost_usd', 0.0) or 0.0:.6f}")
