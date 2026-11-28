export type AssistantAnswerBlock =
  | { type: "heading"; level: 1 | 2 | 3; text: string }
  | { type: "paragraph"; text: string }
  | { type: "bullets"; items: string[] }
  | { type: "ordered"; items: string[] }
  | { type: "quote"; text: string }
  | { type: "code"; language?: string; text: string }
  | { type: "formula"; text: string }
  | { type: "divider" };

export type FormattedAssistantAnswer = {
  blocks: AssistantAnswerBlock[];
  citations: string[];
};

const CITATION_PATTERN = /\[(?:source|note|insight):[a-zA-Z0-9_\-:]+\]/g;
const CITATION_ID_PATTERN = /(?:source|note|insight):[a-zA-Z0-9_\-:]+/g;

function formatLatexFormula(latex: string): string {
  return latex
    .replace(/\\text\{([^{}]*)\}/g, "$1")
    .replace(/\\frac\{([^{}]+)\}\{([^{}]+)\}/g, "($1) / ($2)")
    .replace(/\\(?:displaystyle|left|right)/g, "")
    .replace(/[{}]/g, "")
    .replace(/\s+/g, " ")
    .trim();
}

function cleanRawRecordIdLeaks(text: string): string {
  return text
    // Remove multi-id bracketed citations e.g. [source:abc, note:def]
    .replace(/\[\s*(?:source|note|insight):[a-zA-Z0-9_\-:\s,]+\]/gi, "")
    // Remove standalone bracketed citations e.g. [source:abc]
    .replace(/\[(?:source|note|insight):[a-zA-Z0-9_\-:]+\]/gi, "")
    // Remove leaked unbracketed record IDs e.g. ", note:p5b1diyv84kjcf2d1du2]" or "note:p5b1diyv84kjcf2d1du2]"
    .replace(/,?\s*(?:source|note|insight):[a-zA-Z0-9_\-:]+\]?/gi, "")
    // Remove unclosed record ID leaks e.g. "[source:abc, note:def" or trailing ["
    .replace(/\[\s*(?:source|note|insight):[a-zA-Z0-9_\-:\s,]*/gi, "")
    .replace(/\[\s*(?:"|')?\s*$/gi, "")
    // Filter out English meta-audit checklists e.g. "- Language correct (Vietnamese)? Checked."
    .replace(/^.*?\?\s*Checked\.?$/gm, "")
    .replace(/^.*?\bChecked\.?$/gm, "")
    .replace(/[ \t]{2,}/g, " ");
}

function stripMetaPreambles(text: string): string {
  return cleanRawRecordIdLeaks(text)
    .replace(/^Dưới đây là phần tóm tắt[\s\S]*?(?=\n\n|\n[#*]|\nTài liệu)/i, "")
    .replace(/^Dưới đây là[\s\S]*?(?=\n\n|\n[#*]|\nTài liệu)/i, "")
    .replace(/\*\(Lưu ý: Tất cả các nội dung thuộc Mục II[\s\S]*?\)\*/gi, "")
    .replace(/\*Lưu ý: Do tài liệu gốc[\s\S]*?\*/gi, "")
    .trim();
}

function normalizeAnswerText(text: string): string {
  const cleanedText = stripMetaPreambles(text);
  const normalizeTextSegment = (segment: string) => {
    const withoutCitations = cleanRawRecordIdLeaks(segment);
    const withFormulaLines = withoutCitations.replace(
      /(?:\*\*Công thức:\*\*\s*)?\$\$([\s\S]*?)\$\$/g,
      (_match, formula: string) => `\n@@formula:${formatLatexFormula(formula)}\n`,
    );

    return withFormulaLines
      .replace(/([.!?])\s+[*-]\s+(?=\*\*)/g, "$1\n* ")
      .replace(/[ \t]+\n/g, "\n")
      .replace(/\n{3,}/g, "\n\n");
  };

  return cleanedText
    .split(/(```[\s\S]*?(?:```|$))/g)
    .map((segment) => segment.startsWith("```") ? segment : normalizeTextSegment(segment))
    .join("")
    .trim();
}

function cleanText(text: string): string {
  return text.replace(/\s+([,.;:!?])/g, "$1").replace(/\s{2,}/g, " ").trim();
}

function citationIds(text: string): string[] {
  return Array.from(text.matchAll(CITATION_ID_PATTERN), (match) => match[1]).filter(
    (citation, index, all) => all.indexOf(citation) === index,
  );
}

export function formatAssistantAnswer(text: string): FormattedAssistantAnswer {
  const originalText = text || "";
  const normalizedText = normalizeAnswerText(originalText);
  const blocks: AssistantAnswerBlock[] = [];
  const paragraphLines: string[] = [];
  let bulletItems: string[] = [];
  let listType: "bullets" | "ordered" | null = null;
  let codeLanguage: string | undefined;
  let codeLines: string[] = [];
  let isInCodeBlock = false;

  const flushParagraph = () => {
    const paragraph = cleanText(paragraphLines.join(" "));
    if (paragraph) {
      blocks.push({ type: "paragraph", text: paragraph });
    }
    paragraphLines.length = 0;
  };
  const flushBullets = () => {
    if (bulletItems.length > 0) {
      blocks.push({
        type: listType || "bullets",
        items: bulletItems.map(cleanText),
      });
    }
    bulletItems = [];
    listType = null;
  };

  const flushCodeBlock = () => {
    const code = codeLines.join("\n").trim();
    if (code) {
      blocks.push({ type: "code", language: codeLanguage, text: code });
    }
    codeLanguage = undefined;
    codeLines = [];
    isInCodeBlock = false;
  };

  for (const rawLine of normalizedText.split("\n")) {
    const line = rawLine.trim();

    if (isInCodeBlock) {
      if (line.startsWith("```")) {
        flushCodeBlock();
      } else {
        codeLines.push(rawLine);
      }
      continue;
    }

    if (line.startsWith("```")) {
      flushParagraph();
      flushBullets();
      isInCodeBlock = true;
      codeLanguage = line.slice(3).trim() || undefined;
      continue;
    }

    if (!line) {
      flushParagraph();
      flushBullets();
      continue;
    }

    const heading = line.match(/^(#{1,3})\s+(.+)$/);
    if (heading) {
      flushParagraph();
      flushBullets();
      blocks.push({
        type: "heading",
        level: heading[1].length as 1 | 2 | 3,
        text: cleanText(heading[2]),
      });
      continue;
    }
    if (/^(?:---|\*\*\*|___)$/.test(line)) {
      flushParagraph();
      flushBullets();
      blocks.push({ type: "divider" });
      continue;
    }
    if (line.startsWith("@@formula:")) {
      flushParagraph();
      flushBullets();
      blocks.push({ type: "formula", text: line.slice("@@formula:".length) });
      continue;
    }

    const quote = line.match(/^>\s?(.*)$/);
    if (quote) {
      flushParagraph();
      flushBullets();
      blocks.push({ type: "quote", text: cleanText(quote[1]) });
      continue;
    }

    const bullet = line.match(/^[-*•]\s+(.+)$/);
    const ordered = line.match(/^\d+\.\s+(.+)$/);
    if (bullet || ordered) {
      flushParagraph();
      const nextListType = ordered ? "ordered" : "bullets";
      if (listType && listType !== nextListType) {
        flushBullets();
      }
      listType = nextListType;
      bulletItems.push((bullet || ordered)![1]);
      continue;
    }

    flushBullets();
    paragraphLines.push(line);
  }

  flushParagraph();
  flushBullets();
  if (isInCodeBlock) {
    flushCodeBlock();
  }

  return { blocks, citations: citationIds(originalText) };
}
