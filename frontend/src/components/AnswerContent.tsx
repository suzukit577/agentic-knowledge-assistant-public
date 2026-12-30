/** Render a safe Markdown subset of model answers as React elements. */

import type { ReactNode } from "react";

type Props = {
  text: string;
  streaming?: boolean;
};

export function AnswerContent({ text, streaming = false }: Props) {
  const blocks = parseBlocks(text);
  return (
    <div className="answer-text">
      {blocks.map((block, index) => renderBlock(block, index))}
      {streaming && <span className="streaming-cursor" aria-hidden="true" />}
    </div>
  );
}

type Block =
  | { kind: "paragraph"; lines: string[] }
  | { kind: "bullets"; items: string[] }
  | { kind: "steps"; items: string[] }
  | { kind: "table"; header: string[]; rows: string[][] };

function parseBlocks(text: string): Block[] {
  const lines = text.replace(/\r\n?/g, "\n").split("\n");
  const blocks: Block[] = [];
  for (let index = 0; index < lines.length;) {
    if (!lines[index].trim()) {
      index += 1;
      continue;
    }
    if (isTableStart(lines, index)) {
      const header = splitTableRow(lines[index]);
      const rows: string[][] = [];
      index += 2;
      while (index < lines.length && isTableRow(lines[index])) {
        rows.push(splitTableRow(lines[index]));
        index += 1;
      }
      blocks.push({ kind: "table", header, rows });
      continue;
    }
    const bullet = /^\s*[-*]\s+(.+)$/.exec(lines[index]);
    if (bullet) {
      const items: string[] = [];
      while (index < lines.length) {
        const match = /^\s*[-*]\s+(.+)$/.exec(lines[index]);
        if (!match) break;
        items.push(match[1].trim());
        index += 1;
      }
      blocks.push({ kind: "bullets", items });
      continue;
    }
    const step = /^\s*\d+[.)]\s+(.+)$/.exec(lines[index]);
    if (step) {
      const items: string[] = [];
      while (index < lines.length) {
        const match = /^\s*\d+[.)]\s+(.+)$/.exec(lines[index]);
        if (!match) break;
        items.push(match[1].trim());
        index += 1;
      }
      blocks.push({ kind: "steps", items });
      continue;
    }
    const paragraph: string[] = [];
    while (
      index < lines.length &&
      lines[index].trim() &&
      !isTableStart(lines, index) &&
      !/^\s*[-*]\s+/.test(lines[index]) &&
      !/^\s*\d+[.)]\s+/.test(lines[index])
    ) {
      paragraph.push(lines[index].trim());
      index += 1;
    }
    blocks.push({ kind: "paragraph", lines: paragraph });
  }
  return blocks;
}

function renderBlock(block: Block, key: number): ReactNode {
  if (block.kind === "table") {
    return (
      <div className="answer-table-wrap" key={key}>
        <table>
          <thead>
            <tr>
              {block.header.map((cell, i) => (
                <th key={i}>{cell}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {block.rows.map((row, rowIndex) => (
              <tr key={rowIndex}>
                {row.map((cell, i) => (
                  <td key={i}>{cell}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    );
  }
  if (block.kind === "bullets") {
    return (
      <ul key={key}>
        {block.items.map((item, i) => (
          <li key={i}>{item}</li>
        ))}
      </ul>
    );
  }
  if (block.kind === "steps") {
    return (
      <ol key={key}>
        {block.items.map((item, i) => (
          <li key={i}>{item}</li>
        ))}
      </ol>
    );
  }
  return (
    <p key={key}>
      {block.lines.map((line, i) => (
        <span key={i}>{line}</span>
      ))}
    </p>
  );
}

function isTableStart(lines: string[], index: number): boolean {
  return (
    isTableRow(lines[index]) &&
    index + 1 < lines.length &&
    /^\s*\|?\s*:?-{3,}/.test(lines[index + 1])
  );
}

function isTableRow(line: string): boolean {
  return line.includes("|") && splitTableRow(line).length >= 2;
}

function splitTableRow(line: string): string[] {
  return line
    .trim()
    .replace(/^\|/, "")
    .replace(/\|$/, "")
    .split("|")
    .map((cell) => cell.trim());
}
