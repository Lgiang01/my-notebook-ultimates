from typing import Dict, Any, List, Optional
from my_notebook.utils.privacy_scan import scan_text_for_privacy
from my_notebook.domain.privacy_report import PrivacyReport

async def check_privacy_gate(
    provider_mode: str,
    text: str,
    allowed_provider_modes: Optional[List[str]] = None,
    destination: Optional[str] = None,
    context_items: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Verify provider rules, scan context for secrets, and return status and report ID."""
    # 1. Scan the text for sensitive identifiers
    scan_report = scan_text_for_privacy(text)
    
    warnings = list(scan_report["warnings"])
    safe = scan_report["safe"]

    # 2. Check if the requested provider mode is in context pack allowed list
    if allowed_provider_modes is not None:
        if provider_mode not in allowed_provider_modes:
            safe = False
            warnings.append(
                f"[Nghiêm trọng] Chế độ bảo mật của mô hình ({provider_mode}) không được cho phép "
                f"bởi cấu hình gói ngữ cảnh (cho phép: {allowed_provider_modes})."
            )

    # 3. Block external uploads if severe secrets are found
    if not scan_report["safe"] and provider_mode == "external":
        safe = False
        warnings.append(
            "[Nghiêm trọng] Phát hiện API keys/credentials trong ngữ cảnh chuẩn bị gửi lên Cloud AI. "
            "Privacy Gate đã chặn request này."
        )

    # 4. Save Privacy Report record
    secret_status = "PASS"
    if not scan_report["safe"]:
        secret_status = "WARNING"
    if not safe:
        secret_status = "FAIL"

    privacy_report = PrivacyReport(
        provider_mode=provider_mode,
        destination=destination or "unknown",
        context_items=context_items or [],
        secret_scan_status=secret_status,
        citation_status="PASS",
        export_allowed=safe,
        warnings=warnings
    )
    await privacy_report.save()

    status = "PASS" if safe else "REJECT_REVIEW_REQUIRED"
    suggestion = ""
    if not safe:
        suggestion = "Review provider mode, context scope, citations or secret scan before continuing."

    return {
        "status": status,
        "privacy_report_id": privacy_report.id,
        "warnings": warnings,
        "suggestion": suggestion
    }
