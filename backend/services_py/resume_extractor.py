import io
import re
from typing import Any, Dict, List, Optional, Tuple
from pydantic import BaseModel, Field
from pypdf import PdfReader

try:
    import fitz  # PyMuPDF
except ImportError:
    fitz = None

try:
    from docx import Document as DocxDocument
except ImportError:
    DocxDocument = None


# ---------------------------------------------------------------------------
# 11-Category Technical Skill Taxonomy & Synonyms
# ---------------------------------------------------------------------------
SKILL_CATEGORIES: Dict[str, List[str]] = {
    "Programming Languages": [
        "Python", "Java", "C", "C++", "C#", "JavaScript", "TypeScript",
        "Go", "Rust", "Kotlin", "Swift", "PHP", "Ruby", "R", "SQL", "Bash"
    ],
    "Frontend": [
        "React", "Next.js", "Angular", "Vue", "Svelte", "HTML5", "CSS3",
        "Tailwind CSS", "Redux", "Zustand", "Vite", "Webpack", "Bootstrap", "Material UI"
    ],
    "Backend": [
        "Node.js", "Express", "FastAPI", "Django", "Flask", "Spring Boot",
        "GraphQL", "REST API", "gRPC", "Microservices", "WebSockets", "Celery"
    ],
    "Databases": [
        "MongoDB", "PostgreSQL", "MySQL", "SQLite", "Redis", "Elasticsearch",
        "DynamoDB", "Firebase", "BigQuery", "Snowflake", "Oracle SQL"
    ],
    "Artificial Intelligence": [
        "Artificial Intelligence", "NLP", "Computer Vision", "AI Agents",
        "Knowledge Graphs", "Search & Planning"
    ],
    "Machine Learning": [
        "Machine Learning", "Scikit-learn", "XGBoost", "LightGBM", "Pandas",
        "NumPy", "Feature Engineering", "Model Evaluation", "Statistics", "A/B Testing"
    ],
    "Deep Learning": [
        "Deep Learning", "PyTorch", "TensorFlow", "Keras", "Neural Networks",
        "CNN", "RNN", "Transformers", "ONNX"
    ],
    "Generative AI and LLMs": [
        "Generative AI", "LLMs", "RAG", "LangChain", "LlamaIndex",
        "Prompt Engineering", "Fine-Tuning", "LoRA", "Gemini API", "OpenAI API",
        "Hugging Face", "Vector Databases", "Embeddings"
    ],
    "Cloud and Deployment": [
        "AWS", "GCP", "Azure", "Docker", "Kubernetes", "Vercel", "Render",
        "Netlify", "Cloudflare", "CI/CD", "GitHub Actions", "Terraform", "Nginx", "Linux"
    ],
    "Tools and Platforms": [
        "Git", "GitHub", "VS Code", "Postman", "Swagger", "Jira", "Figma",
        "Power BI", "Tableau", "Excel", "Pytest", "Jest", "Playwright"
    ],
    "Other Technical Skills": [
        "Data Structures", "Algorithms", "System Design", "Object-Oriented Programming",
        "Agile", "Scrum", "Testing", "JWT", "OAuth 2.0", "Web Performance"
    ]
}

# Canonical alias -> Canonical skill name
SKILL_SYNONYMS: Dict[str, str] = {
    "js": "JavaScript",
    "es6": "JavaScript",
    "ts": "TypeScript",
    "py": "Python",
    "py3": "Python",
    "python3": "Python",
    "golang": "Go",
    "reactjs": "React",
    "react.js": "React",
    "nextjs": "Next.js",
    "next": "Next.js",
    "vuejs": "Vue",
    "vue.js": "Vue",
    "html": "HTML5",
    "css": "CSS3",
    "tailwind": "Tailwind CSS",
    "tailwindcss": "Tailwind CSS",
    "mui": "Material UI",
    "nodejs": "Node.js",
    "node": "Node.js",
    "expressjs": "Express",
    "express.js": "Express",
    "restful": "REST API",
    "rest apis": "REST API",
    "rest": "REST API",
    "springboot": "Spring Boot",
    "spring": "Spring Boot",
    "postgres": "PostgreSQL",
    "mongo": "MongoDB",
    "mongoose": "MongoDB",
    "mysql8": "MySQL",
    "k8s": "Kubernetes",
    "cicd": "CI/CD",
    "sklearn": "Scikit-learn",
    "scikit learn": "Scikit-learn",
    "tf": "TensorFlow",
    "torch": "PyTorch",
    "genai": "Generative AI",
    "gen ai": "Generative AI",
    "llm": "LLMs",
    "large language models": "LLMs",
    "large language model": "LLMs",
    "retrieval augmented generation": "RAG",
    "retrieval-augmented generation": "RAG",
    "natural language processing": "NLP",
    "ml": "Machine Learning",
    "dl": "Deep Learning",
    "dsa": "Data Structures",
    "oop": "Object-Oriented Programming",
    "oops": "Object-Oriented Programming",
    "oauth": "OAuth 2.0",
    "oauth2": "OAuth 2.0",
    "gemini": "Gemini API",
    "openai": "OpenAI API",
    "huggingface": "Hugging Face",
    "pinecone": "Vector Databases",
    "chroma": "Vector Databases",
    "chromadb": "Vector Databases",
    "faiss": "Vector Databases",
    "powerbi": "Power BI",
    "amazon web services": "AWS",
    "google cloud": "GCP",
    "google cloud platform": "GCP",
    "microsoft azure": "Azure",
}

# Implied skill pairs: if canonical skill A appears in explicit/project text, B may be suggested for confirmation
IMPLIED_SKILL_HINTS: Dict[str, List[str]] = {
    "Next.js": ["React"],
    "FastAPI": ["Python", "REST API"],
    "Django": ["Python"],
    "Flask": ["Python"],
    "Spring Boot": ["Java"],
    "Express": ["Node.js"],
    "RAG": ["LLMs", "Embeddings"],
    "LangChain": ["LLMs"],
}

SECTION_PATTERNS: Dict[str, List[str]] = {
    "summary": [
        "summary", "professional summary", "career summary", "executive summary",
        "objective", "career objective", "profile", "about me", "about"
    ],
    "education": [
        "education", "academic background", "academic qualifications",
        "educational qualifications", "academics", "qualifications"
    ],
    "work_experience": [
        "experience", "work experience", "professional experience",
        "employment history", "employment", "work history", "career history"
    ],
    "internships": [
        "internships", "internship", "internship experience", "industrial training"
    ],
    "projects": [
        "projects", "personal projects", "key projects", "academic projects",
        "selected projects", "technical projects", "featured projects"
    ],
    "skills": [
        "skills", "technical skills", "core competencies", "competencies",
        "technologies", "tech stack", "skills & tools", "technical proficiency",
        "programming languages", "tools & technologies"
    ],
    "certifications": [
        "certifications", "certificates", "licenses & certifications",
        "certifications & courses", "courses & certifications", "licenses"
    ],
    "achievements": [
        "achievements", "honors", "awards", "honors & awards",
        "accomplishments", "awards & achievements", "coding achievements"
    ],
    "publications": [
        "publications", "research publications", "papers", "research papers", "research"
    ],
    "links": [
        "links", "relevant links", "profiles", "social links", "online profiles"
    ],
}

FIELD_STATUS_FOUND = "FOUND"
FIELD_STATUS_PARTIAL = "PARTIALLY_FOUND"
FIELD_STATUS_NOT_FOUND = "NOT_FOUND_IN_DOCUMENT"
FIELD_STATUS_FAILED = "EXTRACTION_OR_VERIFICATION_FAILED"


class ExtractedProjectSchema(BaseModel):
    title: str = ""
    description: str = ""
    highlights: List[str] = Field(default_factory=list)
    technologies: List[str] = Field(default_factory=list)


class ExtractedResumeVerificationSchema(BaseModel):
    name: Optional[str] = None
    summary: Optional[str] = None
    education: List[str] = Field(default_factory=list)
    workExperience: List[str] = Field(default_factory=list)
    internships: List[str] = Field(default_factory=list)
    projects: List[ExtractedProjectSchema] = Field(default_factory=list)
    certifications: List[str] = Field(default_factory=list)
    achievements: List[str] = Field(default_factory=list)
    publications: List[str] = Field(default_factory=list)


def _normalize_line(line: str) -> str:
    return re.sub(r"\s+", " ", (line or "").replace("\u00a0", " ")).strip()


def _detect_section_heading(line: str) -> Optional[str]:
    clean = _normalize_line(line)
    if not clean or len(clean) > 60:
        return None
    # Strip leading bullets/numbers/colons and decorative punctuation
    stripped = re.sub(r"^[\d\.\)\-\*\•\s]+", "", clean).rstrip(":|-• ").lower().strip()
    if not stripped:
        return None

    for section_key, aliases in SECTION_PATTERNS.items():
        for alias in aliases:
            if stripped == alias or stripped.startswith(alias + ":") or stripped.startswith(alias + " -"):
                return section_key
    return None


def _build_skill_lookup() -> Dict[str, str]:
    lookup: Dict[str, str] = {}
    for _, skills in SKILL_CATEGORIES.items():
        for s in skills:
            lookup[s.lower()] = s
    for alias, canonical in SKILL_SYNONYMS.items():
        lookup[alias.lower()] = canonical
    return lookup


SKILL_LOOKUP = _build_skill_lookup()
SKILL_TO_CATEGORY: Dict[str, str] = {
    skill: cat for cat, skills in SKILL_CATEGORIES.items() for skill in skills
}


def _find_token_matches(term: str, text_lower: str) -> Optional[Tuple[int, int]]:
    escaped = re.escape(term.lower())
    pattern = rf"(?<![a-z0-9_+#.]){escaped}(?![a-z0-9_+#.])"
    m = re.search(pattern, text_lower)
    if m:
        return m.span()
    return None


def _extract_snippet(text: str, start: int, end: int, radius: int = 55) -> str:
    s = max(0, start - radius)
    e = min(len(text), end + radius)
    snippet = text[s:e].replace("\n", " ").strip()
    return re.sub(r"\s+", " ", snippet)


def extract_document_text(file_bytes: bytes, filename: str) -> Dict[str, Any]:
    """
    Extracts readable text from PDF (layout-aware via PyMuPDF with pypdf fallback)
    or DOCX (paragraphs, headers, tables via python-docx).
    Detects multi-column PDFs and image-only scanned PDFs accurately.
    """
    if not file_bytes:
        raise ValueError("Resume file is empty.")

    fname_lower = (filename or "resume.pdf").lower()
    is_docx = fname_lower.endswith(".docx") or file_bytes[:4] == b"PK\x03\x04"

    # Handle DOCX
    if is_docx and fname_lower.endswith(".docx"):
        if DocxDocument is None:
            raise ValueError("DOCX parser is not available on this server.")
        try:
            doc = DocxDocument(io.BytesIO(file_bytes))
        except Exception as e:
            raise ValueError(f"Malformed DOCX document: {e}")

        lines: List[str] = []
        seen_lines = set()

        def _push_text(raw: str):
            for sub in (raw or "").splitlines():
                norm = _normalize_line(sub)
                if norm and norm not in seen_lines:
                    seen_lines.add(norm)
                    lines.append(norm)

        for section in doc.sections:
            for p in section.header.paragraphs:
                _push_text(p.text)
        for p in doc.paragraphs:
            _push_text(p.text)
        for table in doc.tables:
            for row in table.rows:
                row_texts = [_normalize_line(cell.text) for cell in row.cells]
                for cell_txt in row_texts:
                    _push_text(cell_txt)

        clean_text = "\n".join(lines).strip()
        if len(clean_text) < 20:
            return {
                "text": clean_text,
                "fileType": "docx",
                "pageCount": 1,
                "isMultiColumn": len(doc.tables) > 0,
                "imageCount": 0,
                "isScanned": False,
                "extractionStatus": FIELD_STATUS_FAILED,
                "diagnostics": ["DOCX document contains insufficient readable text."]
            }

        return {
            "text": clean_text,
            "fileType": "docx",
            "pageCount": 1,
            "isMultiColumn": len(doc.tables) > 0,
            "imageCount": 0,
            "isScanned": False,
            "extractionStatus": "OK",
            "diagnostics": []
        }

    # Otherwise must be PDF
    if not fname_lower.endswith(".pdf"):
        raise ValueError("Unsupported file format. Please upload a PDF or DOCX resume.")

    if file_bytes[:4] == b"PK\x03\x04":
        raise ValueError("Invalid PDF: ZIP or DOCX archive masquerading as PDF.")

    header_idx = file_bytes[:1024].find(b"%PDF-")
    if header_idx == -1:
        raise ValueError("Invalid PDF document: Missing '%PDF-' header signature.")

    pages_text: List[str] = []
    page_count = 0
    image_count = 0
    is_multi_column = False
    diagnostics: List[str] = []

    # Primary: PyMuPDF layout-aware block extraction
    if fitz is not None:
        try:
            with fitz.open(stream=file_bytes, filetype="pdf") as pdf_doc:
                page_count = len(pdf_doc)
                if page_count == 0:
                    raise ValueError("PDF document contains 0 pages.")

                for page in pdf_doc:
                    image_count += len(page.get_images(full=True))
                    blocks = page.get_text("blocks") or []
                    text_blocks = [b for b in blocks if len(b) >= 7 and b[6] == 0 and _normalize_line(b[4])]
                    page_w = page.rect.width or 612.0

                    # Detect 2-column geometry
                    left_blocks = [b for b in text_blocks if b[2] <= page_w * 0.54]
                    right_blocks = [b for b in text_blocks if b[0] >= page_w * 0.45]
                    full_width_blocks = [b for b in text_blocks if b not in left_blocks and b not in right_blocks]

                    has_vertical_col_overlap = any(
                        (lb[1] < rb[3] - 4 and lb[3] > rb[1] + 4)
                        and ("\n" in str(lb[4]).strip() or "\n" in str(rb[4]).strip())
                        for lb in left_blocks
                        for rb in right_blocks
                    )

                    if (len(left_blocks) >= 2 and len(right_blocks) >= 2) or has_vertical_col_overlap:
                        is_multi_column = True
                        ordered = (
                            sorted(full_width_blocks, key=lambda b: (round(b[1], 1), round(b[0], 1)))
                            + sorted(left_blocks, key=lambda b: (round(b[1], 1), round(b[0], 1)))
                            + sorted(right_blocks, key=lambda b: (round(b[1], 1), round(b[0], 1)))
                        )
                    else:
                        ordered = sorted(text_blocks, key=lambda b: (round(b[1], 1), round(b[0], 1)))

                    page_lines: List[str] = []
                    for b in ordered:
                        for raw_line in str(b[4]).splitlines():
                            norm = _normalize_line(raw_line)
                            if norm:
                                page_lines.append(norm)
                    if page_lines:
                        pages_text.append("\n".join(page_lines))
        except ValueError:
            raise
        except Exception as exc:
            diagnostics.append(f"PyMuPDF fallback triggered: {str(exc)[:100]}")
            pages_text = []

    # Fallback: pypdf
    if not pages_text:
        try:
            reader = PdfReader(io.BytesIO(file_bytes), strict=False)
            page_count = len(reader.pages)
            if page_count == 0:
                raise ValueError("PDF document contains 0 pages.")
            for page in reader.pages:
                try:
                    image_count += len(getattr(page, "images", []) or [])
                except Exception:
                    pass
                ptxt = page.extract_text() or ""
                cleaned_lines = [_normalize_line(ln) for ln in ptxt.splitlines() if _normalize_line(ln)]
                if cleaned_lines:
                    pages_text.append("\n".join(cleaned_lines))
        except ValueError:
            raise
        except Exception as e:
            raise ValueError(f"Corrupted or malformed PDF document: {str(e)}")

    clean_text = "\n".join(pages_text).strip()
    is_scanned = len(clean_text) < 40 and image_count > 0

    if is_scanned:
        diagnostics.append(
            f"Detected {image_count} embedded image(s) with only {len(clean_text)} extractable characters; likely a scanned image-based PDF."
        )
        return {
            "text": clean_text,
            "fileType": "pdf",
            "pageCount": page_count,
            "isMultiColumn": is_multi_column,
            "imageCount": image_count,
            "isScanned": True,
            "extractionStatus": "SCANNED_PDF_DETECTED",
            "diagnostics": diagnostics
        }

    if len(clean_text) < 20:
        return {
            "text": clean_text,
            "fileType": "pdf",
            "pageCount": page_count,
            "isMultiColumn": is_multi_column,
            "imageCount": image_count,
            "isScanned": False,
            "extractionStatus": FIELD_STATUS_FAILED,
            "diagnostics": diagnostics + ["Extracted text is shorter than 20 characters."]
        }

    return {
        "text": clean_text,
        "fileType": "pdf",
        "pageCount": page_count,
        "isMultiColumn": is_multi_column,
        "imageCount": image_count,
        "isScanned": False,
        "extractionStatus": "OK",
        "diagnostics": diagnostics
    }


def _extract_candidate_name(lines: List[str]) -> Optional[str]:
    ignore_tokens = {"resume", "curriculum vitae", "cv", "profile", "bio", "portfolio"}
    for line in lines[:6]:
        clean = _normalize_line(line)
        lower = clean.lower()
        if not clean or len(clean) > 55 or len(clean) < 2:
            continue
        if lower in ignore_tokens or "@" in clean or "http" in lower or "linkedin" in lower or "github" in lower:
            continue
        if re.search(r"\d{4,}", clean):
            continue
        if _detect_section_heading(clean):
            continue
        # Remove common labels like "Name:"
        clean = re.sub(r"^(name\s*:\s*)", "", clean, flags=re.IGNORECASE).strip()
        if clean and len(clean.split()) <= 5:
            return clean
    return None


def _parse_projects(project_lines: List[str]) -> List[Dict[str, Any]]:
    if not project_lines:
        return []
    projects: List[Dict[str, Any]] = []
    current: Optional[Dict[str, Any]] = None

    for raw in project_lines:
        line = raw.strip()
        if not line:
            continue
        is_bullet = bool(re.match(r"^[\-\•\*\▪\‣\◦\→]\s+", line))
        cleaned_bullet = re.sub(r"^[\-\•\*\▪\‣\◦\→]\s+", "", line).strip()

        if is_bullet:
            if not current:
                current = {"title": cleaned_bullet[:70], "description": "", "highlights": [], "technologies": []}
            current["highlights"].append(cleaned_bullet)
            if not current["description"]:
                current["description"] = cleaned_bullet
            else:
                current["description"] += " " + cleaned_bullet
        else:
            # Likely a project header line if reasonably short or separated by | or -
            looks_like_title = len(line) <= 90 and (
                current is None
                or "|" in line
                or "—" in line
                or " - " in line
                or re.search(r"\b(20\d{2}|19\d{2}|present)\b", line, re.I)
                or len(current["highlights"]) > 0
                or len(current["description"]) > 60
            )
            if looks_like_title:
                if current:
                    projects.append(current)
                title_part = line.split("|")[0].strip()
                tech_part = line.split("|", 1)[1].strip() if "|" in line else ""
                current = {
                    "title": title_part,
                    "description": tech_part,
                    "highlights": [],
                    "technologies": []
                }
            elif current:
                current["description"] = (current["description"] + " " + line).strip()

    if current:
        projects.append(current)

    # Attach detected skills per project
    for proj in projects:
        combined = f"{proj['title']} {proj['description']} {' '.join(proj['highlights'])}".lower()
        detected = []
        for term, canonical in SKILL_LOOKUP.items():
            if _find_token_matches(term, combined) and canonical not in detected:
                detected.append(canonical)
        proj["technologies"] = detected

    return projects


def _group_experience_entries(exp_lines: List[str]) -> List[str]:
    if not exp_lines:
        return []
    entries: List[str] = []
    buf: List[str] = []
    for line in exp_lines:
        is_bullet = bool(re.match(r"^[\-\•\*\▪\‣]\s+", line))
        if not is_bullet and buf and len(buf) >= 2 and (
            re.search(r"\b(20\d{2}|19\d{2}|present|intern|engineer|developer|analyst)\b", line, re.I)
        ):
            entries.append("\n".join(buf))
            buf = [line]
        else:
            buf.append(line)
    if buf:
        entries.append("\n".join(buf))
    return entries


def extract_structured_resume(doc_result: Dict[str, Any]) -> Dict[str, Any]:
    """
    Parses extracted text into structured sections, categorized skills with evidence,
    and 4-state fieldStatuses without fabricating any missing fields.
    """
    text = doc_result.get("text", "")
    extraction_status = doc_result.get("extractionStatus", "OK")

    if extraction_status != "OK":
        failed_statuses = {
            k: FIELD_STATUS_FAILED
            for k in [
                "personalDetails", "summary", "education", "workExperience",
                "internships", "projects", "skills", "certifications",
                "achievements", "publications", "links"
            ]
        }
        return {
            "name": None,
            "email": None,
            "phone": None,
            "linkedin": None,
            "github": None,
            "portfolio": None,
            "otherLinks": [],
            "summary": "",
            "education": [],
            "workExperience": [],
            "internships": [],
            "experience": [],
            "projects": [],
            "skills": [],
            "categorizedSkills": {k: [] for k in SKILL_CATEGORIES},
            "skillEvidence": [],
            "inferredSkills": [],
            "certifications": [],
            "achievements": [],
            "publications": [],
            "otherSections": {},
            "fieldStatuses": failed_statuses,
            "extractionDiagnostics": {
                "fileType": doc_result.get("fileType"),
                "pageCount": doc_result.get("pageCount", 0),
                "isMultiColumn": doc_result.get("isMultiColumn", False),
                "imageCount": doc_result.get("imageCount", 0),
                "isScanned": doc_result.get("isScanned", False),
                "extractionStatus": extraction_status,
                "diagnostics": doc_result.get("diagnostics", [])
            },
            "rawTextPreview": text[:1500]
        }

    lines = [_normalize_line(ln) for ln in text.splitlines() if _normalize_line(ln)]

    # Contact & Links extraction
    email_match = re.search(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}", text)
    phone_match = re.search(r"(?:\+?\d{1,3}[\s\-\.]?)?(?:\(?\d{3,5}\)?[\s\-\.]?)?\d{3,5}[\s\-\.]?\d{4}", text)
    urls = re.findall(r"https?://[^\s\)\],;>]+", text, flags=re.IGNORECASE)

    linkedin_url = None
    github_url = None
    portfolio_url = None
    other_links: List[str] = []

    for u in urls:
        u_clean = u.rstrip(".,;")
        ul = u_clean.lower()
        if "linkedin.com" in ul and not linkedin_url:
            linkedin_url = u_clean
        elif "github.com" in ul and not github_url:
            github_url = u_clean
        elif not portfolio_url and all(d not in ul for d in ["linkedin.com", "github.com"]):
            portfolio_url = u_clean
        elif u_clean not in other_links and u_clean not in (linkedin_url, github_url, portfolio_url):
            other_links.append(u_clean)

    # Fallback detection for bare domain handles like linkedin.com/in/xyz or github.com/xyz
    if not linkedin_url:
        m_li = re.search(r"(?:www\.)?linkedin\.com/in/[a-zA-Z0-9\-_%]+", text, re.I)
        if m_li:
            linkedin_url = "https://" + m_li.group(0).lstrip("/")
    if not github_url:
        m_gh = re.search(r"(?:www\.)?github\.com/[a-zA-Z0-9\-_]+", text, re.I)
        if m_gh:
            github_url = "https://" + m_gh.group(0).lstrip("/")

    name = _extract_candidate_name(lines)

    # Segment text by section headings
    sections_buf: Dict[str, List[str]] = {
        "header": [],
        "summary": [],
        "education": [],
        "work_experience": [],
        "internships": [],
        "projects": [],
        "skills": [],
        "certifications": [],
        "achievements": [],
        "publications": [],
        "links": [],
        "other": []
    }
    current_sec = "header"
    for line in lines:
        heading_key = _detect_section_heading(line)
        if heading_key:
            current_sec = heading_key
            # If inline content follows a colon on the heading line, keep it
            if ":" in line:
                after_colon = line.split(":", 1)[1].strip()
                if after_colon:
                    sections_buf[current_sec].append(after_colon)
            continue
        sections_buf[current_sec].append(line)

    summary_text = " ".join(sections_buf["summary"]).strip()
    education_list = sections_buf["education"]

    work_exp_raw = _group_experience_entries(sections_buf["work_experience"])
    intern_raw = _group_experience_entries(sections_buf["internships"])

    # Separate internships that were placed inside Work Experience section
    work_experience: List[str] = []
    internships: List[str] = list(intern_raw)
    for entry in work_exp_raw:
        if re.search(r"\b(intern|internship|trainee|apprentice)\b", entry, re.I):
            internships.append(entry)
        else:
            work_experience.append(entry)

    combined_experience = work_experience + internships
    projects = _parse_projects(sections_buf["projects"])
    certifications = [re.sub(r"^[\-\•\*]\s*", "", c).strip() for c in sections_buf["certifications"] if c.strip()]
    achievements = [re.sub(r"^[\-\•\*]\s*", "", a).strip() for a in sections_buf["achievements"] if a.strip()]
    publications = [re.sub(r"^[\-\•\*]\s*", "", p).strip() for p in sections_buf["publications"] if p.strip()]

    # Skill extraction with provenance & evidence across whole document
    skills_section_text = "\n".join(sections_buf["skills"])
    proj_exp_text = "\n".join(
        sections_buf["work_experience"]
        + sections_buf["internships"]
        + sections_buf["projects"]
        + sections_buf["summary"]
    )
    full_lower = text.lower()
    skills_sec_lower = skills_section_text.lower()
    proj_exp_lower = proj_exp_text.lower()

    categorized_skills: Dict[str, List[str]] = {cat: [] for cat in SKILL_CATEGORIES}
    skill_evidence: List[Dict[str, Any]] = []
    found_skills_set = set()

    for term, canonical in sorted(SKILL_LOOKUP.items(), key=lambda kv: -len(kv[0])):
        if canonical in found_skills_set:
            continue

        span_skills = _find_token_matches(term, skills_sec_lower) if skills_sec_lower else None
        span_proj = _find_token_matches(term, proj_exp_lower) if proj_exp_lower else None
        span_full = _find_token_matches(term, full_lower)

        if not (span_skills or span_proj or span_full):
            continue

        if span_skills:
            source_type = "explicit"
            evidence = _extract_snippet(skills_section_text, span_skills[0], span_skills[1])
        elif span_proj:
            source_type = "project_or_experience"
            evidence = _extract_snippet(proj_exp_text, span_proj[0], span_proj[1])
        else:
            source_type = "explicit"
            evidence = _extract_snippet(text, span_full[0], span_full[1])

        found_skills_set.add(canonical)
        category = SKILL_TO_CATEGORY.get(canonical, "Other Technical Skills")
        if canonical not in categorized_skills[category]:
            categorized_skills[category].append(canonical)

        skill_evidence.append({
            "skill": canonical,
            "category": category,
            "sourceType": source_type,
            "evidence": evidence
        })

    # Also capture any comma-separated custom skills in the explicit Skills section
    if skills_section_text:
        for raw_line in sections_buf["skills"]:
            clean_sline = re.sub(r"^[A-Za-z\s&/]+:\s*", "", raw_line)
            for token in re.split(r"[,|•/]", clean_sline):
                cand = token.strip(" -•.")
                if 2 <= len(cand) <= 32 and not re.search(r"\d{4}", cand):
                    canon = SKILL_LOOKUP.get(cand.lower())
                    if not canon and cand.lower() not in {"skills", "technical skills", "languages", "tools", "frameworks", "databases"}:
                        if cand not in found_skills_set and not any(cand.lower() == s.lower() for s in found_skills_set):
                            # Keep as Other Technical Skill only if concise token
                            if len(cand.split()) <= 3:
                                found_skills_set.add(cand)
                                categorized_skills["Other Technical Skills"].append(cand)
                                skill_evidence.append({
                                    "skill": cand,
                                    "category": "Other Technical Skills",
                                    "sourceType": "explicit",
                                    "evidence": raw_line[:110]
                                })

    # Inferred skills requiring user confirmation (never added to verified skills automatically)
    inferred_skills: List[Dict[str, str]] = []
    for verified_skill in list(found_skills_set):
        for implied in IMPLIED_SKILL_HINTS.get(verified_skill, []):
            if implied not in found_skills_set and not any(x["skill"] == implied for x in inferred_skills):
                inferred_skills.append({
                    "skill": implied,
                    "category": SKILL_TO_CATEGORY.get(implied, "Other Technical Skills"),
                    "sourceType": "inferred_needs_confirmation",
                    "evidence": f"Implied by '{verified_skill}' in resume — please confirm if you know this."
                })

    verified_skills_flat = [item["skill"] for item in skill_evidence]

    # 4-State Field Completeness Determination
    personal_count = sum(1 for v in [name, email_match, phone_match] if v)
    personal_status = (
        FIELD_STATUS_FOUND if personal_count == 3
        else (FIELD_STATUS_PARTIAL if personal_count >= 1 else FIELD_STATUS_NOT_FOUND)
    )

    links_count = sum(1 for v in [linkedin_url, github_url, portfolio_url] if v) + len(other_links)
    links_status = FIELD_STATUS_FOUND if links_count >= 1 else FIELD_STATUS_NOT_FOUND

    field_statuses = {
        "personalDetails": personal_status,
        "summary": FIELD_STATUS_FOUND if len(summary_text) >= 25 else (FIELD_STATUS_PARTIAL if summary_text else FIELD_STATUS_NOT_FOUND),
        "education": FIELD_STATUS_FOUND if education_list else FIELD_STATUS_NOT_FOUND,
        "workExperience": FIELD_STATUS_FOUND if work_experience else FIELD_STATUS_NOT_FOUND,
        "internships": FIELD_STATUS_FOUND if internships else FIELD_STATUS_NOT_FOUND,
        "projects": FIELD_STATUS_FOUND if projects else FIELD_STATUS_NOT_FOUND,
        "skills": FIELD_STATUS_FOUND if len(verified_skills_flat) >= 3 else (FIELD_STATUS_PARTIAL if verified_skills_flat else FIELD_STATUS_NOT_FOUND),
        "certifications": FIELD_STATUS_FOUND if certifications else FIELD_STATUS_NOT_FOUND,
        "achievements": FIELD_STATUS_FOUND if achievements else FIELD_STATUS_NOT_FOUND,
        "publications": FIELD_STATUS_FOUND if publications else FIELD_STATUS_NOT_FOUND,
        "links": links_status,
    }

    # Location detection strictly within top header lines before first section heading
    location_val = ""
    for header_ln in lines[:8]:
        if _detect_section_heading(header_ln):
            break
        for seg in re.split(r"[|•\t]+", header_ln):
            seg_clean = seg.strip()
            if not seg_clean or len(seg_clean) > 60:
                continue
            low_seg = seg_clean.lower()
            if "@" in seg_clean or "http" in low_seg or "linkedin.com" in low_seg or "github.com" in low_seg or "www." in low_seg:
                continue
            if len(re.findall(r"\d", seg_clean)) >= 6:
                continue
            loc_m = re.search(
                r"\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?,\s*(?:India|USA|US|UK|Canada|Germany|Singapore|Australia|[A-Z]{2}\b|[A-Z][a-z]{3,}))\b",
                seg_clean
            )
            if loc_m:
                location_val = loc_m.group(1).strip()
                break
        if location_val:
            break

    # Quality analysis checks grounded strictly in extracted document evidence
    quality_issues: List[Dict[str, str]] = []
    if not summary_text or len(summary_text) < 25:
        quality_issues.append({
            "section": "summary",
            "issue": "Missing or overly brief professional summary" if summary_text else "Missing professional summary section",
            "why": "Recruiters scan the top summary in 6 seconds to match your target role and core stack.",
            "severity": "medium",
            "originalText": summary_text or "(Not found in document)",
        })
    if not projects:
        quality_issues.append({
            "section": "projects",
            "issue": "No structured projects section detected",
            "why": "Technical placement screening relies heavily on applied project evidence.",
            "severity": "high",
            "originalText": "(Not found in document)",
        })
    else:
        for p in projects[:3]:
            desc = (p.get("description") or "").strip()
            if len(desc) < 45:
                quality_issues.append({
                    "section": "projects",
                    "issue": f"Project '{p.get('title', 'Project')}' lacks technical contribution detail",
                    "why": "Short descriptions do not show the features you built, architecture decisions, or verifiable outcomes.",
                    "severity": "high",
                    "originalText": desc or p.get("title", ""),
                })
    if len(verified_skills_flat) < 4:
        quality_issues.append({
            "section": "skills",
            "issue": "Few verified technical skills detected",
            "why": "ATS keyword filtering matches explicit skills from both your skills list and project descriptions.",
            "severity": "medium",
            "originalText": ", ".join(verified_skills_flat) or "(None detected)",
        })
    if links_status != FIELD_STATUS_FOUND:
        quality_issues.append({
            "section": "links",
            "issue": "Missing GitHub, LinkedIn, or portfolio link",
            "why": "Engineering reviewers expect verifiable code repositories or professional profile links.",
            "severity": "low",
            "originalText": "(No profile links found)",
        })

    return {
        "name": name,
        "email": email_match.group(0) if email_match else "",
        "phone": phone_match.group(0).strip() if phone_match else "",
        "location": location_val,
        "linkedin": linkedin_url or "",
        "github": github_url or "",
        "portfolio": portfolio_url or "",
        "otherLinks": other_links,
        "summary": summary_text,
        "education": education_list,
        "workExperience": work_experience,
        "internships": internships,
        "experience": combined_experience,
        "projects": projects,
        "skills": verified_skills_flat,
        "categorizedSkills": categorized_skills,
        "skillEvidence": skill_evidence,
        "inferredSkills": inferred_skills,
        "qualityIssues": quality_issues,
        "certifications": certifications,
        "certificates": certifications,  # backward compatibility alias
        "achievements": achievements,
        "publications": publications,
        "otherSections": {"other": sections_buf["other"][:15]} if sections_buf["other"] else {},
        "fieldStatuses": field_statuses,
        "extractionDiagnostics": {
            "fileType": doc_result.get("fileType"),
            "pageCount": doc_result.get("pageCount", 1),
            "isMultiColumn": doc_result.get("isMultiColumn", False),
            "imageCount": doc_result.get("imageCount", 0),
            "isScanned": doc_result.get("isScanned", False),
            "extractionStatus": extraction_status,
            "diagnostics": doc_result.get("diagnostics", [])
        },
        "rawTextPreview": text[:1500]
    }
