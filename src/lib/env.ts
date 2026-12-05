export function required(name: string): string {
  const value = process.env[name];
  if (!value) throw new Error(`Configuración pendiente: ${name}`);
  return value;
}
export function positiveInt(name: string, fallback: number) {
  const value = Number(process.env[name] ?? fallback);
  return Number.isInteger(value) && value > 0 ? value : fallback;
}
