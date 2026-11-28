
import json
import re
from pathlib import Path
from datetime import datetime, timezone

import argostranslate.package
import argostranslate.translate

INPUT = Path("discoveries.json")
OUTPUT = Path("generated_scripts.json")


def clean(text):
    return re.sub(r"\s+", " ", text or "").strip()


def ensure_translation_model():
    source = argostranslate.translate.get_language_from_code("en")
    target = argostranslate.translate.get_language_from_code("es")

    if source and target and source.get_translation(target):
        return

    print("Installing English-Spanish model...")
    argostranslate.package.update_package_index()

    packages = argostranslate.package.get_available_packages()

    match = next(
        (p for p in packages
         if p.from_code == "en" and p.to_code == "es"),
        None
    )

    if match is None:
        raise RuntimeError("Translation model unavailable")

    argostranslate.package.install_from_path(match.download())


def translate(text):
    if not text:
        return ""
    return argostranslate.translate.translate(text, "en", "es")


def make_script(story):
    title = clean(story.get("title", ""))
    summary = clean(story.get("summary", ""))
    url = story.get("url", "")

    es_title = translate(title)
    es_summary = translate(summary or title)

    english = {
        "language": "en",
        "title": title,
        "hook": f"What makes this discovery so surprising? {title}",
        "narration": (
            f"Here is a story worth investigating: {title}. "
            f"The source reports: {summary or title}. "
            "Check the original evidence before reaching a conclusion. "
            "What would you investigate next?"
        ),
        "duration_target_seconds": 45,
        "description": f"Explore the story behind {title}.",
        "hashtags": ["#Curiosities", "#Mysteries", "#Discovery"],
        "sources": [url]
    }

    spanish = {
        "language": "es",
        "title": es_title,
        "hook": f"¿Qué hace tan sorprendente este descubrimiento? {es_title}",
        "narration": (
            f"Esta es una historia que merece investigarse: {es_title}. "
            f"La fuente informa de lo siguiente: {es_summary}. "
            "Hay que comprobar las pruebas antes de sacar conclusiones. "
            "¿Qué investigarías a continuación?"
        ),
        "duration_target_seconds": 45,
        "description": f"Descubre la historia de {es_title}.",
        "hashtags": ["#Curiosidades", "#Misterios", "#Descubrimientos"],
        "sources": [url]
    }

    return {
        "id": re.sub(
            r"[^a-z0-9]+", "-", title.lower()
        ).strip("-")[:60],
        "status": "draft",
        "approved": False,
        "es": spanish,
        "en": english,
        "translation_engine": "Argos Translate",
        "fact_check_required": True
    }


def main():
    if not INPUT.exists():
        raise SystemExit("discoveries.json not found")

    data = json.loads(INPUT.read_text(encoding="utf-8"))
    stories = data.get("items", [])

    if not stories:
        raise SystemExit("No research stories available")

    ensure_translation_model()

    drafts = []

    for story in stories:
        if story.get("url", "").startswith("https://"):
            try:
                drafts.append(make_script(story))
            except Exception as error:
                print("Draft error:", error)

    result = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "total_drafts": len(drafts),
        "notice": "Machine translation. Verify before publication.",
        "items": drafts
    }

    OUTPUT.write_text(
        json.dumps(result, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )

    print("Bilingual generation completed.")
    print("Drafts generated:", len(drafts))


if __name__ == "__main__":
    main()
