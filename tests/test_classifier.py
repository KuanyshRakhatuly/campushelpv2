from helpdesk.classifier import CategorySpec, classify_baseline, classify_llm, redact

CATS = [
    CategorySpec("scholarship", "Стипендия", "Бухгалтерия", ("стипенд", "шәкіртақы", "scholarship")),
    CategorySpec("wifi", "Wi-Fi", "IT", ("wifi", "wi-fi", "интернет", "желі")),
    CategorySpec("dorm-repair", "Ремонт", "Общежитие", ("сломал", "кран", "отоплен")),
]


def test_redact_removes_personal_data():
    text = "Мой ИИН 990101300123, тел +7 701 123 45 67, почта a.b@mail.kz, карта 4400 4300 1234 5678"
    clean = redact(text)
    assert "990101300123" not in clean
    assert "701" not in clean
    assert "a.b@mail.kz" not in clean
    assert "4400" not in clean
    assert "[ИИН]" in clean and "[EMAIL]" in clean


def test_baseline_matches_stems_in_any_language():
    assert classify_baseline("Не пришла стипендия за ноябрь", CATS).code == "scholarship"
    assert classify_baseline("Шәкіртақы түспеді", CATS).code == "scholarship"
    assert classify_baseline("Eduroam wifi does not connect", CATS).code == "wifi"


def test_baseline_returns_none_when_no_keywords():
    pred = classify_baseline("Здравствуйте", CATS)
    assert pred.code is None
    assert pred.confidence == 0


def test_llm_falls_back_to_baseline_when_unavailable():
    pred = classify_llm("Сломался кран в комнате", CATS, base_url="http://127.0.0.1:9/v1", model="x", timeout=0.5)
    assert pred.source == "llm_fallback"
    assert pred.code == "dorm-repair"
