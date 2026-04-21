from app.providers.langchain_chat import build_rag_prompt


def test_build_rag_prompt_includes_multilingual_and_clarification_rules() -> None:
    prompt = build_rag_prompt(
        question="Navro'z qaysi davlatlarda ishlaydi?",
        context=["Kompaniya O'zbekiston, Qozog'iston va Qirg'izistonda faol."],
    )
    assert "same language and script" in prompt
    assert "clarifying question first" in prompt
    assert "Do not invent facts" in prompt
    assert "Question:\nNavro'z qaysi davlatlarda ishlaydi?" in prompt


def test_build_rag_prompt_adds_cyrillic_script_requirement() -> None:
    prompt = build_rag_prompt(
        question="Компаниянинг стандарт SLA uptime кўрсаткичи қанча?",
        context=["Standart SLA 99.9 foiz."],
    )
    assert "answer fully in Cyrillic script" in prompt


def test_build_rag_prompt_adds_english_language_requirement() -> None:
    prompt = build_rag_prompt(
        question="What is the current headcount?",
        context=["Current headcount is 185 employees."],
    )
    assert "Answer in English" in prompt
