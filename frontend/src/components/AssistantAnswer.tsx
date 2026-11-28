import { Fragment } from "react";
import { formatAssistantAnswer } from "@/lib/assistant-answer";
import { User } from "lucide-react";

function InlineText({ text }: { text: string }) {
  return (
    <>
      {text.split(/(\*\*[^*]+\*\*|`[^`]+`|\*[^*\n]+\*|_[^_\n]+_)/g).map((part, index) =>
        part.startsWith("**") && part.endsWith("**") ? (
          <strong key={index} className="font-bold text-ink">{part.slice(2, -2)}</strong>
        ) : part.startsWith("`") && part.endsWith("`") ? (
          <code key={index} className="rounded bg-ink/5 px-1 py-0.5 font-mono text-[0.88em] text-ink">{part.slice(1, -1)}</code>
        ) : (part.startsWith("*") && part.endsWith("*")) || (part.startsWith("_") && part.endsWith("_")) ? (
          <em key={index}>{part.slice(1, -1)}</em>
        ) : (
          <Fragment key={index}>{part}</Fragment>
        ),
      )}
    </>
  );
}

const SPEAKER_COLOR_CLASSES = [
  "border-l-4 border-indigo-500 bg-indigo-50/20 text-indigo-950",
  "border-l-4 border-emerald-500 bg-emerald-50/20 text-emerald-950",
  "border-l-4 border-amber-500 bg-amber-50/20 text-amber-950",
  "border-l-4 border-pink-500 bg-pink-50/20 text-pink-950",
  "border-l-4 border-cyan-500 bg-cyan-50/20 text-cyan-950",
];

function getSpeakerColor(speaker: string) {
  const hash = speaker.split("").reduce((acc, char) => acc + char.charCodeAt(0), 0);
  return SPEAKER_COLOR_CLASSES[hash % SPEAKER_COLOR_CLASSES.length];
}

type AssistantAnswerProps = {
  text: string;
  variant?: "chat" | "script" | "natural";
};

export function AssistantAnswer({ text, variant = "chat" }: AssistantAnswerProps) {
  const { blocks } = formatAssistantAnswer(text);

  return (
    <div className="space-y-3">
      {blocks.map((block, index) => {
        if (block.type === "heading") {
          const headingClass =
            block.level === 1
              ? "font-sans text-base font-extrabold text-ink tracking-tight border-b border-line/60 pb-1.5 mt-2"
              : block.level === 2
              ? "font-sans text-sm font-bold text-ink border-t border-line/60 pt-3 mt-2"
              : "font-sans text-[13px] font-bold text-ink mt-1";
          const Heading = block.level === 1 ? "h1" : block.level === 2 ? "h2" : "h3";
          return (
            <Heading key={index} className={headingClass}>
              <InlineText text={block.text} />
            </Heading>
          );
        }

        if (block.type === "bullets") {
          return (
            <ul key={index} className="list-disc space-y-1.5 pl-5 marker:text-accent font-serif text-[14.5px] leading-relaxed text-ink/95">
              {block.items.map((item, itemIndex) => (
                <li key={itemIndex}>
                  <InlineText text={item} />
                </li>
              ))}
            </ul>
          );
        }

        if (block.type === "ordered") {
          return (
            <ol key={index} className="list-decimal space-y-1.5 pl-5 marker:font-bold marker:text-accent font-serif text-[14.5px] leading-relaxed text-ink/95">
              {block.items.map((item, itemIndex) => (
                <li key={itemIndex}>
                  <InlineText text={item} />
                </li>
              ))}
            </ol>
          );
        }

        if (block.type === "formula") {
          return (
            <div key={index} role="math" className="rounded-md border border-accent/20 bg-accent-soft/20 px-3.5 py-2.5 font-serif text-ink">
              <span className="mr-2 font-sans text-[10px] font-bold uppercase tracking-wide text-accent">Công thức</span>
              {block.text}
            </div>
          );
        }

        if (block.type === "quote") {
          return (
            <blockquote key={index} className="border-l-4 border-accent/80 bg-accent-soft/20 py-2.5 pl-4 pr-3 italic font-serif text-[14.5px] leading-relaxed text-ink/90 rounded-r-md">
              <InlineText text={block.text} />
            </blockquote>
          );
        }

        if (block.type === "code") {
          return (
            <pre key={index} className="overflow-x-auto rounded-md border border-line/70 bg-ink/[0.03] p-3 font-mono text-xs leading-5 text-ink">
              <code data-language={block.language}>{block.text}</code>
            </pre>
          );
        }

        if (block.type === "divider") {
          return <hr key={index} className="border-line/70 my-2" />;
        }

        // Paragraph handling: check if speaker dialogue format `**Speaker Name**: Text` or `Speaker Name: Text`
        const speakerMatch = block.text.match(/^(?:\*\*([^*]+)\*\*|([A-Z][a-zA-Z0-9_\s.]{1,30}))\s*:\s*([\s\S]*)/);
        if (speakerMatch) {
          const speakerName = (speakerMatch[1] || speakerMatch[2]).trim();
          const dialogueText = speakerMatch[3].trim();
          const colorClass = getSpeakerColor(speakerName);

          return (
            <div key={index} className={`p-4 rounded-r-xl rounded-l-xs border border-line/50 shadow-2xs space-y-2 transition-all ${colorClass}`}>
              <div className="font-bold text-xs flex items-center gap-1.5 opacity-90 font-sans">
                <User className="h-3.5 w-3.5 shrink-0" />
                <span>{speakerName}</span>
              </div>
              <p className="m-0 font-serif text-[14.5px] leading-relaxed text-ink/95">
                <InlineText text={dialogueText} />
              </p>
            </div>
          );
        }

        // Standard natural text paragraph card
        return (
          <div key={index} className="p-4 rounded-r-xl rounded-l-xs border-l-4 border-accent/70 bg-white/90 border border-line/50 shadow-2xs space-y-1.5 transition-all">
            <p className="m-0 font-serif text-[14.5px] leading-relaxed text-ink/95">
              <InlineText text={block.text} />
            </p>
          </div>
        );
      })}
    </div>
  );
}
