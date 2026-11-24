// Shapes of the planned /ask response (Phase 7). The fixture follows them so the UI won't change when the API lands.

export type Statement = "standalone" | "consolidated";

type SourceBase = { id: number; symbol: string; fiscalYear: number; url: string };

/** A passage quoted from an annual-report PDF. `page` is the 1-based PDF page a citation opens. */
export type PassageSource = SourceBase & { kind: "passage"; page: number; section: string; quote: string };

/** A reported figure from an XBRL results filing. */
export type FigureSource = SourceBase & { kind: "figure"; statement: Statement; concept: string };

export type Source = PassageSource | FigureSource;

export type Figure = {
  symbol: string;
  fiscalYear: number;
  statement: Statement;
  item: string;
  crore: number;
  sourceId: number;
};

export type Answer = {
  question: string;
  /** Prose with citation markers like [1] that point at `sources[].id`. */
  text: string;
  figures: Figure[];
  notFound: string[];
  sources: Source[];
  filingsRead: number;
};
