import React from "react";

/**
 * Minimal, safe renderer for the report Markdown produced by doc_writer_agent.
 * Supports exactly what the generator emits: # / ## headings, paragraphs,
 * "- " and "1. " lists, pipe tables and **bold** inline text.
 * (No dangerouslySetInnerHTML: text is rendered as React nodes.)
 */

function renderInline(text) {
  // Split on **bold** markers and render odd segments as <strong>.
  const parts = text.split("**");
  return parts.map((part, i) => (i % 2 === 1 ? <strong key={i}>{part}</strong> : part));
}

function renderBlock(lines) {
  // Pipe table?
  if (lines[0]?.trim().startsWith("|")) {
    const rows = lines
      .map((l) => l.trim().replace(/^\||\|$/g, "").split("|").map((c) => c.trim()))
      .filter((cells) => !cells.every((c) => /^:?-{2,}:?$/.test(c.replace(/\s/g, ""))));
    if (!rows.length) return null;
    const [head, ...body] = rows;
    return (
      <table key={lines.join("").length}>
        <thead>
          <tr>{head.map((c, i) => <th key={i}>{renderInline(c)}</th>)}</tr>
        </thead>
        <tbody>
          {body.map((cells, r) => (
            <tr key={r}>{cells.map((c, i) => <td key={i}>{renderInline(c)}</td>)}</tr>
          ))}
        </tbody>
      </table>
    );
  }
  // List?
  if (lines.every((l) => /^\s*(-|\d+\.)\s+/.test(l))) {
    return (
      <ul key={lines.join("").length}>
        {lines.map((l, i) => (
          <li key={i}>{renderInline(l.replace(/^\s*(-|\d+\.)\s+/, ""))}</li>
        ))}
      </ul>
    );
  }
  return (
    <p key={lines.join("").length}>
      {lines.map((l, i) => (
        <React.Fragment key={i}>
          {renderInline(l)}
          {i < lines.length - 1 ? " " : ""}
        </React.Fragment>
      ))}
    </p>
  );
}

export default function MarkdownReport({ markdown }) {
  const sections = [];
  let current = { title: null, lines: [] };
  for (const line of (markdown || "").split("\n")) {
    if (/^#{1,2}\s+/.test(line) && line.trim().length > 2) {
      sections.push(current);
      current = { title: line.replace(/^#{1,2}\s+/, "").trim(), lines: [] };
    } else {
      current.lines.push(line);
    }
  }
  sections.push(current);

  return (
    <div>
      {sections.map((section, si) => {
        // Group consecutive non-empty lines into blocks per section.
        const blocks = [];
        let buffer = [];
        const flush = () => { if (buffer.length) { blocks.push(buffer); buffer = []; } };
        for (const line of section.lines) {
          if (line.trim() === "") flush();
          else buffer.push(line);
        }
        flush();
        return (
          <div className="report-section" key={si}>
            {section.title && <h2>{section.title}</h2>}
            {blocks.map((b, bi) => <React.Fragment key={bi}>{renderBlock(b)}</React.Fragment>)}
          </div>
        );
      })}
    </div>
  );
}
