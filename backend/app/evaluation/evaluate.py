import json
from pathlib import Path
from app.services.gemini_service import GeminiService


def run_evaluation(context=None):
    questions_path = Path(__file__).with_name("questions.json")
    questions = json.loads(questions_path.read_text(encoding="utf-8"))
    service = GeminiService()
    results = []
    for item in questions:
        answer = service.answer(item["question"], context or [], {})
        results.append({"question": item["question"], "answer": answer})
    return results


if __name__ == "__main__":
    print(json.dumps(run_evaluation(), indent=2))
