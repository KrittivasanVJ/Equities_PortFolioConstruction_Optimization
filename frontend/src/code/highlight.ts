/**
 * A small syntax highlighter for the code shown in the code windows: the server's Python, and
 * the TypeScript of the interface (on the Architecture page).
 *
 * Token kinds: keywords, the names being defined, function calls, built-ins (and np, pd,
 * self), constants, strings, docstrings, comments, numbers, decorators and operators;
 * everything else is plain text. Multi-line strings and comments keep their kind on every line
 * they span, including blank lines inside them, so comments and docstrings can be hidden
 * cleanly.
 */

export type Language = "python" | "typescript";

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

interface Grammar {
  pattern: RegExp;
  keywords: Set<string>;
  constants: Set<string>;
  builtins: Set<string>;
  /** Keywords after which the next word, on the same line, is the name being defined. */
  definers: Set<string>;
}

// One alternative per kind of token, tried left to right at each position. A Python string
// may have a prefix (r, b, f, u, rb, ...) and is triple-quoted, or single-line with escapes.
const PYTHON: Grammar = {
  pattern: new RegExp(
    [
      String.raw`(?<comment>#[^\n]*)`,
      String.raw`(?<string>[rRbBfFuU]{0,2}(?:"""[\s\S]*?"""|'''[\s\S]*?'''|"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*'))`,
      String.raw`(?<decorator>@[A-Za-z_][\w.]*)`,
      String.raw`(?<number>\b\d[\d_]*(?:\.\d[\d_]*)?(?:[eE][+-]?\d+)?\b)`,
      String.raw`(?<word>[A-Za-z_]\w*)`,
      String.raw`(?<operator>[-+*/@%=<>!&|^~]+)`,
    ].join("|"),
    "g",
  ),
  keywords: words(
    "and as assert async await break class continue def del elif else except finally for from " +
      "global if import in is lambda nonlocal not or pass raise return try while with yield",
  ),
  constants: words("True False None"),
  builtins: words(
    "abs all any bool dict enumerate float int isinstance len list map max min np pd print " +
      "range round self set sorted str sum super tuple type zip",
  ),
  definers: words("def class"),
};

// TypeScript: line and block comments; double-quoted, single-quoted and template strings.
const TYPESCRIPT: Grammar = {
  pattern: new RegExp(
    [
      String.raw`(?<comment>\/\/[^\n]*|\/\*[\s\S]*?\*\/)`,
      String.raw`(?<string>"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*'|` + "`(?:\\\\.|[^`\\\\])*`)",
      String.raw`(?<number>\b\d[\d_]*(?:\.\d[\d_]*)?(?:[eE][+-]?\d+)?\b)`,
      String.raw`(?<word>[A-Za-z_$][\w$]*)`,
      String.raw`(?<operator>[-+*/%=<>!&|^~?:]+)`,
    ].join("|"),
    "g",
  ),
  keywords: words(
    "as async await break case catch class const continue default delete do else export " +
      "extends finally for from function if import in instanceof interface let new of return " +
      "switch throw try type typeof var void while yield",
  ),
  constants: words("true false null undefined this"),
  builtins: words(
    "Array Boolean Date Error JSON Math Number Object Promise Record String console document " +
      "fetch window",
  ),
  definers: words("function class interface const let"),
};

const GRAMMARS: Record<Language, Grammar> = { python: PYTHON, typescript: TYPESCRIPT };

const TRIPLE_QUOTED = /^[rRbBfFuU]{0,2}("""|''')/;
const OPENS_A_CALL = /^\s*\(/;

/** The kind of a word, given what precedes and follows it. */
function wordKind(
  grammar: Grammar,
  word: string,
  nameFollows: boolean,
  before: string,
  rest: string,
): TokenKind {
  const call = OPENS_A_CALL.test(rest) ? "call" : "plain";
  if (before === ".") return call; // an attribute or method: x.sum() is not the built-in sum
  if (nameFollows) return "definition";
  if (grammar.keywords.has(word)) return "keyword";
  if (grammar.constants.has(word)) return "constant";
  if (grammar.builtins.has(word)) return "builtin";
  return call;
}

/** The whole source as a flat list of tokens. */
export function tokenize(source: string, language: Language = "python"): Token[] {
  const grammar = GRAMMARS[language];
  const tokens: Token[] = [];
  let position = 0;
  let nameFollows = false; // the word after `def`, `class`, `function`, … is being defined
  for (const match of source.matchAll(grammar.pattern)) {
    const start = match.index ?? 0;
    const end = start + match[0].length;
    if (start > position) {
      const gap = source.slice(position, start);
      if (gap.includes("\n")) nameFollows = false; // a definition's name is on its own line
      tokens.push({ kind: "plain", text: gap });
    }
    const groups = match.groups ?? {};
    let kind: TokenKind;
    if (groups.comment) kind = "comment";
    else if (groups.string)
      kind = language === "python" && TRIPLE_QUOTED.test(groups.string) ? "docstring" : "string";
    else if (groups.decorator) kind = "decorator";
    else if (groups.number) kind = "number";
    else if (groups.operator) kind = "operator";
    else
      kind = wordKind(
        grammar,
        groups.word ?? "",
        nameFollows,
        source[start - 1],
        source.slice(end, end + 8),
      );
    nameFollows = kind === "keyword" && grammar.definers.has(groups.word ?? "");
    tokens.push({ kind, text: match[0] });
    position = end;
  }
  if (position < source.length) tokens.push({ kind: "plain", text: source.slice(position) });
  return tokens;
}

/** The source split into lines of tokens (a token spanning lines is split, keeping its kind). */
export function tokenizeLines(source: string, language: Language = "python"): Token[][] {
  const lines: Token[][] = [[]];
  for (const token of tokenize(source.replace(/\n+$/, ""), language)) {
    token.text.split("\n").forEach((part, i) => {
      if (i > 0) lines.push([]);
      // An empty part of a multi-line string or comment still marks its line as part of it.
      if (part || token.kind === "docstring" || token.kind === "comment") {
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
