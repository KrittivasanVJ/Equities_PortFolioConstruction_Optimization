import { describe, expect, it } from "vitest";
import { tokenize, tokenizeLines, withoutComments, type TokenKind } from "./highlight";

const kinds = (source: string, ...wanted: TokenKind[]) =>
  tokenize(source)
    .filter((t) => wanted.includes(t.kind))
    .map((t) => [t.kind, t.text] as [TokenKind, string]);

describe("tokenize", () => {
  it("marks keywords and the name being defined", () => {
    expect(kinds("def gmvp_solution(Sigma) -> GmvpSolution:", "keyword", "definition")).toEqual([
      ["keyword", "def"],
      ["definition", "gmvp_solution"],
    ]);
    expect(kinds("class MinNormSolution:", "definition")).toEqual([
      ["definition", "MinNormSolution"],
    ]);
  });

  it("tells calls, built-ins, constants and operators apart", () => {
    const source = "x = _solve(S, np.ones(n)) if total is not None else float(x.sum())";
    expect(kinds(source, "call", "builtin", "constant", "operator")).toEqual([
      ["operator", "="],
      ["call", "_solve"],
      ["builtin", "np"],
      ["call", "ones"],
      ["constant", "None"],
      ["builtin", "float"],
      ["call", "sum"],
    ]);
    expect(kinds("gram = B @ B.T", "operator", "decorator")).toEqual([
      ["operator", "="],
      ["operator", "@"],
    ]);
    expect(kinds("@dataclass(frozen=True)", "decorator", "constant")).toEqual([
      ["decorator", "@dataclass"],
      ["constant", "True"],
    ]);
  });

  it("keeps the text intact", () => {
    const source = 'x = _solve(S, np.ones(S.shape[0]), "GMVP")  # 1. solve Σx = 1\n';
    expect(
      tokenize(source)
        .map((t) => t.text)
        .join(""),
    ).toBe(source);
  });

  it("recognises strings, f-strings, comments and numbers", () => {
    expect(kinds('f"{n} days"  # note', "string", "comment")).toEqual([
      ["string", 'f"{n} days"'],
      ["comment", "# note"],
    ]);
    expect(kinds("tol = 1e-9 + 0.5 + 252", "number")).toEqual([
      ["number", "1e-9"],
      ["number", "0.5"],
      ["number", "252"],
    ]);
    expect(kinds("x1 = y_2", "number")).toEqual([]); // digits inside names are not numbers
  });

  it("does not end a string at an escaped quote", () => {
    expect(kinds(String.raw`s = "a \" b"`, "string")).toEqual([["string", String.raw`"a \" b"`]]);
  });

  it("treats triple-quoted strings as docstrings, on every line they span", () => {
    const lines = tokenizeLines('def f():\n    """First line.\n\n    Second."""\n    return 1\n');
    expect(lines).toHaveLength(5);
    expect(lines[1].find((t) => t.kind === "docstring")?.text).toBe('"""First line.');
    expect(lines[2]).toEqual([{ kind: "docstring", text: "" }]); // a blank line inside it
    expect(lines[3].map((t) => t.kind)).toContain("docstring");
    expect(lines[4].map((t) => t.kind)).toEqual(["plain", "keyword", "plain", "number"]);
  });
});

describe("withoutComments", () => {
  const lines = tokenizeLines(
    'def f(x):\n    """Docstring."""\n    # a comment\n    y = x + 1  # trailing\n    return y\n',
  );
  const shown = lines.map(withoutComments);

  it("hides lines that hold only a comment or a docstring", () => {
    expect(shown[1]).toBeNull();
    expect(shown[2]).toBeNull();
  });

  it("keeps the code of a line and drops its trailing comment", () => {
    expect(shown[3]?.map((t) => t.text).join("")).toBe("    y = x + 1");
    expect(shown[4]).toEqual(lines[4]); // no comment: unchanged
  });
});
