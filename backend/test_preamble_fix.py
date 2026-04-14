"""Quick smoke test for the contact extraction preamble fix."""

from ats_checker.core.errors import ProviderError
from ats_checker.core.models import LayoutReport, ParseResult, Section
from ats_checker.pipeline.stage3_extraction import EntityExtractor


class NoLLM:
    def extract(self, text: str, schema: type) -> None:
        raise ProviderError("not configured")


raw_text = "\n".join(
    [
        "Joshua Zebrowski",
        "Mobile: +44 7534925234, Email: josh@zebrowski.me",
        "LinkedIn: https://www.linkedin.com/in/joshua-zebrowski/",
        "",
        "PROFILE",
        "I am a passionate computer science student pursuing a BSc.",
        "",
        "TECHNICAL SKILLS",
        "Languages: Java, Python, TypeScript",
    ]
)

layout = LayoutReport(
    parse_result=ParseResult(raw_text=raw_text, reading_order_text=raw_text),
    sections=[
        Section(
            heading="PROFILE",
            canonical_name="summary",
            text="I am a passionate computer science student pursuing a BSc.",
        ),
        Section(
            heading="TECHNICAL SKILLS",
            canonical_name="skills",
            text="Languages: Java, Python, TypeScript",
        ),
    ],
)

record = EntityExtractor(llm_extractor=NoLLM()).process(layout)  # type: ignore[arg-type]

assert record.contact.name == "Joshua Zebrowski", f"name={record.contact.name!r}"
assert record.contact.email == "josh@zebrowski.me", f"email={record.contact.email!r}"
assert record.contact.phone == "+44 7534925234", f"phone={record.contact.phone!r}"
print("ALL ASSERTIONS PASSED")
