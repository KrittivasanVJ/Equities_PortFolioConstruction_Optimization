/**
 * The code of every block the Architecture page shows, copied from the repository's own files
 * by sources.test.ts (which fails whenever the copy and the files differ).
 */
import type { BlockId } from "./blocks";
import type { SourceBlock } from "./extract";
import generated from "./sources.generated.json";

export const SOURCES = generated as Record<BlockId, SourceBlock>;
