/**
 * A small syntax highlighter for the Python shown in the code windows.
 *
 * Token kinds: keywords, the names being defined, function calls, built-ins (and np, pd,
 * self), constants, strings, docstrings, comments, numbers, decorators and operators;
 * everything else is plain text. Multi-line strings keep their kind on every line they span,
 * including blank lines inside them, so comments and docstrings can be hidden cleanly.
 */

export type TokenKind =
  | "keyword"
  | "definition"
  | "call"
  | "builtin"
  | "constant"
  | "string"
  | "docstring"
  | "comment"
  | "number"
  | "decorator"
  | "operator"
  | "plain";

export interface Token {
  kind: TokenKind;
  text: string;
}

const words = (list: string) => new Set(list.split(" "));
const KEYWORDS = words(
  "and as assert async await break class continue def del elif else except finally for from " +
    "global if import in is lambda nonlocal not or pass raise return try while with yield",
);
const CONSTANTS = words("True False None");
const BUILTINS = words(
  "abs all any bool dict enumerate float int isinstance len list map max min np pd print " +
    "range round self set sorted str sum super tuple type zip",
);

// One alternative per kind of token, tried left to right at each position. A string may have
// a prefix (r, b, f, u, rb, ...) and is triple-quoted, or single-line with escapes.
const PATTERN = new RegExp(
  [
    String.raw`(?<comment>#[^\n]*)`,
    String.raw`(?<string>[rRbBfFuU]{0,2}(?:"""[\s\S]*?"""|'''[\s\S]*?'''|"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*'))`,
    String.raw`(?<decorator>@[A-Za-z_][\w.]*)`,
    String.raw`(?<number>\b\d[\d_]*(?:\.\d[\d_]*)?(?:[eE][+-]?\d+)?\b)`,
    String.raw`(?<word>[A-Za-z_]\w*)`,
    String.raw`(?<operator>[-+*/@%=<>!&|^~]+)`,
  ].join("|"),
  "g",
);
const TRIPLE_QUOTED = /^[rRbBfFuU]{0,2}("""|''')/;
const OPENS_A_CALL = /^\s*\(/;

/** The kind of a word, given what precedes and follows it. */
function wordKind(word: string, nameFollows: boolean, before: string, rest: string): TokenKind {
  const call = OPENS_A_CALL.test(rest) ? "call" : "plain";
  if (before === ".") return call; // an attribute or method: x.sum() is not the built-in sum
  if (nameFollows) return "definition";
  if (KEYWORDS.has(word)) return "keyword";
  if (CONSTANTS.has(word)) return "constant";
  if (BUILTINS.has(word)) return "builtin";
  return call;
}

/** The whole source as a flat list of tokens. */
export function tokenize(source: string): Token[] {
  const tokens: Token[] = [];
  let position = 0;
  let nameFollows = false; // the word after `def` or `class` is the name being defined
  for (const match of source.matchAll(PATTERN)) {
    const start = match.index ?? 0;
    const end = start + match[0].length;
    if (start > position) tokens.push({ kind: "plain", text: source.slice(position, start) });
    const groups = match.groups ?? {};
    let kind: TokenKind;
    if (groups.comment) kind = "comment";
    else if (groups.string) kind = TRIPLE_QUOTED.test(groups.string) ? "docstring" : "string";
    else if (groups.decorator) kind = "decorator";
    else if (groups.number) kind = "number";
    else if (groups.operator) kind = "operator";
    else
      kind = wordKind(
        groups.word ?? "",
        nameFollows,
        source[start - 1],
        source.slice(end, end + 8),
      );
    nameFollows = kind === "keyword" && (groups.word === "def" || groups.word === "class");
    tokens.push({ kind, text: match[0] });
    position = end;
  }
  if (position < source.length) tokens.push({ kind: "plain", text: source.slice(position) });
  return tokens;
}

/** The source split into lines of tokens (a token spanning lines is split, keeping its kind). */
export function tokenizeLines(source: string): Token[][] {
  const lines: Token[][] = [[]];
  for (const token of tokenize(source.replace(/\n+$/, ""))) {
    token.text.split("\n").forEach((part, i) => {
      if (i > 0) lines.push([]);
      // An empty part of a multi-line string still marks its line as part of that string.
      if (part || token.kind === "docstring") {
        lines[lines.length - 1].push({ kind: token.kind, text: part });
      }
    });
  }
  return lines;
}

const isComment = (token: Token) => token.kind === "comment" || token.kind === "docstring";

/** A line without its comments and docstrings, or null if nothing else is left on it. */
export function withoutComments(tokens: Token[]): Token[] | null {
  if (!tokens.some(isComment)) return tokens;
  const code = tokens.filter((token) => !isComment(token));
  if (code.every((token) => !token.text.trim())) return null;
  const last = code[code.length - 1];
  return [...code.slice(0, -1), { ...last, text: last.text.trimEnd() }];
}
