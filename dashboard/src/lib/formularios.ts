/** Agora no formato do <input type="datetime-local">, no horário do computador. */
export function agoraLocal(): string {
  const d = new Date();
  return new Date(d.getTime() - d.getTimezoneOffset() * 60_000).toISOString().slice(0, 16);
}
