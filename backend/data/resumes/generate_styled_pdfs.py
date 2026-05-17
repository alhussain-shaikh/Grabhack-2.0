from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import simpleSplit
from reportlab.pdfgen import canvas


BASE_DIR = Path(__file__).resolve().parent
PDF_DIR = BASE_DIR / "pdf"
PDF_DIR.mkdir(parents=True, exist_ok=True)


def parse_resume_text(text: str):
    lines = [line.rstrip() for line in text.splitlines()]
    lines = [line for line in lines if line.strip()]

    name = lines[0] if lines else "Candidate"
    title = lines[1] if len(lines) > 1 else ""
    years = lines[2] if len(lines) > 2 and "experience" in lines[2].lower() else ""

    sections = {
        "summary": [],
        "experience": [],
        "projects": [],
        "skills": [],
        "education": [],
        "links": [],
    }

    contact = []
    social_links = {}
    current = None
    for line in lines[3:]:
        lower = line.lower().strip()
        if lower in sections:
            current = lower
            continue

        if current is None and any(k in lower for k in ("email", "phone", "location", "linkedin", "github")):
            contact.append(line)
            continue

        if current == "links":
            # Parse social links like "GitHub: github.com/..."
            if ":" in line:
                key, value = line.split(":", 1)
                key = key.strip().lower()
                value = value.strip()
                # Map common variations
                if "github" in key:
                    social_links["github"] = value
                elif "leetcode" in key:
                    social_links["leetcode"] = value
                elif "linkedin" in key:
                    social_links["linkedin"] = value
                elif "portfolio" in key or "website" in key:
                    social_links["portfolio"] = value
                elif "twitter" in key or "x.com" in key:
                    social_links["twitter"] = value
            sections["links"].append(line)
        elif current:
            sections[current].append(line)

    if years and all("experience" not in item.lower() for item in contact):
        contact.insert(0, years)

    return name, title, contact, sections, social_links


def draw_line_separator(c: canvas.Canvas, x1: float, x2: float, y: float):
    c.setStrokeColor(colors.HexColor("#7A7A7A"))
    c.setLineWidth(0.8)
    c.line(x1, y, x2, y)


def draw_heading(c: canvas.Canvas, x: float, y: float, text: str):
    c.setFont("Helvetica-Bold", 14)
    c.setFillColor(colors.HexColor("#4D4D4D"))
    c.drawString(x, y, text.upper())


def draw_wrapped(c: canvas.Canvas, x: float, y: float, text: str, width: float, font="Helvetica", size=10, leading=14):
    c.setFont(font, size)
    c.setFillColor(colors.HexColor("#444444"))
    lines = simpleSplit(text, font, size, width)
    for line in lines:
        c.drawString(x, y, line)
        y -= leading
    return y


def draw_bullets(c: canvas.Canvas, x: float, y: float, items, width: float):
    for item in items:
        text = item.strip()
        if text.startswith("-"):
            text = text[1:].strip()
        c.setFillColor(colors.HexColor("#5C5C5C"))
        c.setFont("Helvetica", 10)
        c.drawString(x, y, "•")
        y = draw_wrapped(c, x + 12, y, text, width - 12, "Helvetica", 10, 13)
        y -= 2
    return y


def build_pdf(txt_path: Path):
    content = txt_path.read_text(encoding="utf-8")
    name, title, contact, sections, social_links = parse_resume_text(content)
    output_pdf = PDF_DIR / f"{txt_path.stem}.pdf"

    c = canvas.Canvas(str(output_pdf), pagesize=A4)
    width, height = A4

    bg = colors.HexColor("#ECECEC")
    c.setFillColor(bg)
    c.rect(0, 0, width, height, stroke=0, fill=1)

    margin = 40
    top = height - 40

    draw_line_separator(c, margin, width - margin, top)

    c.setFillColor(colors.HexColor("#555555"))
    c.setFont("Helvetica-Bold", 34)
    c.drawCentredString(width / 2, top - 66, name.upper())

    c.setFont("Helvetica", 16)
    c.setFillColor(colors.HexColor("#666666"))
    subtitle = title.upper() if title else "PROFESSIONAL"
    c.drawCentredString(width / 2, top - 92, subtitle)

    header_bottom = top - 120
    draw_line_separator(c, margin, width - margin, header_bottom)

    left_x = margin + 5
    split_x = width * 0.34
    right_x = split_x + 20
    body_top = header_bottom - 28

    c.setStrokeColor(colors.HexColor("#7A7A7A"))
    c.setLineWidth(0.8)
    c.line(split_x, body_top + 26, split_x, 46)

    left_w = split_x - left_x - 10
    right_w = width - right_x - margin

    y_left = body_top
    y_right = body_top

    # LEFT COLUMN: Contact, Links, Education, Skills
    draw_heading(c, left_x, y_left, "Contact")
    y_left -= 24
    for item in contact[:6]:
        y_left = draw_wrapped(c, left_x, y_left, item, left_w, "Helvetica", 10, 14)
        y_left -= 2

    # Social Links section
    if social_links:
        y_left -= 6
        draw_line_separator(c, left_x - 5, split_x - 4, y_left)
        y_left -= 22
        draw_heading(c, left_x, y_left, "Links")
        y_left -= 24
        for link_type, link_url in social_links.items():
            label = link_type.replace("_", " ").title()
            link_text = f"{label}: {link_url}"
            y_left = draw_wrapped(c, left_x, y_left, link_text, left_w, "Helvetica", 9, 13)
            y_left -= 2
    else:
        y_left -= 6

    y_left -= 8
    draw_line_separator(c, left_x - 5, split_x - 4, y_left)
    y_left -= 22

    draw_heading(c, left_x, y_left, "Education")
    y_left -= 24
    if sections["education"]:
        for line in sections["education"]:
            y_left = draw_wrapped(c, left_x, y_left, line, left_w, "Helvetica", 10, 14)
            y_left -= 2
    else:
        y_left = draw_wrapped(c, left_x, y_left, "Education details not provided", left_w, "Helvetica", 10, 14)

    y_left -= 8
    draw_line_separator(c, left_x - 5, split_x - 4, y_left)
    y_left -= 22

    draw_heading(c, left_x, y_left, "Skills")
    y_left -= 24
    if sections["skills"]:
        skill_items = []
        for entry in sections["skills"]:
            skill_items.extend([p.strip() for p in entry.split(",") if p.strip()])
        for sk in skill_items[:10]:
            y_left = draw_wrapped(c, left_x, y_left, f"• {sk}", left_w, "Helvetica", 10, 14)
    else:
        y_left = draw_wrapped(c, left_x, y_left, "• No skills listed", left_w, "Helvetica", 10, 14)

    # RIGHT COLUMN: Summary, Work Experience, Projects
    draw_heading(c, right_x, y_right, "Profile Summary")
    y_right -= 24
    summary_text = " ".join(sections["summary"]).strip()
    if not summary_text:
        summary_text = "Profile summary not available in source text."
    y_right = draw_wrapped(c, right_x, y_right, summary_text, right_w, "Helvetica", 11, 16)

    y_right -= 10
    draw_line_separator(c, right_x - 6, width - margin, y_right)
    y_right -= 22

    draw_heading(c, right_x, y_right, "Work Experience")
    y_right -= 24
    if sections["experience"]:
        for exp in sections["experience"]:
            # Bold company names - look for " at " or " | " patterns
            text_display = exp.strip()
            if text_display.startswith("-"):
                text_display = text_display[1:].strip()
            
            # Try to bold company names in patterns like "Role at Company"
            if " at " in text_display.lower():
                parts = text_display.split(" at ", 1)
                if len(parts) == 2:
                    role = parts[0].strip()
                    company_rest = parts[1].strip()
                    # Draw role + "at" in normal, company in bold
                    y_right = draw_wrapped(c, right_x, y_right, f"• {role}", right_w, "Helvetica", 10, 13)
                    c.setFont("Helvetica-Bold", 10)
                    c.setFillColor(colors.HexColor("#4D4D4D"))
                    lines = simpleSplit(company_rest, "Helvetica-Bold", 10, right_w - 12)
                    for line in lines[:1]:
                        c.drawString(right_x + 12, y_right, line)
                    y_right -= 13
                    # Draw remaining company lines if any
                    for line in lines[1:]:
                        c.drawString(right_x + 12, y_right, line)
                        y_right -= 13
                    y_right -= 2
                else:
                    y_right = draw_wrapped(c, right_x, y_right, f"• {text_display}", right_w, "Helvetica", 10, 13)
                    y_right -= 2
            elif " | " in text_display:
                parts = text_display.split(" | ", 1)
                if len(parts) == 2:
                    y_right = draw_wrapped(c, right_x, y_right, f"• {parts[0].strip()}", right_w, "Helvetica", 10, 13)
                    c.setFont("Helvetica-Bold", 10)
                    c.setFillColor(colors.HexColor("#4D4D4D"))
                    c.drawString(right_x + 12, y_right, parts[1].strip())
                    y_right -= 13
                    y_right -= 2
                else:
                    y_right = draw_wrapped(c, right_x, y_right, f"• {text_display}", right_w, "Helvetica", 10, 13)
                    y_right -= 2
            else:
                y_right = draw_wrapped(c, right_x, y_right, f"• {text_display}", right_w, "Helvetica", 10, 13)
                y_right -= 2
    else:
        y_right = draw_wrapped(c, right_x, y_right, "No experience bullets found.", right_w, "Helvetica", 10, 14)

    # Projects Section (if space)
    if sections["projects"] and y_right > 220:
        y_right -= 10
        draw_line_separator(c, right_x - 6, width - margin, y_right)
        y_right -= 22
        draw_heading(c, right_x, y_right, "Projects")
        y_right -= 24
        for proj in sections["projects"][:3]:  # Limit to 3 projects to fit on one page
            text_display = proj.strip()
            if text_display.startswith("-"):
                text_display = text_display[1:].strip()
            y_right = draw_wrapped(c, right_x, y_right, f"• {text_display}", right_w, "Helvetica", 9, 12)
            y_right -= 2

    draw_line_separator(c, margin, width - margin, 42)
    c.save()


def main():
    txt_files = sorted(BASE_DIR.glob("*.txt"))
    for txt_file in txt_files:
        build_pdf(txt_file)
    print(f"Generated {len(txt_files)} styled PDFs in {PDF_DIR}")


if __name__ == "__main__":
    main()
