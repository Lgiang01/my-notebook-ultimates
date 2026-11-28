"""
Privacy Scan Utility for My Notebook.
Scans text content for sensitive markers, API keys, passwords, and local paths.
"""

import re
from typing import Dict, List, Any

# Sensitive patterns to detect
SECRET_KEYWORD_PATTERNS = [
    r"api[-_]?key",
    r"secret",
    r"password",
    r"passwd",
    r"private[-_]?key",
    r"auth[-_]?token",
    r"session[-_]?token",
]

# Regex patterns for specific API key formats and credentials
REGEX_PATTERNS = {
    "OpenAI API Key": r"sk-[a-zA-Z0-9]{48}",
    "Google API Key": r"AIzaSy[a-zA-Z0-9-_]{33}",
    "Anthropic API Key": r"sk-ant-[a-zA-Z0-9-_]{80,120}",
    "GitHub Personal Access Token": r"\bgh[pousr]_[a-zA-Z0-9]{36,255}\b",
    "AWS Access Key ID": r"\b(?:AKIA|ASCA|ASIA|AGPA|AIDA|AROA|AIPA|ANPA|ANVA)[A-Z0-9]{16}\b",
    "AWS Secret Access Key": r"\b[A-Za-z0-9/+=]{40}\b",
    "JWT Token": r"\beyJ[A-Za-z0-9-_=]+\.eyJ[A-Za-z0-9-_=]+\.[A-Za-z0-9-_.+=/]*\b",
    "PEM Private Key": r"-----BEGIN\s+(?:RSA\s+|EC\s+|DSA\s+|OPENSSH\s+)?PRIVATE\s+KEY-----[\s\S]*?-----END\s+(?:RSA\s+|EC\s+|DSA\s+|OPENSSH\s+)?PRIVATE\s+KEY-----",
    "Generic Token/Key": r"token=[a-zA-Z0-9-_]{16,64}",
    "Private Key Block": r"-----BEGIN\s+(?:RSA\s+|EC\s+|DSA\s+|OPENSSH\s+)?PRIVATE\s+KEY-----",
    "Unix Path": r"/(?:home|usr|var|etc|bin|opt)/[a-zA-Z0-9-_./]+",
    "Windows Path": r"[a-zA-Z]:\\(?:Users|Windows|Program\s+Files)[a-zA-Z0-9-_.\\]+",
}

# Compile regexes for speed
COMPILED_KEYWORDS = [re.compile(p, re.IGNORECASE) for p in SECRET_KEYWORD_PATTERNS]
COMPILED_REGEX = {k: re.compile(v) for k, v in REGEX_PATTERNS.items()}
ASSIGNMENT_KEYWORD_PATTERN = (
    r"api[-_]?key|secret|password|passwd|private[-_]?key|auth[-_]?token|"
    r"session[-_]?token|token"
)
COMPILED_ASSIGNMENT_SCAN_REGEX = re.compile(
    rf"(?:{ASSIGNMENT_KEYWORD_PATTERN})\s*[:=]\s*['\"]?([a-zA-Z0-9-_]{{8,}})['\"]?",
    re.IGNORECASE,
)
COMPILED_ASSIGNMENT_REDACT_REGEX = re.compile(
    rf"((?:{ASSIGNMENT_KEYWORD_PATTERN})\s*[:=]\s*['\"]?)([a-zA-Z0-9-_]{{8,}})(['\"]?)",
    re.IGNORECASE,
)


def contains_secret_marker(value: str) -> bool:
    """
    Simple check to see if value contains any secret keywords.
    For backward compatibility.
    """
    normalized = value.lower()
    for pattern in SECRET_KEYWORD_PATTERNS:
        if re.search(pattern, normalized):
            return True
    return False


def scan_text_for_privacy(text: str) -> Dict[str, Any]:
    """Quét chuyên sâu phát hiện secret, API keys, private credentials và đường dẫn hệ thống cá nhân trong văn bản.
    
    Cơ chế thực thi (Mechanisms):
    - [L21-L38]: Định nghĩa danh sách các mẫu Regex quét API key (OpenAI, Gemini, Anthropic, AWS, PAT, JWT, PEM key) và đường dẫn đĩa (Unix/Windows path).
    - [L83-L103]: Duyệt danh sách Regex phát hiện khớp từ; mặt nạ hóa ký tự (masking `sk-12...34`) để bảo vệ nhật ký và đánh dấu safe=False.
    - [L107-L120]: Quét gán biến credential dạng `api_key = "..."` để chủ động ngăn chặn rò rỉ dữ liệu khi gửi qua Cloud AI.
    """
    matches = []
    warnings = []
    safe = True

    if not text:
        return {"safe": safe, "matches": matches, "warnings": warnings}

    # 1. Check specific regex patterns (Severe issues)
    for pattern_name, regex in COMPILED_REGEX.items():
        for match in regex.finditer(text):
            val = match.group(0)
            # Mask the matched value to protect it in logs
            masked_val = val[:6] + "..." + val[-4:] if len(val) > 10 else "..."
            
            # Windows and Unix paths are warning-level, others are severe blockers
            is_path = "Path" in pattern_name
            if not is_path:
                safe = False

            matches.append({
                "type": pattern_name,
                "value": masked_val,
                "start": match.start(),
                "end": match.end(),
                "severity": "high" if not is_path else "medium"
            })
            severity_text = "Nghiêm trọng" if not is_path else "Cảnh báo"
            warnings.append(f"[{severity_text}] Phát hiện {pattern_name}: '{masked_val}'")

    # 2. Check keyword patterns (Warning level)
    # We look for keywords followed by assignment operators and some values
    # e.g., api_key = "12345"
    for match in COMPILED_ASSIGNMENT_SCAN_REGEX.finditer(text):
        val = match.group(1)
        # Avoid double-matching if already caught by deep regexes
        masked_val = val[:4] + "..." + val[-3:] if len(val) > 7 else "..."
        
        # Mark as unsafe if it looks like a hardcoded value assignment
        safe = False
        matches.append({
            "type": "Credential Assignment",
            "value": masked_val,
            "start": match.start(),
            "end": match.end(),
            "severity": "high"
        })
        warnings.append(f"[Nghiêm trọng] Phát hiện gán thông tin bảo mật: '{masked_val}'")

    return {
        "safe": safe,
        "matches": matches,
        "warnings": warnings
    }


def redact_text_for_privacy(text: str) -> str:
    """
    Redact sensitive information (API keys, passwords, credentials) in text.
    Replaces them with [REDACTED_...] placeholders.
    """
    if not text:
        return text

    # Sắp xếp các thay đổi từ phải qua trái (start index giảm dần) để tránh lệch chỉ số
    modifications = []

    # 1. Quét các regex patterns cụ thể (loại bỏ path)
    for pattern_name, regex in COMPILED_REGEX.items():
        if "Path" in pattern_name:
            continue
        for match in regex.finditer(text):
            modifications.append({
                "start": match.start(),
                "end": match.end(),
                "replacement": f"[REDACTED_{pattern_name.upper().replace(' ', '_').replace('-', '_')}]"
            })

    # 2. Quét các keyword assignment patterns
    for match in COMPILED_ASSIGNMENT_REDACT_REGEX.finditer(text):
        # group 2 là giá trị nhạy cảm cần che
        modifications.append({
            "start": match.start(2),
            "end": match.end(2),
            "replacement": "[REDACTED_CREDENTIAL]"
        })

    # Sắp xếp theo thứ tự start giảm dần
    modifications.sort(key=lambda x: x["start"], reverse=True)

    # Thực hiện thay thế
    redacted = text
    last_start = len(text) + 1
    for mod in modifications:
        start = mod["start"]
        end = mod["end"]
        if end <= last_start:
            redacted = redacted[:start] + mod["replacement"] + redacted[end:]
            last_start = start

    return redacted
