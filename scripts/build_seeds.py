"""Reproducible, editorially authored starting universe. Not machine-inferred truth."""

import json
from pathlib import Path
from backend.models import Bundle, Question, Concept, Source, Claim, Relationship

ROOT = Path(__file__).resolve().parents[1]
DATE = "2026-12-09T00:00:00Z"


def build():
    records = []
    sources = [
        ("nothingness", "Nothingness"),
        ("consciousness", "Consciousness"),
        ("computational-mind", "The Computational Theory of Mind"),
        ("dualism", "Dualism"),
        ("freewill", "Free Will"),
        ("time", "Time"),
        ("philosophy-mathematics", "Philosophy of Mathematics"),
    ]
    for slug, title in sources:
        records.append(
            Source(
                id=f"src:sep:{slug}",
                title=title,
                url=f"https://plato.stanford.edu/entries/{slug}/",
                license="Copyright Stanford Encyclopedia of Philosophy; link and bibliographic metadata only",
                attribution="Stanford Encyclopedia of Philosophy; consult linked author and citation information",
                metadata={
                    "role": "background reading, not blanket evidence for editorial relationships",
                    "checked_on": "2026-12-09",
                },
            )
        )
    concepts = [
        (
            "existence",
            "Existence",
            ["Philosophy", "Theology"],
            "nothingness",
            "Existence",
            "What it means for something to be.",
        ),
        (
            "consciousness",
            "Consciousness",
            ["Neuroscience", "Philosophy"],
            "consciousness",
            "Consciousness",
            "The topic of subjective experience and awareness.",
        ),
        (
            "computation",
            "Computation",
            ["Computer science", "Mathematics"],
            "computational-mind",
            "Computation",
            "The study of processes that transform information according to rules.",
        ),
        (
            "reality",
            "Reality",
            ["Philosophy", "Physics"],
            "nothingness",
            "Reality",
            "An inquiry into what exists and how it is represented.",
        ),
        (
            "matter",
            "Matter",
            ["Physics"],
            "",
            "Matter",
            "A starting concept for investigating the physical world.",
        ),
        (
            "time",
            "Time",
            ["Physics", "Philosophy"],
            "time",
            "Time",
            "Order, duration and change as subjects of inquiry.",
        ),
        (
            "infinity",
            "Infinity",
            ["Mathematics", "Philosophy"],
            "philosophy-mathematics",
            "Infinity",
            "Unboundedness and infinite structures.",
        ),
        (
            "self",
            "Personal identity",
            ["Psychology", "Philosophy"],
            "consciousness",
            "Personal identity",
            "Questions of continuity and identity of persons.",
        ),
        (
            "soul",
            "Soul",
            ["Theology", "Philosophy"],
            "dualism",
            "Soul",
            "A concept with differing meanings across religious and philosophical traditions.",
        ),
        (
            "desire",
            "Desire",
            ["Psychology", "Biology"],
            "",
            "Desire",
            "Motivation, wanting and their interpretation.",
        ),
        (
            "agency",
            "Free will",
            ["Philosophy", "Psychology"],
            "freewill",
            "Free will",
            "Control, choice and responsibility as contested concepts.",
        ),
        (
            "knowledge",
            "Knowledge",
            ["Philosophy"],
            "",
            "Epistemology",
            "The study of knowledge, justification and their limits.",
        ),
        (
            "mathematics",
            "Mathematics",
            ["Mathematics", "Philosophy"],
            "philosophy-mathematics",
            "Mathematics",
            "Inquiry into mathematical structures and the status of mathematical objects.",
        ),
        (
            "information",
            "Information",
            ["Computer science", "Physics"],
            "computational-mind",
            "Information",
            "A term whose formal and ordinary senses must be distinguished.",
        ),
        (
            "life",
            "Life",
            ["Biology", "Philosophy"],
            "",
            "Life",
            "The subject of questions about living systems and their boundaries.",
        ),
        (
            "causation",
            "Causation",
            ["Philosophy", "Physics"],
            "freewill",
            "Causality",
            "Questions about dependence, explanation and cause.",
        ),
        (
            "emergence",
            "Emergence",
            ["Biology", "Physics", "Philosophy"],
            "consciousness",
            "Emergence",
            "A family of ideas about relations between parts and wholes.",
        ),
        (
            "belief",
            "Religious belief",
            ["Theology", "Psychology"],
            "dualism",
            "Religious belief",
            "Belief situated within particular traditions; no universal religious position is assumed.",
        ),
        (
            "entropy",
            "Entropy",
            ["Physics", "Mathematics"],
            "time",
            "Entropy",
            "A concept used in thermodynamics and information theory, with distinct definitions.",
        ),
    ]
    for key, title, disc, src, article, summary in concepts:
        records.append(
            Concept(
                id=f"c:{key}",
                title=title,
                disciplines=disc,
                sources=[f"src:sep:{src}"] if src else [],
                article_title=article,
                summary=summary,
            )
        )
    questions = [
        (
            "existence",
            "Why does anything exist at all?",
            ["existence", "causation", "reality"],
        ),
        ("consciousness", "What is consciousness?", ["consciousness", "self"]),
        (
            "beyond-biology",
            "Can consciousness exist outside biology?",
            ["consciousness", "life", "computation"],
        ),
        ("reality", "What is reality?", ["reality", "knowledge"]),
        ("matter", "What is matter?", ["matter", "reality"]),
        ("time", "What is time?", ["time", "causation"]),
        ("infinity", "What is infinity?", ["infinity", "mathematics"]),
        ("self", "What constitutes the self?", ["self", "consciousness"]),
        ("soul", "What is the soul?", ["soul", "belief", "self"]),
        ("computation", "What is computation?", ["computation", "information"]),
        ("machines", "Can machines experience?", ["computation", "consciousness"]),
        ("desire", "Why do humans experience desire?", ["desire", "life", "self"]),
        ("free-will", "Do humans possess free will?", ["agency", "causation"]),
        ("knowledge", "What can we truly know?", ["knowledge", "reality"]),
        (
            "mathematics",
            "Is mathematics invented or discovered?",
            ["mathematics", "infinity"],
        ),
        ("information", "Is information physical?", ["information", "matter"]),
        (
            "life",
            "What distinguishes living from nonliving systems?",
            ["life", "matter"],
        ),
        (
            "emergence",
            "How can wholes differ from their parts?",
            ["emergence", "life", "matter"],
        ),
        (
            "causation",
            "What does it mean for one thing to cause another?",
            ["causation", "time"],
        ),
        ("arrow", "Why does time seem to have a direction?", ["time", "entropy"]),
        (
            "limits",
            "Are there limits to what can be computed?",
            ["computation", "infinity", "mathematics"],
        ),
        (
            "identity",
            "How do we remain ourselves through change?",
            ["self", "time", "life"],
        ),
        ("belief", "How do faith and reason relate?", ["belief", "knowledge"]),
        (
            "meaning",
            "Can meaning be reduced to information?",
            ["information", "consciousness", "knowledge"],
        ),
        (
            "observation",
            "How does observation shape what we can know?",
            ["knowledge", "matter", "consciousness"],
        ),
    ]
    lookup = {r.id: r for r in records}
    for key, text, cs in questions:
        nodes = [lookup[f"c:{c}"] for c in cs]
        question = Question(
            id=f"q:{key}",
            text=text,
            concepts=[n.id for n in nodes],
            disciplines=sorted({d for n in nodes for d in n.disciplines}),
            sources=sorted({s for n in nodes for s in n.sources}),
        )
        records.append(question)
        for node in nodes:
            records.append(
                Relationship(
                    id=f"r:{key}:{node.id}",
                    source=question.id,
                    target=node.id,
                    type="RELATED_TO",
                    provenance="editorial",
                    justification=f"Editorial reading route: this question invites investigation of {node.title.lower()}. This connection has not undergone independent review.",
                )
            )
    bridges = [
        (
            "existence",
            "reality",
            "Asking why anything exists invites a prior inquiry into what counts as real.",
        ),
        (
            "existence",
            "time",
            "An explanation of existence may raise questions about beginnings and temporal explanation.",
        ),
        (
            "existence",
            "soul",
            "Some traditions approach existence through spiritual accounts; this route invites comparison without endorsing them.",
        ),
        (
            "existence",
            "infinity",
            "Questions about a first explanation invite comparison with infinite regresses.",
        ),
        (
            "existence",
            "consciousness",
            "Move from the existence of a world to the existence of an experienced world; this is a proposed exploratory route.",
        ),
        (
            "consciousness",
            "machines",
            "Whether machines could experience depends on how experience is understood.",
        ),
        (
            "consciousness",
            "beyond-biology",
            "Both questions concern the possible scope of experience.",
        ),
        (
            "consciousness",
            "self",
            "Experience and personal identity offer intersecting questions without being identical.",
        ),
        (
            "soul",
            "belief",
            "The meaning of soul varies with traditions and their approaches to faith and reason.",
        ),
        (
            "time",
            "arrow",
            "The direction of time is a more specific question within inquiry into time.",
        ),
        (
            "computation",
            "limits",
            "The limits of computation are a narrower inquiry into computation.",
        ),
    ]
    for a, b, why in bridges:
        records.append(
            Relationship(
                id=f"r:bridge:{a}:{b}",
                source=f"q:{a}",
                target=f"q:{b}",
                type="RELATED_TO",
                justification=why,
                provenance="editorial",
            )
        )
    claims = [
        (
            "dualism",
            "Mind-body dualism treats the mental and physical as fundamentally different kinds.",
            "philosophical_argument",
            "dualism",
            "soul",
        ),
        (
            "soul-belief",
            "Some religious traditions hold that a soul can survive bodily death; this is a tradition-dependent belief, not an established empirical result.",
            "religious_belief",
            "dualism",
            "soul",
        ),
        (
            "computational",
            "The computational theory of mind proposes that at least some mental processes are computational.",
            "hypothesis",
            "computational-mind",
            "computation",
        ),
        (
            "states",
            "Ordinary waking and sleeping involve different states of consciousness.",
            "empirical",
            "consciousness",
            "consciousness",
        ),
    ]
    for key, text, status, src, concept in claims:
        records.append(
            Claim(
                id=f"claim:{key}",
                text=text,
                epistemic_status=status,
                sources=[f"src:sep:{src}"],
                concepts=[f"c:{concept}"],
                disciplines=lookup[f"c:{concept}"].disciplines,
            )
        )
        records.append(
            Relationship(
                id=f"r:claim:{key}",
                source=f"c:{concept}",
                target=f"claim:{key}",
                type="RELATED_TO",
                provenance="editorial",
                justification="Editorially selected position or observation for comparison; consult the source and epistemic category.",
                evidence=[f"src:sep:{src}"],
            )
        )
    for r in records:
        r.created_at = r.updated_at = DATE
        if isinstance(r, Source):
            r.retrieved_at = DATE
    return Bundle(records=records)


if __name__ == "__main__":
    path = ROOT / "knowledge/curated/genesis.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(build().model_dump_json(indent=2), encoding="utf-8")
    print(path)
