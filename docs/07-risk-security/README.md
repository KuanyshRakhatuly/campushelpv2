# ЛЗ 7. Риски, безопасность, соответствие

| Часть | Файл | Статус |
|---|---|---|
| RAID-лог (≥ 20 записей, владелец, наблюдаемый триггер) | [raid.csv](raid.csv) — 24 записи (17 рисков) | ✅ |
| Топ-5 рисков подробно | [raid.md](raid.md) | ✅ |
| Модель угроз STRIDE (вход и вложения) | [threat-model.md](threat-model.md) | ✅ таблица; 🟡 диаграмму в Threat Dragon нарисуй сам |
| Чек-лист соответствия (ПДн 94-V, закон об ИИ 230-VIII) | [compliance-checklist.md](compliance-checklist.md) | 🟡 номера статей сверить на adilet.zan.kz |
| 3 меры → задачи в бэклоге | CH-22, CH-33, CH-24 (+ CH-27, CH-34) | ✅ см. колонку `mitigation_story` в RAID |

Дашборд: `streamlit run pm/dashboard.py` → вкладка «Риски» строит топ-5 из `raid.csv`.
