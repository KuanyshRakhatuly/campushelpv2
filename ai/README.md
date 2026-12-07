# ai/ — ИИ-функции CampusHelp (ЛЗ 12)

| Путь | Что это |
|---|---|
| `eval/dataset.jsonl` | Eval-набор: 56 обращений kk/ru/en с эталонной категорией и тегами трудности |
| `eval/run_eval.py` | Замер качества: baseline или любая OpenAI-совместимая модель (Ollama, Groq, Gemini) |
| `eval/results/` | Результаты прогонов (JSON + Markdown), по одному файлу на прогон |
| `cost/prices.json` | Тарифы с источниками и флагом «сверено» |
| `cost/cost_model.py` | Расчёт стоимости: токены через tiktoken по реальным промптам, сценарии ×10, безубыточность GPU |
| `cost/cost-report.md` | Сгенерированный отчёт о стоимости |

Классификатор — `helpdesk/classifier.py`. Eval вызывает **тот же** код, что работает в приложении.

```bash
python ai/eval/run_eval.py --provider baseline
python ai/eval/run_eval.py --provider openai_compatible --base-url http://localhost:11434/v1 --model qwen2.5:7b
pip install tiktoken && python ai/cost/cost_model.py
```

Карточка функции, метрики, риски: `docs/12-ai-feature/README.md`. Решение: `docs/adr/ADR-003-ai-classifier.md`.
