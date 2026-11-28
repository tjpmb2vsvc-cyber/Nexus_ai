
import json
import re
import hashlib
from pathlib import Path
from datetime import datetime, timezone
from urllib.parse import urlparse

import argostranslate.package
import argostranslate.translate

INPUT = Path("discoveries.json")
OUTPUT = Path("generated_scripts.json")

MIN_SUMMARY_WORDS = 15
MAX_TITLE_WORDS = 35

HOOKS = [
    "This story raises an intriguing question:",
    "Scientists have reported something unusual:",
    "Here is why this development deserves attention:",
    "A fascinating discovery is drawing attention:",
    "The details behind this story are worth exploring:"
]


def clean(text):
    text = re.sub(r"<[^>]+>", " ", str(text or ""))
    return re.sub(r"\s+", " ", text).strip()


def word_count(text):
    return len(re.findall(r"\b[\w'-]+\b", text))


def ensure_translation_model():
    source = argostranslate.translate.get_language_from_code("en")
    target = argostranslate.translate.get_language_from_code("es")

    if source and target and source.get_translation(target):
        print("Translation model already installed.")
        return

    print("Installing English-Spanish translation model...")

    argostranslate.package.update_package_index()
    packages = argostranslate.package.get_available_packages()

    match = next(
        (
            package for package in packages
            if package.from_code == "en"
            and package.to_code == "es"
        ),
        None
    )

    if match is None:
        raise RuntimeError("English-Spanish model unavailable.")

    package_path = match.download()
    argostranslate.package.install_from_path(package_path)

    print("Translation model installed.")


def translate(text):
    if not text:
        return ""

    result = argostranslate.translate.translate(
        text, "en", "es"
    )

    if not result:
        raise RuntimeError("Translation returned empty text.")

    return clean(result)


def valid_url(url):
    try:
        parsed = urlparse(url)
        return (
            parsed.scheme == "https"
            and bool(parsed.netloc)
            and "." in parsed.netloc
        )
    except Exception:
        return False


def validate_story(story):
    if not isinstance(story, dict):
        return "Invalid story format."

    title = clean(story.get("title"))
    summary = clean(story.get("summary"))
    url = clean(story.get("url"))

    if not title:
        return "Missing title."

    if word_count(title) > MAX_TITLE_WORDS:
        return "Title too long."

    if word_count(summary) < MIN_SUMMARY_WORDS:
        return "Insufficient source information."

    if not valid_url(url):
        return "Invalid source URL."

    return None


def create_hook(title, summary, index):
    first_sentence = re.split(
        r"(?<=[.!?])\s+", summary
    )[0]

    prefix = HOOKS[index % len(HOOKS)]

    return f"{prefix} {first_sentence}"


def calculate_duration(text):
    words = word_count(text)

    # Approximate narration speed: 135 words/minute.
    seconds = round(words / 135 * 60)

    return max(20, min(seconds, 60))


def create_script(story, index):
    title = clean(story["title"])
    summary = clean(story["summary"])
    url = clean(story["url"])

    hook = create_hook(title, summary, index)

    narration = (
        f"{hook} "
        f"{summary} "
        "The original source provides the details behind "
        "this story. Understanding the evidence is essential "
        "before drawing conclusions."
    )

    description = (
        f"Explore the facts behind {title}. "
        "Follow the original source for more information."
    )

    spanish = {
        "language": "es",
        "title": translate(title),
        "hook": translate(hook),
        "narration": translate(narration),
        "duration_target_seconds": calculate_duration(narration),
        "description": translate(description),
        "hashtags": [
            "#Curiosidades",
            "#Ciencia",
            "#Descubrimientos"
        ],
        "sources": [url]
    }

    english = {
        "language": "en",
        "title": title,
        "hook": hook,
        "narration": narration,
        "duration_target_seconds": calculate_duration(narration),
        "description": description,
        "hashtags": [
            "#Curiosities",
            "#Science",
            "#Discoveries"
        ],
        "sources": [url]
    }

    story_id = hashlib.sha256(
        url.encode("utf-8")
    ).hexdigest()[:16]

    return {
        "id": story_id,
        "status": "draft",
        "approved": False,
        "es": spanish,
        "en": english,
        "quality_control": {
            "source_present": True,
            "summary_sufficient": True,
            "translation_review_required": True,
            "fact_check_required": True,
            "publication_ready": False
        },
        "translation_engine": "Argos Translate",
        "fact_check_required": True
    }


def main():
    if not INPUT.exists():
        raise SystemExit("discoveries.json not found.")

    data = json.loads(
        INPUT.read_text(encoding="utf-8")
    )

    stories = data.get("items", [])

    if not stories:
        raise SystemExit("No research stories available.")

    ensure_translation_model()

    drafts = []
    rejected = []
    seen_urls = set()

    for index, story in enumerate(stories):
        reason = validate_story(story)

        if reason:
            rejected.append({
                "title": clean(story.get("title"))
                if isinstance(story, dict) else "",
                "reason": reason
            })
            continue

        url = clean(story["url"]).rstrip("/")

        if url in seen_urls:
            rejected.append({
                "title": clean(story["title"]),
                "reason": "Duplicate source."
            })
            continue

        seen_urls.add(url)

        try:
            draft = create_script(story, len(drafts))

            drafts.append(draft)

            print("Generated:", draft["id"])

        except Exception as error:
            print("Draft error:", error)

            rejected.append({
                "title": clean(story.get("title")),
                "reason": str(error)
            })

    result = {
        "generated_at": datetime.now(
            timezone.utc
        ).isoformat(),
        "total_drafts": len(drafts),
        "total_rejected": len(rejected),
        "notice": (
            "Machine translation. "
            "Human review and fact-checking required."
        ),
        "items": drafts,
        "rejected": rejected
    }

    OUTPUT.write_text(
        json.dumps(
            result,
            ensure_ascii=False,
            indent=2
        ),
        encoding="utf-8"
    )

    print("\nBILINGUAL GENERATION COMPLETED")
    print("Generated:", len(drafts))
    print("Rejected:", len(rejected))
    print("Publication approved: 0")


if __name__ == "__main__":
    main()
