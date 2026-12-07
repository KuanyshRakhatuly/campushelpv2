"""ЛЗ 3: финансовая модель CampusHelp (TCO на 3 года, эффект, ROI, NPV, окупаемость, чувствительность).

Генерирует docs/03-business-case/financial-model.xlsx с ЖИВЫМИ формулами (видно, как считается).
Все входные данные — на листе «Допущения»: значение, тип (Источник / Допущение) и ссылка.

    pip install openpyxl && python scripts/build_financial_model.py
    # пересчитать формулы и проверить (нужен LibreOffice):
    soffice --headless --convert-to xlsx --outdir /tmp docs/03-business-case/financial-model.xlsx
"""

from __future__ import annotations

from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

OUT = Path(__file__).resolve().parents[1] / "docs" / "03-business-case" / "financial-model.xlsx"
SRC, ASM = "Источник", "Допущение"
FILL = {SRC: PatternFill("solid", fgColor="E2F0D9"), ASM: PatternFill("solid", fgColor="FFF2CC")}
BOLD = Font(bold=True)

# имя, подпись, значение, единица, тип, источник/комментарий
INPUTS = [
    ("students", "Студентов в вузе", 10000, "чел.", ASM, "Заменить данными своего вуза"),
    ("tickets_rate", "Обращений на студента в месяц", 0.3, "шт.", ASM, "После пилота — факт из /tickets/stats/"),
    ("agents", "Сотрудников служб, работающих с обращениями", 25, "чел.", ASM, "9 служб × 2–3 человека"),
    (
        "dev_salary",
        "Медианная ЗП программиста в РК",
        441597,
        "₸/мес",
        SRC,
        "https://the-tech.kz/skolko-zarabatyvayut-programmisty-v-kazahstane-v-2026-godu/ (январь 2026)",
    ),
    (
        "staff_salary",
        "Медианная ЗП по РК (прокси для сотрудника службы)",
        348415,
        "₸/мес",
        SRC,
        "https://stat.gov.kz/ru/news/zarabotnaya-plata-za-i-kvartal-2026-goda/ (II кв. 2026, оценка медианы; сверить)",
    ),
    ("burden", "Коэффициент нагрузки на ФОТ (налоги и взносы работодателя)", 1.15, "×", ASM, "Сверить с действующим Налоговым кодексом РК"),
    ("hours_month", "Рабочих часов в месяце", 168, "ч", ASM, "40 ч × 4,2 недели"),
    ("dev_hours", "Трудоёмкость разработки R1–R3", 640, "ч", ASM, "160 SP бэклога × 4 ч/SP; часы R1 не учитывались — начать учёт"),
    ("support_hours", "Сопровождение и мелкие доработки", 20, "ч/мес", ASM, ""),
    (
        "server",
        "Сервер: ВМ 2 vCPU / 4 ГБ / 40 ГБ в РК",
        25000,
        "₸/мес",
        ASM,
        "ВЗЯТЬ ИЗ КАЛЬКУЛЯТОРА провайдера в РК (yandex.cloud/ru-kz, ps.kz и др.); 0, если ВМ вуза",
    ),
    ("backup", "Хранилище резервных копий", 5000, "₸/мес", ASM, "Взять из калькулятора провайдера"),
    ("training_hours", "Обучение: часов на сотрудника", 2, "ч", ASM, ""),
    ("decom_hours", "Вывод из эксплуатации: выгрузка и удаление данных", 16, "ч", ASM, "В конце 3-го года"),
    (
        "minutes_saved",
        "Экономия времени сотрудника на одно обращение",
        6,
        "мин",
        ASM,
        "Маршрутизация, шаблоны ответов, поиск истории; проверить на пилоте",
    ),
    ("minutes_per_ticket", "Время сотрудника на обращение без системы", 15, "мин", ASM, "Замерить хронометражем 20 обращений до пилота"),
    ("deflection", "Доля вопросов, закрытых базой знаний без обращения", 0.15, "доля", ASM, "Метрика: голоса «помогло» в базе знаний"),
    (
        "discount",
        "Ставка дисконтирования",
        0.1575,
        "год.",
        SRC,
        "Базовая ставка НБ РК 15,75 % (решение 04.12.2026): https://www.nur.kz/nurfin/economy/2464486-nacbank-prinyal-reshenie-po-bazovoy-stavke-v-kazahstane/",
    ),
    ("usd_kzt", "Курс USD/KZT", 456.93, "₸", SRC, "НБ РК, итоги ноября 2026 (по поисковой выдаче; сверить на nationalbank.kz)"),
    (
        "saas_price",
        "Коммерческий helpdesk: Zendesk Suite Team",
        55,
        "$/агент/мес",
        SRC,
        "https://www.zendesk.com/suite/compare/ (оплата за год)",
    ),
    ("saas_setup_hours", "Настройка и интеграция SaaS", 120, "ч", ASM, "Формы, категории, SLA, SSO"),
    ("cost_shock", "Чувствительность: рост затрат", 0.30, "доля", ASM, "Требование задания"),
    ("effect_share", "Чувствительность: доля достигнутого эффекта", 0.50, "доля", ASM, "Требование задания"),
]


def build() -> Path:
    wb = Workbook()
    ws = wb.active
    ws.title = "Допущения"
    ws.append(["Параметр", "Значение", "Ед.", "Тип", "Источник / комментарий"])
    ref = {}
    for i, (key, label, value, unit, kind, src) in enumerate(INPUTS, start=2):
        ws.append([label, value, unit, kind, src])
        ws.cell(i, 4).fill = FILL[kind]
        ref[key] = f"Допущения!$B${i}"
        wb.defined_names[key] = __import__("openpyxl").workbook.defined_name.DefinedName(key, attr_text=ref[key])
    for col, width in zip("ABCDE", (52, 14, 12, 12, 90), strict=True):
        ws.column_dimensions[col].width = width
    for c in ws[1]:
        c.font = BOLD

    # Ставки в час
    r = ws.max_row + 2
    ws.cell(r, 1, "Производные ставки").font = BOLD
    ws.cell(r + 1, 1, "Стоимость часа разработчика, ₸")
    ws.cell(r + 1, 2, "=dev_salary/hours_month*burden")
    ws.cell(r + 2, 1, "Стоимость часа сотрудника службы, ₸")
    ws.cell(r + 2, 2, "=staff_salary/hours_month*burden")
    ws.cell(r + 3, 1, "Обращений в год")
    ws.cell(r + 3, 2, "=students*tickets_rate*12")
    for k, row in (("dev_rate", r + 1), ("staff_rate", r + 2), ("tickets_year", r + 3)):
        wb.defined_names[k] = __import__("openpyxl").workbook.defined_name.DefinedName(k, attr_text=f"Допущения!$B${row}")
        ws.cell(row, 2).number_format = "#,##0"

    # TCO
    t = wb.create_sheet("TCO 3 года")
    t.append(["Статья затрат, ₸", "Год 1", "Год 2", "Год 3", "Итого", "Формула"])
    rows = [
        ("Разработка R1–R3 (CAPEX)", "=dev_hours*dev_rate", "=0", "=0", "часы × ставка разработчика"),
        ("Сопровождение", "=support_hours*12*dev_rate", "=support_hours*12*dev_rate", "=support_hours*12*dev_rate", "ч/мес × 12 × ставка"),
        ("Инфраструктура (сервер + бэкапы)", "=(server+backup)*12", "=(server+backup)*12", "=(server+backup)*12", "(сервер + бэкап) × 12"),
        ("Лицензии", "=0", "=0", "=0", "только открытое ПО (ADR-002)"),
        ("Обучение персонала", "=agents*training_hours*staff_rate", "=0", "=0", "агенты × часы × ставка сотрудника"),
        ("Миграция данных", "=0", "=0", "=0", "старой системы нет; импорт студентов входит в разработку (CH-29)"),
        ("Вывод из эксплуатации", "=0", "=0", "=decom_hours*dev_rate", "в конце срока"),
    ]
    for name, y1, y2, y3, note in rows:
        n = t.max_row + 1
        t.append([name, y1, y2, y3, f"=SUM(B{n}:D{n})", note])
    last = t.max_row
    t.append(["ИТОГО TCO", f"=SUM(B2:B{last})", f"=SUM(C2:C{last})", f"=SUM(D2:D{last})", f"=SUM(E2:E{last})", ""])
    tco_row = t.max_row

    # Эффект
    e = wb.create_sheet("Эффект")
    e.append(["Показатель", "Год 1", "Год 2", "Год 3", "Итого", "Формула"])
    e.append(["Обращений", "=tickets_year*0.75", "=tickets_year", "=tickets_year", "=SUM(B2:D2)", "год 1: 9 месяцев работы после запуска"])
    e.append(
        [
            "Сэкономлено часов на обработке",
            "=B2*minutes_saved/60",
            "=C2*minutes_saved/60",
            "=D2*minutes_saved/60",
            "=SUM(B3:D3)",
            "обращения × мин / 60",
        ]
    )
    e.append(
        [
            "Не поданные обращения (база знаний)",
            "=B2*deflection",
            "=C2*deflection",
            "=D2*deflection",
            "=SUM(B4:D4)",
            "обращения × deflection",
        ]
    )
    e.append(["…их время, часов", "=B4*minutes_per_ticket/60", "=C4*minutes_per_ticket/60", "=D4*minutes_per_ticket/60", "=SUM(B5:D5)", ""])
    e.append(["Высвобождено часов всего", "=B3+B5", "=C3+C5", "=D3+D5", "=SUM(B6:D6)", ""])
    e.append(["Эквивалент ставок (FTE)", "=B6/(hours_month*12)", "=C6/(hours_month*12)", "=D6/(hours_month*12)", "", "часов / (168 × 12)"])
    e.append(["Денежный эквивалент, ₸", "=B6*staff_rate", "=C6*staff_rate", "=D6*staff_rate", "=SUM(B8:D8)", "часы × ставка сотрудника"])
    e.append([])
    e.append(
        [
            "⚠️ Это стоимость высвобожденного времени, а не экономия бюджета. Деньги вуз сэкономит, только если перераспределит время (меньше переработок, без найма при росте набора)."
        ]
    )

    # ROI
    roi = wb.create_sheet("ROI и NPV")
    roi.append(["Показатель", "Год 1", "Год 2", "Год 3", "Итого / результат", "Формула"])
    roi.append(["Затраты (TCO)", f"='TCO 3 года'!B{tco_row}", f"='TCO 3 года'!C{tco_row}", f"='TCO 3 года'!D{tco_row}", "=SUM(B2:D2)", ""])
    roi.append(["Эффект", "=Эффект!B8", "=Эффект!C8", "=Эффект!D8", "=SUM(B3:D3)", ""])
    roi.append(["Чистый поток", "=B3-B2", "=C3-C2", "=D3-D2", "=SUM(B4:D4)", "эффект − затраты"])
    roi.append(["Накопленный поток", "=B4", "=B5+C4", "=C5+D4", "", ""])
    roi.append(["ROI за 3 года", "", "", "", "=(E3-E2)/E2", "(Σэффект − ΣTCO) / ΣTCO"])
    roi.append(["NPV", "", "", "", "=NPV(discount,B4,C4,D4)", "NPV(ставка; потоки лет 1–3)"])
    roi.append(
        [
            "Срок окупаемости, мес.",
            "",
            "",
            "",
            '=IFERROR(MATCH(TRUE,INDEX(Помесячно!F2:F37>=0,0),0),"> 36")',
            "первый месяц, где накопленный поток ≥ 0",
        ]
    )

    # Помесячно
    m = wb.create_sheet("Помесячно")
    m.append(["Месяц", "Затраты", "Эффект", "Поток", "", "Накопленный"])
    for month in range(1, 37):
        n = month + 1
        dev = "dev_hours*dev_rate/3" if month <= 3 else "0"
        train = "+agents*training_hours*staff_rate" if month == 3 else ""
        decom = "+decom_hours*dev_rate" if month == 36 else ""
        cost = f"={dev}+support_hours*dev_rate+server+backup{train}{decom}"
        effect = "=0" if month <= 3 else "=tickets_year/12*(minutes_saved/60+deflection*minutes_per_ticket/60)*staff_rate"
        m.append([month, cost, effect, f"=C{n}-B{n}", "", f"=D{n}" if month == 1 else f"=F{n - 1}+D{n}"])

    # Чувствительность
    s = wb.create_sheet("Чувствительность")
    s.append(["Сценарий", "Множитель затрат", "Множитель эффекта", "ΣTCO", "Σэффект", "ROI", "NPV"])
    for i, (name, kc, ke) in enumerate(
        [
            ("Базовый", "=1", "=1"),
            ("Затраты +30 %", "=1+cost_shock", "=1"),
            ("Эффект 50 %", "=1", "=effect_share"),
            ("Оба сразу", "=1+cost_shock", "=effect_share"),
        ],
        start=2,
    ):
        s.append(
            [
                name,
                kc,
                ke,
                f"='ROI и NPV'!E2*B{i}",
                f"='ROI и NPV'!E3*C{i}",
                f"=(E{i}-D{i})/D{i}",
                f"=NPV(discount,'ROI и NPV'!B3*C{i}-'ROI и NPV'!B2*B{i},'ROI и NPV'!C3*C{i}-'ROI и NPV'!C2*B{i},'ROI и NPV'!D3*C{i}-'ROI и NPV'!D2*B{i})",
            ]
        )

    # Открытый стек vs коммерческий SaaS
    o = wb.create_sheet("Открытый стек vs SaaS")
    o.append(["Вариант", "Год 1", "Год 2", "Год 3", "Итого 3 года", "Комментарий"])
    o.append(
        [
            "CampusHelp на открытом ПО (TCO)",
            f"='TCO 3 года'!B{tco_row}",
            f"='TCO 3 года'!C{tco_row}",
            f"='TCO 3 года'!D{tco_row}",
            "=SUM(B2:D2)",
            "Django, PostgreSQL, Docker — 0 ₸ лицензий",
        ]
    )
    o.append(
        [
            "Коммерческий helpdesk (Zendesk Suite Team)",
            "=agents*saas_price*12*usd_kzt+saas_setup_hours*dev_rate+agents*training_hours*staff_rate",
            "=agents*saas_price*12*usd_kzt",
            "=agents*saas_price*12*usd_kzt",
            "=SUM(B3:D3)",
            "⚠️ ПДн хранятся за рубежом → не соответствует локализации 94-V; нет сообщества и kk-интерфейса в нужном виде",
        ]
    )
    o.append(["Разница (SaaS − открытый стек)", "=B3-B2", "=C3-C2", "=D3-D2", "=E3-E2", ""])

    money = '#,##0" ₸"'
    for sheet in (t, e, roi, m, s, o):
        for row in sheet.iter_rows(min_row=2):
            for c in row:
                if isinstance(c.value, str) and c.value.startswith("="):
                    c.number_format = money
        for c in sheet[1]:
            c.font = BOLD
        sheet.column_dimensions["A"].width = 44
        for col in range(2, sheet.max_column + 1):
            sheet.column_dimensions[get_column_letter(col)].width = 18
        sheet.column_dimensions[get_column_letter(sheet.max_column)].width = 60
    for cell in ("E6",):
        roi[cell].number_format = "0.0%"
    roi["E8"].number_format = "0"
    for r_ in range(2, 6):
        s[f"F{r_}"].number_format = "0.0%"
        s[f"B{r_}"].number_format = s[f"C{r_}"].number_format = "0.00"
    for r_ in range(2, 9):
        e[f"B{r_}"].number_format = e[f"C{r_}"].number_format = e[f"D{r_}"].number_format = e[f"E{r_}"].number_format = "#,##0"
    for r_ in (8,):
        for col in "BCDE":
            e[f"{col}{r_}"].number_format = money
    for col in "BCD":
        e[f"{col}7"].number_format = "0.00"
    e["A10"].alignment = Alignment(wrap_text=True)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    # openpyxl пишет формулы без вычисленных значений: просим Excel/LibreOffice пересчитать всё при открытии,
    # иначе в просмотрщиках без движка формул ячейки будут пустыми.
    wb.calculation.fullCalcOnLoad = True
    wb.save(OUT)
    return OUT


if __name__ == "__main__":
    print(build())
