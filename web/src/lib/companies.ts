// The 10 companies in data/manifest.csv, keyed by NSE symbol.
export const companies: Record<string, { name: string; short: string; sector: "IT" | "Auto" }> = {
  TCS: { name: "Tata Consultancy Services", short: "TCS", sector: "IT" },
  INFY: { name: "Infosys", short: "Infosys", sector: "IT" },
  WIPRO: { name: "Wipro", short: "Wipro", sector: "IT" },
  HCLTECH: { name: "HCL Technologies", short: "HCLTech", sector: "IT" },
  TECHM: { name: "Tech Mahindra", short: "Tech Mahindra", sector: "IT" },
  MARUTI: { name: "Maruti Suzuki India", short: "Maruti Suzuki", sector: "Auto" },
  "M&M": { name: "Mahindra & Mahindra", short: "M&M", sector: "Auto" },
  "BAJAJ-AUTO": { name: "Bajaj Auto", short: "Bajaj Auto", sector: "Auto" },
  EICHERMOT: { name: "Eicher Motors", short: "Eicher", sector: "Auto" },
  HEROMOTOCO: { name: "Hero MotoCorp", short: "Hero MotoCorp", sector: "Auto" },
};
