import re


VISUAL_REQUEST_PATTERN = re.compile(
    r"\b(?:"
    r"diagram|flow[\s-]?chart|workflow|schematic|infographic|"
    r"visuali[sz](?:e|ation)|visual|draw|illustrat(?:e|ion)|"
    r"image|picture|fig(?:ure)?s?|chart|graph|plot|histogram|heat[\s-]?map|"
    r"scatter[\s-]?plot|box[\s-]?plot|forest plot|volcano plot|"
    r"roc curve|confusion matrix"
    r")\b",
    re.IGNORECASE,
)

TABLE_REQUEST_PATTERN = re.compile(
    r"\b(?:table|tables|tabular data|rows and columns|data grid)\b",
    re.IGNORECASE,
)

GRAPH_REQUEST_PATTERN = re.compile(
    r"\b(?:graph|chart|plot|histogram|heat[\s-]?map|scatter[\s-]?plot|"
    r"box[\s-]?plot|forest plot|volcano plot|roc curve|confusion matrix)\b",
    re.IGNORECASE,
)

DIAGRAM_REQUEST_PATTERN = re.compile(
    r"\b(?:diagram|flow[\s-]?chart|workflow|schematic|"
    r"draw|illustrat(?:e|ion)|visuali[sz](?:e|ation))\b",
    re.IGNORECASE,
)

EXCERPT_REQUEST_PATTERN = re.compile(
    r"\b(?:quote|quotation|exact (?:text|wording|passage)|"
    r"source (?:text|passage)|extracted text|show (?:me )?(?:the )?passage)\b",
    re.IGNORECASE,
)


def requests_visual(question: str) -> bool:
    return bool(VISUAL_REQUEST_PATTERN.search(question))


def requests_tables(question: str) -> bool:
    return bool(TABLE_REQUEST_PATTERN.search(question))


def requests_graph(question: str) -> bool:
    return bool(GRAPH_REQUEST_PATTERN.search(question))


def requests_diagram(question: str) -> bool:
    return bool(DIAGRAM_REQUEST_PATTERN.search(question))


def requests_excerpts(question: str) -> bool:
    return bool(EXCERPT_REQUEST_PATTERN.search(question))
