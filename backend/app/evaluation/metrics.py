def topic_coverage(answer: str, expected_topics: list[str]) -> float:
    if not expected_topics:
        return 1.0
    lowered = answer.lower()
    matched = sum(topic.lower() in lowered for topic in expected_topics)
    return matched / len(expected_topics)


def mean(values: list[float]) -> float:
    return sum(values) / len(values) if values else 0.0
