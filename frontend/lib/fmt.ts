export const n = (v?: number | null) => (v == null ? "—" : v.toLocaleString(undefined, { maximumFractionDigits: 2 }));
