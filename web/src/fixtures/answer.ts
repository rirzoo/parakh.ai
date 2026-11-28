import type { Answer } from "@/lib/types";

// A sample answer: shown when live answers can't be had (the demo budget is spent, or the API is unreachable).
// Every value is real: revenue and profit from the consolidated XBRL results (full year, context "FourD"),
// passages and PDF page numbers from the FY26 annual reports, URLs from data/manifest.csv.
export const sampleAnswer: Answer = {
  question: "How did TCS and Infosys grow revenue in FY26, and what was their attrition?",
  text:
    "TCS grew consolidated revenue from ₹2,55,324 crore in FY25 to ₹2,67,021 crore in FY26 [1][2], about 4.6%. " +
    "Infosys grew faster, from ₹1,62,990 crore to ₹1,78,650 crore [3][4], about 9.6%. " +
    "On people, TCS reports voluntary IT services attrition of 13.7% for FY26 [5]. Infosys reports a 12.6% turnover rate " +
    "for permanent employees in fiscal 2026, down from 14.1% a year earlier [6].",
  figures: [
    { symbol: "TCS", fiscalYear: 2025, statement: "consolidated", item: "Revenue from operations", period: "year", value: 255324e7, unit: "INR", crore: 255324, sourceId: 1 },
    { symbol: "TCS", fiscalYear: 2026, statement: "consolidated", item: "Revenue from operations", period: "year", value: 267021e7, unit: "INR", crore: 267021, sourceId: 2 },
    { symbol: "INFY", fiscalYear: 2025, statement: "consolidated", item: "Revenue from operations", period: "year", value: 162990e7, unit: "INR", crore: 162990, sourceId: 3 },
    { symbol: "INFY", fiscalYear: 2026, statement: "consolidated", item: "Revenue from operations", period: "year", value: 178650e7, unit: "INR", crore: 178650, sourceId: 4 },
    { symbol: "TCS", fiscalYear: 2026, statement: "consolidated", item: "Profit for the period", period: "year", value: 49454e7, unit: "INR", crore: 49454, sourceId: 2 },
    { symbol: "INFY", fiscalYear: 2026, statement: "consolidated", item: "Profit for the period", period: "year", value: 29474e7, unit: "INR", crore: 29474, sourceId: 4 },
  ],
  notFound: ["An attrition forecast for FY27"],
  filingsRead: 6,
  // Document ids differ between databases, so the sample links to BSE instead of the page viewer.
  traceId: null,
  model: "",
  tokens: 0,
  seconds: 0,
  sources: [
    {
      id: 1, kind: "figure", symbol: "TCS", fiscalYear: 2025, statement: "consolidated", concept: "RevenueFromOperations",
      url: "https://www.bseindia.com/XBRLFILES/IFIndasDuplicateUploadDocument/Integrated_Finance_Ind_As_532540_1062025191644_IFIndAs.html",
    },
    {
      id: 2, kind: "figure", symbol: "TCS", fiscalYear: 2026, statement: "consolidated", concept: "RevenueFromOperations",
      url: "https://www.bseindia.com/XBRLFILES/IFIndasDuplicateUploadDocument/Integrated_Finance_Ind_As_532540_942026234049_IFIndAs.html",
    },
    {
      id: 3, kind: "figure", symbol: "INFY", fiscalYear: 2025, statement: "consolidated", concept: "RevenueFromOperations",
      url: "https://www.bseindia.com/XBRLFILES/IFIndasDuplicateUploadDocument/Integrated_Finance_Ind_As_500209_1062025192516_IFIndAs.html",
    },
    {
      id: 4, kind: "figure", symbol: "INFY", fiscalYear: 2026, statement: "consolidated", concept: "RevenueFromOperations",
      url: "https://www.bseindia.com/XBRLFILES/IFIndasDuplicateUploadDocument/Integrated_Finance_Ind_As_500209_2342026204642_IFIndAs.html",
    },
    {
      id: 5, kind: "passage", documentId: null, symbol: "TCS", fiscalYear: 2026, page: 56, section: "Talent retention",
      quote: "…maintain a high talent retention rate, with voluntary IT services’ attrition at 13.7% for FY 2026.",
      url: "https://www.bseindia.com/xml-data/corpfiling/attachhis/ad42e748-d73c-4c79-8c52-bcf1b1399bc1.pdf#page=56",
    },
    {
      id: 6, kind: "passage", documentId: null, symbol: "INFY", fiscalYear: 2026, page: 145, section: "BRSR · Turnover rate (%), male / female / total by year",
      quote: "22. Turnover rate* for permanent employees and workers … Permanent employees 13.2 11.6 12.6 14.5 13.6 14.1 12.6 12.5 12.6",
      url: "https://www.bseindia.com/xml-data/corpfiling/attachhis/19dd605c-2b6b-4084-8dca-9d578a3eb7a0.pdf#page=145",
    },
  ],
};
