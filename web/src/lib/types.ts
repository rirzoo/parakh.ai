// Shapes of the API's /ask answer (`answer_json` in backend/src/parakh/api.py). The sample answer follows them too.

export type Statement = "standalone" | "consolidated";

type SourceBase = { id: number; symbol: string; fiscalYear: number; url: string };

/** A passage quoted from an annual-report PDF. `page` is the 1-based PDF page a citation opens. */
export type PassageSource = SourceBase & {
  kind: "passage";
  /** For the page image, /api/documents/{documentId}/page/{page}. */
  documentId: number | null;
  page: number;
  section: string;
  quote: string;
};

/** A reported figure from an XBRL results filing. */
export type FigureSource = SourceBase & { kind: "figure"; statement: Statement; concept: string };

export type Source = PassageSource | FigureSource;

export type Figure = {
  symbol: string;
  fiscalYear: number;
  statement: Statement;
  item: string;
  period: "year" | "quarter" | "year_end";
  /** As filed: rupees (unit "INR"), rupees per share ("INRPerShare"), or a plain number ("pure"). */
  value: number;
  unit: string;
  /** `value` in ₹ crore, for rupee amounts only. */
  crore: number | null;
  sourceId: number | null;
};

export type Answer = {
  question: string;
  /** Prose with citation markers like [1] that point at `sources[].id`. */
  text: string;
  figures: Figure[];
  notFound: string[];
  sources: Source[];
  filingsRead: number;
  /** How it was made; for the trace explorer at /traces/{traceId}. */
  traceId: string | null;
  model: string;
  tokens: number;
  seconds: number;
};
