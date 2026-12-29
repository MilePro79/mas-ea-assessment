"""Load and clean the rule set, the context and one case.

Reads only from data/input/ and never changes the original files.
"""

import re
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
INPUT_DIR = PROJECT_ROOT / "data" / "input"

GUARDRAILS_FILE = "context/org_guardrails_v1.1.md"
PRINCIPLES_FILE = "context/EA_Principles_v1.2.md"
PRODUCT_FILE = "context/readme_open_banking_product_description_v1.1_decrypt.md"
COMPONENTS_FILE = "context/ob_system_component_descriptions_v1.1_decrypt.md"
CONTEXT_DIAGRAM_FILE = "context/open_banking_architecture_overview_v1.1_decrypt.svg"

# Only these sections of a case description reach the prompt (whitelist).
# Order: current state, transition (optional), target state, requirements.
CASE_SECTIONS = [
    "## Current/Baseline State Description",
    "## Transition State Description",
    "## Target State Description",
    "## Non-Functional Requirements",
]
# Sections that only some cases have; missing is not an error
OPTIONAL_CASE_SECTIONS = ["## Transition State Description"]

# File extension of the case diagrams per format (None = no diagrams)
DIAGRAM_EXTENSIONS = {"text_only": None, "text_svg": ".svg", "text_mermaid": ".md"}


def input_path(relative_path):
    """Return the full path and refuse any path outside data/input/."""
    path = (INPUT_DIR / relative_path).resolve()
    if not path.is_relative_to(INPUT_DIR.resolve()):
        raise ValueError(f"Path is outside data/input/: {relative_path}")
    return path


def read_input(relative_path):
    """Read one text file from data/input/."""
    return input_path(relative_path).read_text(encoding="utf-8-sig")


def read_title(description):
    """Return the text of the header line 'Title: ...' of a case description."""
    match = re.search(r"^Title:[ \t]*(.+?)\s*$", description, flags=re.MULTILINE)
    if not match:
        raise ValueError("Header line 'Title:' not found in the case description")
    return match.group(1)


def split_sections(text, heading_start):
    """Split a Markdown text into (sections, rest).

    A section begins at a heading line that starts with heading_start and ends
    before the next heading of the same or a higher level. Lines inside code
    blocks (```) are never treated as headings.
    """
    level = len(heading_start) - len(heading_start.lstrip("#"))
    sections = []
    rest = []
    in_section = False
    in_code_block = False

    for line in text.splitlines():
        if line.startswith("```"):
            in_code_block = not in_code_block
        heading = re.match(r"(#{1,6}) ", line)
        if heading and not in_code_block and len(heading.group(1)) <= level:
            in_section = line.startswith(heading_start)
            if in_section:
                sections.append([])
        if in_section:
            sections[-1].append(line)
        else:
            rest.append(line)

    if not sections:
        raise ValueError(f"Expected section not found: {heading_start}")
    return ["\n".join(lines).strip() for lines in sections], "\n".join(rest)


def remove_sections(text, heading_start):
    """Return the text without the sections that start with this heading."""
    _, rest = split_sections(text, heading_start)
    return rest


def clean_svg(svg):
    """Remove the metadata element and the c2pa namespace attribute."""
    svg = re.sub(r"<metadata\b.*?</metadata>", "", svg, flags=re.DOTALL)
    return re.sub(r'\s+xmlns:c2pa="[^"]*"', "", svg)


def load_context(config):
    """Load rule set and product context. context_diagram is None if switched off."""
    product = read_input(PRODUCT_FILE)
    if not config["include_product_sections_12_13"]:
        product = remove_sections(product, "## 12.")
        product = remove_sections(product, "## 13.")

    components = read_input(COMPONENTS_FILE)
    if not config["include_board_considerations"]:
        components = remove_sections(components, "### Architecture-board considerations")
        # Chapters 12 and 14 are board checklists as well; chapter 13 stays
        components = remove_sections(components, "## 12.")
        components = remove_sections(components, "## 14.")

    context_diagram = None
    if config["include_context_diagram"]:
        context_diagram = clean_svg(read_input(CONTEXT_DIAGRAM_FILE))

    return {
        "guardrails": read_input(GUARDRAILS_FILE),
        "principles": read_input(PRINCIPLES_FILE),
        "product": product,
        "components": components,
        "context_diagram": context_diagram,
    }


def load_case(config):
    """Load one case. The result contains no folder name and no file name."""
    folder = config["case_folder"]
    file_start = f"{config['case_group']}/{folder}/{folder}"

    description = read_input(f"{file_start}-description.md")
    # The title is the first line of the case part; the other header lines are left out
    texts = [f"Title: {read_title(description)}"]
    for heading in CASE_SECTIONS:
        if heading in OPTIONAL_CASE_SECTIONS and not has_heading(description, heading):
            continue
        sections, _ = split_sections(description, heading)
        texts.extend(sections)

    case = {
        "number": "Case 1",  # neutral, independent of the real folder name
        "description": "\n\n".join(texts),
        "baseline_diagram": None,
        "transition_diagram": None,
        "target_diagram": None,
    }

    if config["format"] not in DIAGRAM_EXTENSIONS:
        raise ValueError(f"Unknown format: {config['format']}")
    extension = DIAGRAM_EXTENSIONS[config["format"]]
    if extension:
        for state in ["baseline", "transition", "target"]:
            relative_path = f"{file_start}-{state}{extension}"
            # The transition diagram is optional (file names are an assumption)
            if state == "transition" and not input_path(relative_path).exists():
                continue
            diagram = read_input(relative_path)
            if extension == ".svg":
                diagram = clean_svg(diagram)
            case[f"{state}_diagram"] = diagram
    return case


def input_files(config):
    """Return the paths (relative to data/input/) that load_context and load_case read.

    Used to log a SHA-256 checksum of each input file. Must follow the same
    switches as load_context and load_case.
    """
    files = [GUARDRAILS_FILE, PRINCIPLES_FILE, PRODUCT_FILE, COMPONENTS_FILE]
    if config["include_context_diagram"]:
        files.append(CONTEXT_DIAGRAM_FILE)

    folder = config["case_folder"]
    file_start = f"{config['case_group']}/{folder}/{folder}"
    files.append(f"{file_start}-description.md")
    extension = DIAGRAM_EXTENSIONS[config["format"]]
    if extension:
        for state in ["baseline", "transition", "target"]:
            relative_path = f"{file_start}-{state}{extension}"
            if state == "transition" and not input_path(relative_path).exists():
                continue
            files.append(relative_path)
    return files


def has_heading(text, heading_start):
    """True if a heading line starts with heading_start (outside code blocks)."""
    try:
        split_sections(text, heading_start)
        return True
    except ValueError:
        return False
