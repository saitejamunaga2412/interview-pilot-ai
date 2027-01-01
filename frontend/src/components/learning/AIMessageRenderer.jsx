import React, { useState } from "react";
import { marked } from "marked";
import DOMPurify from "dompurify";
import { Copy, Check, Eye, EyeOff } from "lucide-react";
import InteractiveVisualizer from "./visualizer/InteractiveVisualizer";

// Configure marked options
marked.setOptions({
  gfm: true,
  breaks: true,
});

const CODE_KEYWORDS = new Set([
  "def", "class", "return", "if", "elif", "else", "for", "while", "in", "not", "and", "or",
  "import", "from", "as", "try", "except", "finally", "raise", "with", "pass", "break",
  "continue", "async", "await", "lambda", "yield", "True", "False", "None",
  "function", "const", "let", "var", "export", "default", "new", "this", "null", "undefined",
  "true", "false", "switch", "case", "throw", "catch", "typeof", "instanceof",
  "public", "private", "protected", "static", "void", "int", "float", "double", "boolean",
  "String", "List", "Dict", "SELECT", "FROM", "WHERE", "JOIN", "INNER", "LEFT", "RIGHT",
  "ON", "GROUP", "BY", "ORDER", "INSERT", "INTO", "VALUES", "UPDATE", "SET", "DELETE"
]);

function renderHighlightedLine(line, lineIdx) {
  // Comments (# or // or --)
  const commentIdx = (() => {
    const hashIdx = line.indexOf("#");
    const slashIdx = line.indexOf("//");
    const sqlIdx = line.indexOf("--");
    const candidates = [hashIdx, slashIdx, sqlIdx].filter((i) => i >= 0);
    return candidates.length ? Math.min(...candidates) : -1;
  })();

  const codePart = commentIdx >= 0 ? line.slice(0, commentIdx) : line;
  const commentPart = commentIdx >= 0 ? line.slice(commentIdx) : "";

  const tokenRegex = /("(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|`(?:\\.|[^`\\])*`|\b\d+(?:\.\d+)?\b|\b[A-Za-z_][A-Za-z0-9_]*\b)/g;
  const nodes = [];
  let lastIndex = 0;
  let match;
  let tokIdx = 0;

  while ((match = tokenRegex.exec(codePart)) !== null) {
    if (match.index > lastIndex) {
      nodes.push(codePart.slice(lastIndex, match.index));
    }
    const token = match[0];
    if (token.startsWith('"') || token.startsWith("'") || token.startsWith("`")) {
      nodes.push(<span key={`s-${lineIdx}-${tokIdx++}`} className="text-emerald-300">{token}</span>);
    } else if (/^\d/.test(token)) {
      nodes.push(<span key={`n-${lineIdx}-${tokIdx++}`} className="text-amber-300">{token}</span>);
    } else if (CODE_KEYWORDS.has(token)) {
      nodes.push(<span key={`k-${lineIdx}-${tokIdx++}`} className="text-purple-300 font-semibold">{token}</span>);
    } else {
      nodes.push(token);
    }
    lastIndex = tokenRegex.lastIndex;
  }

  if (lastIndex < codePart.length) {
    nodes.push(codePart.slice(lastIndex));
  }
  if (commentPart) {
    nodes.push(<span key={`c-${lineIdx}`} className="text-slate-400 italic">{commentPart}</span>);
  }
  return nodes;
}

function normalizeInlineMath(mdText) {
  if (!mdText) return "";
  return mdText.replace(/\$([^$\n]{1,80})\$/g, (_, expr) => {
    let clean = expr
      .replace(/\\log\s*/g, "log ")
      .replace(/\\text\{([^}]*)\}/g, "$1")
      .replace(/\\frac\{([^}]*)\}\{([^}]*)\}/g, "($1) / ($2)")
      .replace(/\\times/g, "×")
      .replace(/\\cdot/g, "·")
      .replace(/\\le/g, "≤")
      .replace(/\\ge/g, "≥")
      .replace(/\\neq/g, "≠")
      .replace(/\s+/g, " ")
      .trim();
    return `\`${clean}\``;
  });
}

export default function AIMessageRenderer({ content, msgIdx }) {
  const [copiedIdx, setCopiedIdx] = useState(null);
  const [svgSourceVisible, setSvgSourceVisible] = useState({});

  if (!content) return null;

  const handleCopy = (codeText, key) => {
    navigator.clipboard.writeText(codeText);
    setCopiedIdx(key);
    setTimeout(() => setCopiedIdx(null), 2000);
  };

  const toggleSvgSource = (key) => {
    setSvgSourceVisible((prev) => ({ ...prev, [key]: !prev[key] }));
  };

  // Split content by fenced code blocks
  const parts = content.split(/(```[\s\S]*?```)/g);

  return (
    <div className="space-y-2 text-[13px] leading-relaxed text-inherit overflow-x-hidden">
      {parts.map((part, pIdx) => {
        const blockKey = `${msgIdx}-${pIdx}`;

        if (part.startsWith("```")) {
          const match = part.match(/^```([a-zA-Z0-9_-]*)\n?([\s\S]*?)\n?```$/);
          const rawLang = match ? match[1].trim().toLowerCase() : "";
          const codeText = match ? match[2].trim() : part.slice(3, -3).trim();
          const language = rawLang || (codeText.startsWith("<svg") ? "svg" : "code");

          // 1. Interactive Visualization (JSON)
          if (language === "visualization") {
            try {
              const visualData = JSON.parse(codeText);
              return (
                <div key={blockKey} className="my-2">
                  <InteractiveVisualizer data={visualData} />
                </div>
              );
            } catch (e) {
              console.error("Failed to parse interactive visualizer data:", e);
            }
          }

          // 2. SVG Visualization Diagram
          if (language === "svg" || codeText.trim().startsWith("<svg")) {
            const cleanSvg = DOMPurify.sanitize(codeText, {
              USE_PROFILES: { svg: true, svgFilters: true }
            });

            return (
              <div key={blockKey} className="my-3 rounded-xl border border-border bg-surface overflow-hidden shadow-sm">
                <div className="bg-surface-2 px-3 py-1.5 flex justify-between items-center text-[10px] font-mono text-text-muted border-b border-border select-none">
                  <div className="flex items-center gap-1.5">
                    <span className="w-2 h-2 rounded-full bg-cyan-500" />
                    <span className="uppercase font-bold text-primary-700 dark:text-cyan-400 tracking-wider">Visual Diagram</span>
                  </div>
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      onClick={() => toggleSvgSource(blockKey)}
                      className="inline-flex items-center gap-1 text-text-muted hover:text-text-primary transition-colors cursor-pointer select-none"
                      title="Toggle SVG code"
                    >
                      {svgSourceVisible[blockKey] ? <EyeOff size={11} /> : <Eye size={11} />}
                      <span>{svgSourceVisible[blockKey] ? "Hide Source" : "View Source"}</span>
                    </button>
                    <button
                      type="button"
                      onClick={() => handleCopy(codeText, blockKey)}
                      className="inline-flex items-center gap-1 text-text-muted hover:text-text-primary transition-colors cursor-pointer select-none"
                      title="Copy SVG XML"
                    >
                      {copiedIdx === blockKey ? <Check size={11} className="text-emerald-500" /> : <Copy size={11} />}
                      <span>{copiedIdx === blockKey ? "Copied" : "Copy"}</span>
                    </button>
                  </div>
                </div>

                {/* Rendered SVG graphic */}
                <div
                  className="p-4 flex items-center justify-center min-h-[140px] bg-[#0F172A] overflow-x-auto text-slate-100 [&>svg]:max-w-full [&>svg]:h-auto"
                  dangerouslySetInnerHTML={{ __html: cleanSvg }}
                />

                {/* Optional source preview */}
                {svgSourceVisible[blockKey] && (
                  <pre className="p-3 text-[11px] font-mono text-emerald-300 bg-[#0B1120] border-t border-border overflow-x-auto leading-relaxed select-text">
                    <code>{codeText}</code>
                  </pre>
                )}
              </div>
            );
          }

          // 3. Regular Code Blocks with lightweight syntax highlighting
          const codeLines = codeText.split("\n");
          return (
            <div key={blockKey} className="my-2.5 rounded-xl overflow-hidden bg-[#0F172A] border border-border shadow-sm">
              <div className="bg-[#1E293B] px-3 py-1.5 flex justify-between items-center text-[10px] font-mono text-slate-300 border-b border-slate-700 select-none">
                <span className="uppercase font-bold text-cyan-300 tracking-wide select-none">
                  {language || "code"}
                </span>
                <button
                  type="button"
                  onClick={() => handleCopy(codeText, blockKey)}
                  className="inline-flex items-center gap-1 text-slate-300 hover:text-white transition-colors cursor-pointer select-none"
                  title="Copy code"
                  tabIndex={0}
                >
                  {copiedIdx === blockKey ? (
                    <Check size={11} className="text-emerald-400 shrink-0" />
                  ) : (
                    <Copy size={11} className="shrink-0" />
                  )}
                  <span className="select-none">{copiedIdx === blockKey ? "Copied" : "Copy"}</span>
                </button>
              </div>
              <pre className="p-3 text-[11.5px] font-mono text-slate-100 overflow-x-auto leading-relaxed select-text">
                <code>
                  {codeLines.map((line, lIdx) => (
                    <React.Fragment key={lIdx}>
                      {renderHighlightedLine(line, lIdx)}
                      {lIdx < codeLines.length - 1 ? "\n" : null}
                    </React.Fragment>
                  ))}
                </code>
              </pre>
            </div>
          );
        }

        const normalizedPart = normalizeInlineMath(part);

        // 4. Markdown Text (Headings, bold, lists, tables, inline code, and sanitized inline SVGs)
        if (normalizedPart.includes("<svg") && normalizedPart.includes("</svg>")) {
          const sanitizedWithSvg = DOMPurify.sanitize(marked.parse(normalizedPart), {
            USE_PROFILES: { html: true, svg: true, svgFilters: true }
          });
          return (
            <div
              key={blockKey}
              className="prose-chat leading-relaxed [&_svg]:max-w-full [&_svg]:inline-block"
              dangerouslySetInnerHTML={{ __html: sanitizedWithSvg }}
            />
          );
        }

        const rawHtml = marked.parse(normalizedPart);
        const wrappedHtml = rawHtml
          .replace(/<table>/g, '<div class="overflow-x-auto my-2"><table>')
          .replace(/<\/table>/g, "</table></div>");
        const parsedHtml = DOMPurify.sanitize(wrappedHtml);
        return (
          <div
            key={blockKey}
            className="prose-chat leading-relaxed"
            dangerouslySetInnerHTML={{ __html: parsedHtml }}
          />
        );
      })}
    </div>
  );
}
