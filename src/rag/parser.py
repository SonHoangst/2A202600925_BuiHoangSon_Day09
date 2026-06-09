from __future__ import annotations


def parse_policy_markdown(markdown_text: str) -> list[dict]:
    chunks = []
    lines = markdown_text.splitlines()
    
    current_h2 = ""
    current_h3 = ""
    current_content = []
    
    def save_chunk():
        if current_h3 and current_content:
            content_str = "\n".join(current_content).strip()
            if content_str:
                rendered_text = f"## {current_h2}\n### {current_h3}\n{content_str}"
                chunks.append({
                    "section_h2": current_h2,
                    "section_h3": current_h3,
                    "citation": f"{current_h2} > {current_h3}",
                    "rendered_text": rendered_text
                })
    
    for line in lines:
        if line.startswith("## "):
            save_chunk()
            current_h2 = line[3:].strip()
            current_h3 = ""
            current_content = []
        elif line.startswith("### "):
            save_chunk()
            current_h3 = line[4:].strip()
            current_content = []
        else:
            if current_h3:
                current_content.append(line)
                
    save_chunk()
    return chunks
