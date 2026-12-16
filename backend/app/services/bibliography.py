"""Local PDF publication details and bibliography. No external lookups."""
import re
from pathlib import Path
from urllib.parse import quote
from xml.etree import ElementTree

DOI = re.compile(r"\b10\.\d{4,9}/[-._;()/:A-Z0-9]+", re.I)
HEADING = re.compile(r"(?im)^\s*(?:[\dIVX]+\.?\s+)?(?:references(?: cited)?|bibliography|works cited)\s*:?\s*$")
YEAR = r"(?:18|19|20)\d{2}"


def xmp_fields(xml):
    """Read Dublin Core and PRISM fields, including attribute-style XMP."""
    if not xml or len(xml) > 2_000_000 or b"<!DOCTYPE" in xml.upper():
        return {}
    fields = {}
    names = {"publicationname": "journal", "publicationdate": "publicationdate",
             "publisher": "publisher", "doi": "doi", "url": "url",
             "creator": "authors", "title": "title", "volume": "volume",
             "number": "issue", "pagerange": "pages"}
    for node in ElementTree.fromstring(xml).iter():
        for tag, value in [(node.tag, None), *node.attrib.items()]:
            namespace, _, local = tag.rpartition("}")
            if "purl.org/dc/" not in namespace and "prismstandard.org" not in namespace:
                continue
            key = names.get(local.lower())
            if key and key not in fields:
                values = [value] if value else [s.strip() for s in node.itertext() if s.strip()]
                if values:
                    fields[key] = "; ".join(values) if key == "authors" else values[0]
    return fields


def doi_in(text):
    match = DOI.search(text)
    if not match:
        return ""
    value = match[0].rstrip(".,;:")
    while value.endswith(")") and value.count(")") > value.count("("):
        value = value[:-1]
    return value


def publication(title, authors, filename, first, metadata=None):
    meta = {str(k).lower().strip("/"): str(v).strip() for k, v in (metadata or {}).items() if v}
    front = HEADING.split(first, 1)[0][:5000]
    header = re.split(r"(?im)^\s*(?:abstract|introduction)\b", front, 1)[0]

    def field(*labels):
        for label in labels:
            if meta.get(label):
                return meta[label]
            match = re.search(rf"(?im)^\s*{label}[ \t]*[:=][ \t]*([^\n]+)", header)
            if match:
                return match[1].strip()
        return ""

    generic = re.fullmatch(r"(?:paper|document|untitled|article|research paper)[ _-]*\d*", (title or "").strip(), re.I)
    if not title or generic:
        candidate = next((s.strip() for s in header.splitlines() if 10 <= len(s.strip()) <= 220
                          and not re.search(r"(?i)https?://|@|©|^\s*(?:doi|journal|vol\b|published|arxiv|publisher|author|year|copyright|proceedings|abstract)\b", s)
                          and not s.strip().endswith(".")), "")
        title = field("title") or candidate or Path(filename).stem
    byline = field("authors", "author") or "; ".join(authors or [])
    if byline.count(",") and all(len(part.split()) >= 2 for part in byline.split(",")):
        byline = byline.replace(",", ";")
    names = [s.strip() for s in re.split(r"\s*(?:;|\band\b|&)\s*", byline) if s.strip()]
    doi = doi_in(field("doi", "prism:doi")) or doi_in(header)
    year = re.search(YEAR, field("year", "publication year", "publicationdate", "prism:publicationdate"))
    if not year:
        year = re.search(rf"(?i)(?:©|copyright|published|publication date|year)\D{{0,35}}({YEAR})", front)
    if not year:
        year = re.search(rf"\(({YEAR})\)", header[:450])
    journal = field("journal", "journal name", "prism:publicationname")
    if not journal:
        match = re.search(r"(?im)^((?:[\w&-]+ ){0,5}Journal of [^\n,]{3,95}?)(?=\s+(?:Vol\b|\d)|,|$)", header)
        journal = match[1].strip() if match else ""
    publisher = field("publisher", "dc:publisher")
    if not publisher:
        match = re.search(r"(?i)published by[ \t]+([^\n]{2,100})", front)
        publisher = match[1].strip().rstrip(".") if match else ""
    url = field("article url", "paper url", "url", "prism:url")
    if doi:
        url = "https://doi.org/" + quote(doi, safe="/:;()")
    elif not re.fullmatch(r"https?://[^\s]+", url, re.I):
        arxiv = re.search(r"(?i)arxiv:\s*(\d{4}\.\d{4,5}(?:v\d+)?)", front)
        url = "https://arxiv.org/abs/" + arxiv[1] if arxiv else ""
    return dict(title=title.strip(), authors=names, year=int(year[1] if year.lastindex else year[0]) if year else None,
                volume=field("volume"), issue=field("issue"), pages=field("pages", "page range"),
                journal=journal, publisher=publisher, doi=doi, url=url)


def references(pages):
    entries = []
    active = False
    numbered = False
    for page in pages:
        text = page["text"]
        if not active:
            match = HEADING.search(text)
            if not match:
                continue
            active = True
            text = text[match.end():]
        for raw in text.splitlines():
            line = raw.strip()
            if re.fullmatch(r"(?i)(?:appendix(?: [A-Z])?|acknowledg[e]?ments|supplementary materials?)", line):
                return entries
            if not line or line.isdigit():
                continue
            marker = re.match(r"^(?:\[\d+\]|\d+[.)]\s+)", line)
            numbered |= bool(marker)
            author = re.match(r"^[A-ZÀ-Þ][\w'’-]+,\s*[A-Z]\.", line)
            if marker or not entries or (author and not numbered):
                entries.append({"page": page["page"], "text": line})
            else:
                entries[-1]["text"] += " " + line
    return entries


def formats(p):
    apa_names, ieee_names, bib_names = [], [], []
    for name in p["authors"]:
        if "," in name:
            family, given = name.split(",", 1)
        else:
            given, _, family = name.rpartition(" ")
        initials = " ".join(word[0].upper() + "." for word in given.split())
        apa_names.append(f"{family}, {initials}" if initials else family)
        ieee_names.append((initials + " " + family).strip())
        bib_names.append(f"{family}, {given.strip()}" if given else family)

    def join(names, conjunction):
        if len(names) < 2:
            return "".join(names)
        return ", ".join(names[:-1]) + ("," if len(names) > 2 or conjunction == "&" else "") + f" {conjunction} " + names[-1]

    year = str(p["year"] or "n.d.")
    title = p["title"].rstrip(".")
    venue = p["journal"] or p["publisher"]
    apa = (join(apa_names, "&").rstrip(".") + ". " if apa_names else title + ". ") + f"({year})."
    if apa_names:
        apa += " " + title + "."
    if venue:
        apa += " " + venue.rstrip(".")
        if p.get("volume"):
            apa += ", " + p["volume"] + (f"({p['issue']})" if p.get("issue") else "")
        if p.get("pages"):
            apa += ", " + p["pages"]
        apa += "."
    apa = (apa + " " + p["url"]).strip()
    ieee = "[1] " + (join(ieee_names, "and") + ", " if ieee_names else "") + f"“{title},” "
    extra = [prefix + p[key] for key, prefix in (("volume", "vol. "), ("issue", "no. "), ("pages", "pp. ")) if p.get(key)]
    ieee += ", ".join(filter(None, [venue, *extra, year]))
    ieee += (", doi: " + p["doi"] + ".") if p["doi"] else (". " + p["url"]).strip()
    kind = "article" if p["journal"] else "misc"
    key = re.sub("[^a-zA-Z0-9]", "", p["id"])
    fields = dict(title=title, author=" and ".join(bib_names), year=p["year"],
                  volume=p.get("volume"), number=p.get("issue"), pages=p.get("pages"),
                  journal=p["journal"], publisher=p["publisher"], doi=p["doi"], url=p["url"])
    lines = []
    for field, value in fields.items():
        if value:
            clean = re.sub(r"[{}\\]", "", str(value))
            clean = re.sub(r"([%&#_$])", r"\\\1", clean)
            lines.append(f"  {field} = {{{clean}}}")
    return {"apa": apa, "ieee": ieee, "bibtex": f"@{kind}{{paper{key},\n" + ",\n".join(lines) + "\n}"}
