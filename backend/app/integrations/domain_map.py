"""Map free-text tags/categories from sources to HackRadar domain slugs."""
import re

KEYWORDS: dict[str, tuple[str, ...]] = {
    "artificial-intelligence": ("ai", "artificial intelligence", "genai", "generative", "llm", "agents", "nlp"),
    "machine-learning": ("machine learning", "ml", "deep learning", "computer vision", "tabular", "kaggle"),
    "web-development": ("web", "frontend", "backend", "full stack", "fullstack", "javascript", "react"),
    "app-development": ("mobile", "android", "ios", "app development", "flutter"),
    "blockchain": ("blockchain", "web3", "crypto", "defi", "ethereum", "solana", "nft", "dao"),
    "cybersecurity": ("security", "cyber", "ctf", "infosec"),
    "data-science": ("data science", "analytics", "data", "forecasting", "statistics"),
    "cloud-computing": ("cloud", "aws", "azure", "gcp", "devops", "kubernetes", "serverless"),
    "iot": ("iot", "internet of things", "embedded", "sensors"),
    "robotics": ("robotics", "robot", "drone", "autonomous"),
    "open-innovation": ("open innovation", "open theme", "any", "general", "social good"),
    "hardware": ("hardware", "electronics", "arduino", "raspberry pi", "fpga"),
    "fintech": ("fintech", "finance", "banking", "payments", "insurance"),
    "healthcare": ("health", "healthcare", "medical", "biotech", "medtech"),
    "sustainability": ("sustainability", "climate", "green", "energy", "environment", "agritech"),
}


def map_domains(*texts: str | None) -> list[str]:
    blob = " " + " ".join(t.lower() for t in texts if t) + " "
    blob = re.sub(r"[^a-z0-9]+", " ", blob)
    found = [slug for slug, kws in KEYWORDS.items() if any(f" {kw} " in blob for kw in kws)]
    return found
