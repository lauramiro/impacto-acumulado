const decimal = new Intl.NumberFormat("es-ES", { minimumFractionDigits: 3, maximumFractionDigits: 3 });
export const ndvi = (n: number) => decimal.format(n).replace("-", "−");
export const signedNdvi = (n: number) => (n > 0 ? "+" : "") + ndvi(n);
