export type PrivacyCheckResult = {
  status: "PASS" | "WARN" | "REJECT_REVIEW_REQUIRED";
  warnings: string[];
};
